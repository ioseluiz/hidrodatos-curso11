"""
control · Identificador de ejecución (run_id) y marca de agua (etl_control.watermark).

La marca de agua solo debe moverse cuando la carga terminó con éxito (Paso 8):
la extracción solo PROPONE el nuevo valor.
"""
import uuid
from datetime import datetime

from sqlalchemy import text

from .db import engine


def nuevo_run_id(contexto=None):
    """En Airflow usa el run_id del DAG; fuera de Airflow genera uno legible y único."""
    if contexto and "run_id" in contexto:
        return contexto["run_id"]
    return f"manual__{datetime.now():%Y%m%dT%H%M%S}__{uuid.uuid4().hex[:6]}"


def leer_watermark(fuente):
    with engine.begin() as cx:
        return cx.execute(text("SELECT ultimo_valor FROM etl_control.watermark WHERE fuente = :f"),
                          {"f": fuente}).scalar()


def actualizar_watermark(fuente, valor):
    """Llamar SOLO cuando la carga terminó con éxito."""
    with engine.begin() as cx:
        cx.execute(text("UPDATE etl_control.watermark SET ultimo_valor = :v, actualizado_en = now() "
                        "WHERE fuente = :f"), {"v": valor, "f": fuente})
