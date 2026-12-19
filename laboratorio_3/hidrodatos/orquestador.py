"""
orquestador · Laboratorio No. 3: manejar Airflow y la API simulada desde el notebook.

El notebook no ejecuta las tareas: le pide a Airflow que lance una ejecución del DAG
(igual que el botón «Trigger» de la interfaz) y espera a que termine. Usa la línea de
comandos de Airflow, que vive en su propio entorno; su ubicación sale del .env:

    AIRFLOW_BIN    ruta del ejecutable airflow (p. ej. ~/airflow-local/.venv/bin/airflow)
    AIRFLOW_HOME   carpeta de configuración de esa instalación (p. ej. ~/airflow-local/home)
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import requests

from . import config

DAG_ID = "hidrodatos_diario"
AIRFLOW_BIN = os.path.expanduser(os.environ.get("AIRFLOW_BIN", "airflow"))
AIRFLOW_HOME = os.path.expanduser(os.environ.get("AIRFLOW_HOME", str(Path.home() / "airflow")))
API_SCRIPT = config.DATOS_DIR / "F3_lecturas_api" / "api_lecturas_mock.py"
TERMINALES = {"success", "failed", "upstream_failed", "skipped", "removed"}


def cli(*args, salida_json=False):
    """Ejecuta `airflow <args>` y devuelve el texto (o el JSON) de su salida."""
    # Jupyter define FORCE_COLOR y CLICOLOR: con ellas Airflow colorea su JSON y deja de ser JSON
    env = {k: v for k, v in os.environ.items() if k not in ("FORCE_COLOR", "CLICOLOR", "CLICOLOR_FORCE")}
    env.update({"AIRFLOW_HOME": AIRFLOW_HOME, "NO_COLOR": "1", "TERM": "dumb"})
    env.setdefault("AIRFLOW__CORE__DAGS_FOLDER", str(Path(AIRFLOW_HOME).parent / "dags"))
    env.setdefault("AIRFLOW__CORE__LOAD_EXAMPLES", "False")
    r = subprocess.run([AIRFLOW_BIN, *args, *(["-o", "json"] if salida_json else [])], env=env,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"airflow {' '.join(args)} falló: {r.stderr[-800:]}")
    if not salida_json:
        return r.stdout
    # Airflow puede escribir líneas de registro antes del JSON: se toma la línea que empieza con «[{» o «[]»
    for linea in reversed(r.stdout.splitlines()):
        if linea.startswith("[{") or linea.strip() == "[]":
            try:
                return json.loads(linea)
            except json.JSONDecodeError:
                continue                      # una línea de registro que también empieza con «[{»
    return []


def salud(url="http://localhost:8081"):
    """Estado del planificador, el procesador de DAGs y el triggerer."""
    datos = requests.get(f"{url}/api/v2/monitor/health", timeout=5).json()
    return {k: v.get("status") for k, v in datos.items() if isinstance(v, dict)}


def dag_activo(espera_s=60):
    """¿El DAG está activo (no pausado)? Si Airflow lo está volviendo a leer, espera a que aparezca."""
    t0 = time.time()
    while True:
        d = next((d for d in cli("dags", "list", salida_json=True) if d["dag_id"] == DAG_ID), None)
        if d is not None or time.time() - t0 > espera_s:
            break
        time.sleep(3)
    if d is None:
        raise RuntimeError("Airflow no encuentra el DAG hidrodatos_diario: revise el enlace en su carpeta de DAGs")
    return str(d.get("is_paused")).lower() in ("false", "0")


def activar():
    cli("dags", "unpause", DAG_ID)


def fijar_variable(clave, valor):
    cli("variables", "set", clave, str(valor))


def escala_reintentos(valor):
    """Cambia la escala de las esperas entre reintentos (1 = las de la Actividad 3.1) y vuelve a leer
    el DAG en el acto: Airflow lee la Variable al analizar el archivo, no al ejecutar cada tarea."""
    fijar_variable("hidrodatos_escala_reintentos", valor)
    cli("dags", "reserialize", "-B", "dags-folder")


def disparar(conf=None, logical_date=None, run_id=None):
    """Lanza una ejecución manual del DAG y devuelve su run_id."""
    args = ["dags", "trigger", DAG_ID]
    if conf:
        args += ["--conf", json.dumps(conf)]
    if logical_date:
        args += ["--logical-date", logical_date]
    if run_id:
        args += ["--run-id", run_id]
    return cli(*args, salida_json=True)[0]["dag_run_id"]


def estados(run_id):
    """Estado de cada tarea de una ejecución, según Airflow."""
    filas = cli("tasks", "states-for-dag-run", DAG_ID, run_id, salida_json=True)
    df = pd.DataFrame(filas)[["task_id", "state", "start_date", "end_date"]]
    return df.rename(columns={"state": "estado_airflow", "start_date": "inicio", "end_date": "fin"})


def ejecucion(run_id):
    return next(r for r in cli("dags", "list-runs", DAG_ID, salida_json=True) if r["run_id"] == run_id)


def esperar(run_id, limite_s=1800, cada_s=5, mostrar=True):
    """Espera a que la ejecución termine. Devuelve su estado final (success o failed)."""
    t0, ultimo = time.time(), None
    while time.time() - t0 < limite_s:
        r = ejecucion(run_id)
        if r["state"] in ("success", "failed"):
            if mostrar:
                print(f"\r{run_id}: {r['state']} en {time.time() - t0:.0f} s" + " " * 30)
            return r["state"]
        if mostrar:
            e = estados(run_id).estado_airflow.fillna("pendiente").value_counts().to_dict()
            texto = " · ".join(f"{k} {v}" for k, v in sorted(e.items()))
            if texto != ultimo:
                print(f"\r[{time.time() - t0:4.0f} s] {texto}" + " " * 20, end="", flush=True)
                ultimo = texto
        time.sleep(cada_s)
    raise TimeoutError(f"{run_id} no terminó en {limite_s} s")


# ── API simulada de F3 ──────────────────────────────────────────────────────────────────────
def api_responde(puerto=8000):
    try:
        return requests.get(f"http://localhost:{puerto}/salud", timeout=3).json()
    except requests.RequestException:
        return None


def iniciar_api(puerto=8000, modo="normal"):
    """Inicia la API del curso en segundo plano (devuelve el proceso) y espera a que responda."""
    proc = subprocess.Popen([sys.executable, str(API_SCRIPT), "--puerto", str(puerto), "--modo", modo],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        if api_responde(puerto):
            return proc
        time.sleep(0.5)
    proc.kill()
    raise RuntimeError(f"La API no respondió en el puerto {puerto}")


def detener_api(proc):
    proc.terminate()
    proc.wait(timeout=10)


# ── El DAG tal como lo ve Airflow, y el diseño escrito en su archivo ─────────────────────────
DAG_ARCHIVO = config.LAB_DIR / "dags" / "hidrodatos_diario.py"


def detalles():
    """Programación y límites del DAG según Airflow (lo que muestra la pestaña «Details»)."""
    d = cli("dags", "details", DAG_ID, salida_json=True)[0]
    proxima = pd.Timestamp(d["next_dagrun_logical_date"]).tz_convert("America/Panama") \
        if d.get("next_dagrun_logical_date") else None
    return pd.Series({
        "programación (cron)": d["timetable_summary"],
        "descripción": d["timetable_description"] + " (hora de Panamá)",
        "pausado": d["is_paused"],
        "ejecuciones activas a la vez": d["max_active_runs"],
        "dueño": ", ".join(d["owners"]),
        "etiquetas": ", ".join(t["name"] for t in d["tags"]),
        "próxima ejecución programada": f"{proxima:%Y-%m-%d %H:%M} (Panamá)" if proxima is not None else "—",
    }, name=DAG_ID).to_frame()


def diseno():
    """Lee la tabla DISENO del archivo del DAG (sin importar Airflow) y la devuelve como DataFrame."""
    import ast
    arbol = ast.parse(DAG_ARCHIVO.read_text(encoding="utf-8"))
    nodo = next(n for n in ast.walk(arbol) if isinstance(n, ast.Assign)
                and any(getattr(t, "id", None) == "DISENO" for t in n.targets))
    filas = ast.literal_eval(nodo.value)
    df = pd.DataFrame.from_dict(filas, orient="index", columns=[
        "reintentos", "espera_min", "multiplicador", "tope_espera_min", "tiempo_max_min", "regla_disparo"])
    df["multiplicador"] = df.multiplicador.map(lambda m: "constante" if not m else f"×{m:g}")
    df["tope_espera_min"] = df.tope_espera_min.fillna("—")
    df.index.name = "task_id"
    return df
