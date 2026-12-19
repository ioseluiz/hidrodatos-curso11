"""
alertas · Laboratorio No. 3 · Paso 2 y 5: registro y envío de alertas.

Una alerta se emite en tres casos:
  · falla_tarea   una tarea falló definitivamente (on_failure_callback de Airflow)
  · umbral        una métrica de observabilidad superó su umbral (tarea monitorear)
  · sla_frescura  Gold no quedó listo antes del límite del SLA (DeadlineAlert de Airflow
                  o la métrica de frescura)

Cada alerta queda SIEMPRE en etl_control.alertas y en laboratorio_3/alertas.log.
Si el .env define ALERTA_WEBHOOK_URL (un webhook entrante de Microsoft Teams o Slack),
además se envía por ese canal: es el canal del cuaderno («correo o Teams al responsable»).
Sin webhook, el canal es solo la tabla: ninguna alerta se pierde por falta de red.

El callback de Airflow corre en el entorno de Airflow, que no tiene las librerías del
proyecto; por eso llama a este módulo como programa:
    python -m hidrodatos.alertas '{"tipo": "falla_tarea", "task_id": "...", ...}'
"""
import json
import os
import sys
from datetime import datetime

import requests
from sqlalchemy import text

from . import config
from .db import engine

DAG_ID = "hidrodatos_diario"
DESTINATARIO = os.environ.get("ALERTA_DESTINATARIO", "equipo_datos (responsable del pipeline)")
WEBHOOK = os.environ.get("ALERTA_WEBHOOK_URL", "").strip()
LOG = config.LAB_DIR / "alertas.log"


def _enviar_webhook(texto):
    """Teams y Slack aceptan un JSON {"text": ...} en sus webhooks entrantes."""
    if not WEBHOOK:
        return False
    try:
        r = requests.post(WEBHOOK, json={"text": texto}, timeout=10)
        return r.status_code < 300
    except requests.RequestException:
        return False                       # la alerta igual queda en la tabla y en el log


def registrar(tipo, mensaje, severidad="critica", run_id=None, task_id=None, metrica=None):
    """Guarda la alerta y la envía por el canal externo si está configurado. Devuelve su id."""
    texto = (f"[HidroDatos · {severidad.upper()}] {tipo} · {task_id or metrica or DAG_ID} · "
             f"{mensaje} · ejecución {run_id or '—'}")
    enviada = _enviar_webhook(texto)
    canal = "teams" if WEBHOOK else "tabla"
    with engine.begin() as cx:
        id_ = cx.execute(text("""
            INSERT INTO etl_control.alertas (dag_id, run_id, task_id, tipo, metrica, severidad, mensaje,
                                             canal, destinatario, enviada)
            VALUES (:dag, :run, :task, :tipo, :metrica, :sev, :msg, :canal, :dest, :env) RETURNING id"""),
            {"dag": DAG_ID, "run": run_id, "task": task_id, "tipo": tipo, "metrica": metrica, "sev": severidad,
             "msg": mensaje[:1000], "canal": canal, "dest": DESTINATARIO, "env": enviada}).scalar()
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {texto}\n")
    print("ALERTA ·", texto)
    return id_


def listar(run_id=None):
    import pandas as pd
    filtro = "WHERE run_id = :r" if run_id else ""
    with engine.connect() as cx:
        return pd.read_sql(text(f"""SELECT fecha, run_id, task_id, tipo, metrica, severidad, mensaje, canal, enviada
                                    FROM etl_control.alertas {filtro} ORDER BY id"""), cx, params={"r": run_id})


if __name__ == "__main__":
    datos = json.loads(sys.argv[1])
    registrar(datos.pop("tipo"), datos.pop("mensaje"), **datos)
