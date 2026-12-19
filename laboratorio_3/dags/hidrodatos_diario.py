"""
DAG hidrodatos_diario · Laboratorio No. 3 · Curso 11 (Apache Airflow 3)

Orquesta el pipeline de los laboratorios 1 y 2 con el diseño de la Actividad 3.1:
diaria a las 05:00 (hora de Panamá), catchup=False, una ejecución a la vez, reintentos
por tarea (exponencial solo en la API), tiempo máximo por tarea, alerta ante fallas,
alerta de SLA (Gold antes de las 06:00) y una tarea final de monitoreo.

Cómo corre cada tarea
    Airflow y el proyecto usan versiones distintas de SQLAlchemy (2.0 y 2.1), así que no
    comparten entorno: cada PythonOperator ejecuta `python -m hidrodatos.tareas <tarea>`
    con el Python del venv del curso. El código de una tarea es el de los laboratorios 1 y 2
    (laboratorio_3/hidrodatos/tareas.py); este archivo solo decide CUÁNDO y CÓMO se ejecuta.
    · Código de salida 3 (error de datos) → AirflowFailException: falla sin reintentar.
    · Cualquier otro error → excepción normal: Airflow reintenta.

Instalación: crear un enlace a este archivo en la carpeta de DAGs de Airflow (ver README).
Simulación de fallas: airflow dags trigger hidrodatos_diario --conf '{"simular": "api_caida"}'
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pendulum
from airflow.exceptions import AirflowFailException
from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG, DeadlineAlert, DeadlineReference, SyncCallback, Variable

# ── Rutas: el archivo real vive en el repositorio aunque Airflow lo vea por un enlace ─────────
LAB_DIR = Path(__file__).resolve().parent.parent                 # .../curso_11/laboratorio_3
RAIZ = LAB_DIR.parent                                            # .../curso_11
PYTHON_PROYECTO = os.environ.get("HIDRODATOS_PYTHON") or str(
    RAIZ / "venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python"))
ZONA = pendulum.timezone("America/Panama")
SLA = timedelta(hours=1)                                         # 05:00 + 1 h = Gold listo antes de las 06:00

# Escala de las esperas entre reintentos: 1 en operación normal. Para demostrar los reintentos sin
# esperar minutos se baja (p. ej. 0.05: 2 min → 6 s) con:  airflow variables set hidrodatos_escala_reintentos 0.05
ESCALA = float(Variable.get("hidrodatos_escala_reintentos", default="1"))

# ── Diseño de la Actividad 3.1 ────────────────────────────────────────────────────────────────
# task_id: (reintentos, espera min, multiplicador, tope de espera min, tiempo máx min, regla de disparo)
DISENO = {
    "extraer_ordenes":   (3, 5, 0,   None, 10, "all_success"),
    "extraer_activos":   (2, 2, 0,   None,  5, "all_success"),
    "extraer_lecturas":  (4, 2, 2.0, 10,   10, "all_success"),
    "extraer_geo":       (2, 2, 0,   None,  5, "all_success"),
    "validar_calidad":   (1, 2, 0,   None, 10, "all_success"),
    "validar_geo":       (1, 2, 0,   None,  5, "all_success"),
    "cargar_silver":     (2, 5, 0,   None, 20, "all_done"),
    "reporte_calidad":   (1, 2, 0,   None,  5, "all_success"),
    "construir_gold":    (2, 5, 0,   None, 15, "all_success"),
    "actualizar_marcas": (3, 1, 0,   None,  2, "all_success"),
    "monitorear":        (1, 1, 0,   None,  5, "all_done"),      # ajuste del Laboratorio 3
}


# ── Ejecución de una tarea en el entorno del proyecto ─────────────────────────────────────────
def _correr_en_proyecto(modulo, *args, timeout=None):
    """Lanza `python -m <modulo> <args>` desde laboratorio_3/ y devuelve (código, salida)."""
    proc = subprocess.Popen([PYTHON_PROYECTO, "-m", modulo, *args], cwd=LAB_DIR, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    try:
        salida, _ = proc.communicate(timeout=timeout)
    except BaseException:                # execution_timeout de Airflow o cancelación: no dejar el proceso vivo
        proc.kill()
        proc.wait()
        raise
    return proc.returncode, salida


def _limite_sla(contexto):
    """Fecha lógica (05:00 en las programadas) + 1 h, en hora de Panamá y sin zona (como la auditoría)."""
    dr = contexto["dag_run"]
    base = dr.logical_date or dr.run_after
    return (pendulum.instance(base).in_timezone(ZONA) + SLA).naive().isoformat()


def _argumentos(task_id, ti, dag_run, contexto):
    """Arma los argumentos de la tarea: lo común y lo que llega de las tareas anteriores por XCom."""
    conf = dag_run.conf or {}
    args = {"run_id": dag_run.run_id, "intento": ti.try_number, "simular": conf.get("simular")}
    xcom = lambda t: ti.xcom_pull(task_ids=t)                     # None si esa tarea no terminó bien
    if task_id == "cargar_silver":
        # Cada tabla Silver se carga solo si su fuente llegó a Bronze y pasó su validación (continuación controlada)
        omitir = []
        if not xcom("extraer_ordenes"):
            omitir.append("silver.ordenes_trabajo")
        if not xcom("extraer_activos"):
            omitir.append("silver.activos")
        if not (xcom("extraer_lecturas") and xcom("validar_calidad")):
            omitir.append("silver.lecturas")
        if not (xcom("extraer_geo") and xcom("validar_geo")):
            omitir += ["silver.estaciones", "silver.subcuencas"]
        if len(omitir) == 5:
            raise AirflowFailException("Ninguna fuente llegó a Bronze con su validación: Silver no se carga.")
        args["omitir"] = omitir
    elif task_id == "actualizar_marcas":
        propuestas = {}
        if (f1 := xcom("extraer_ordenes")):
            propuestas["ordenes_trabajo"] = f1["marca_propuesta"]
        if (f3 := xcom("extraer_lecturas")) and xcom("validar_calidad"):
            propuestas["lecturas_api"] = f3["marca_propuesta"]
        args["propuestas"] = propuestas
    elif task_id == "monitorear":
        args["limite_sla"] = _limite_sla(contexto)
    return args


def ejecutar_tarea(task_id, **contexto):
    ti, dag_run = contexto["ti"], contexto["dag_run"]
    args = _argumentos(task_id, ti, dag_run, contexto)
    codigo, salida = _correr_en_proyecto("hidrodatos.tareas", task_id, json.dumps(args, default=str))
    print(salida)                                                 # queda en el log de la tarea en Airflow
    ultima = [l for l in salida.splitlines() if l.startswith("RESULTADO ")]
    resultado = json.loads(ultima[-1][len("RESULTADO "):]) if ultima else {}
    if codigo == 0:
        return resultado                                          # → XCom para las tareas siguientes
    mensaje = resultado.get("error", f"la tarea terminó con código {codigo}")
    if codigo == 3:
        raise AirflowFailException(mensaje)                       # error de datos: sin reintentos
    raise RuntimeError(mensaje)                                   # error transitorio: Airflow reintenta


# ── Alertas ───────────────────────────────────────────────────────────────────────────────────
def _alertar(**datos):
    codigo, salida = _correr_en_proyecto("hidrodatos.alertas", json.dumps(datos, default=str), timeout=60)
    print(salida)


def alerta_falla(contexto):
    """on_failure_callback: la tarea falló definitivamente (sin más reintentos)."""
    ti = contexto["ti"]
    _alertar(tipo="falla_tarea", severidad="critica", run_id=contexto["dag_run"].run_id, task_id=ti.task_id,
             mensaje=f"falló en el intento {ti.try_number}: {contexto.get('exception')}")


def alerta_sla(context=None, **_):
    """Callback del DeadlineAlert: la ejecución no terminó antes del límite del SLA de frescura.
    Lo ejecuta el planificador (no una tarea) apenas vence el plazo, aunque la ejecución siga
    corriendo o esté colgada. Recibe un contexto reducido: {"dag_run": {...}, "deadline": {...}}."""
    context = context or {}
    dr, plazo = context.get("dag_run") or {}, context.get("deadline") or {}
    limite = pendulum.parse(str(plazo["deadline_time"])).in_timezone(ZONA) if plazo.get("deadline_time") else None
    _alertar(tipo="sla_frescura", severidad="critica", run_id=dr.get("dag_run_id"), task_id=None, metrica="frescura",
             mensaje=f"la ejecución no terminó antes del límite del SLA"
                     f"{f' ({limite:%Y-%m-%d %H:%M})' if limite else ''}: Gold no está listo a tiempo")


# ── DAG ───────────────────────────────────────────────────────────────────────────────────────
with DAG(
    dag_id="hidrodatos_diario",
    description="Pipeline Bronze → Silver → Gold del caso HidroDatos (Laboratorio 3)",
    start_date=pendulum.datetime(2026, 11, 1, tz=ZONA),
    schedule="0 5 * * *",                       # diaria a las 05:00, hora de Panamá
    catchup=False,                              # la marca de agua trae todo lo pendiente en una sola ejecución
    max_active_runs=1,                          # dos ejecuciones a la vez leerían la misma marca de agua
    dagrun_timeout=timedelta(hours=2),
    deadline=DeadlineAlert(reference=DeadlineReference.DAGRUN_LOGICAL_DATE, interval=SLA,
                           callback=SyncCallback(alerta_sla)),
    default_args={"owner": "equipo_datos", "on_failure_callback": alerta_falla},
    tags=["curso11", "etl", "hidrodatos"],
) as dag:
    t = {
        tid: PythonOperator(
            task_id=tid, python_callable=ejecutar_tarea, op_kwargs={"task_id": tid},
            retries=r, retry_delay=timedelta(minutes=espera * ESCALA), retry_exponential_backoff=mult,
            max_retry_delay=timedelta(minutes=tope * ESCALA) if tope else None,
            execution_timeout=timedelta(minutes=maximo), trigger_rule=regla,
            # monitorear falla a propósito si hubo fallas definitivas: esas ya avisaron con su propio callback
            **({"on_failure_callback": None} if tid == "monitorear" else {}),
        )
        for tid, (r, espera, mult, tope, maximo, regla) in DISENO.items()
    }

    t["extraer_lecturas"] >> t["validar_calidad"]
    t["extraer_geo"] >> t["validar_geo"]
    [t["extraer_ordenes"], t["extraer_activos"], t["validar_calidad"], t["validar_geo"]] >> t["cargar_silver"]
    t["cargar_silver"] >> t["reporte_calidad"] >> t["construir_gold"] >> t["actualizar_marcas"] >> t["monitorear"]
