"""
control · Identificador de ejecución (run_id), marca de agua (etl_control.watermark)
y auditoría de tareas (etl_control.auditoria_ejecucion).

La marca de agua solo debe moverse cuando la carga terminó con éxito (Paso 8):
la extracción solo PROPONE el nuevo valor.

La auditoría se escribe en su PROPIA transacción: si la tarea falla y su
transacción se revierte, el registro del error queda guardado igual (Paso 7).
"""
import uuid
from datetime import datetime

import pandas as pd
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


DAG_ID = "hidrodatos_diario"


def registrar_auditoria(run_id, tarea, inicio, estado, leidas=None, escritas=None, rechazadas=None, error=None,
                        intento=None):
    """Una fila por tarea en etl_control.auditoria_ejecucion (del código base del curso).
    estado: success | failed | skipped. El mensaje de error se recorta a 500 caracteres.
    'inicio' y 'fin' se toman AMBOS del reloj de Python: el código base usaba now() de la base
    para el fin, que está en UTC, y con la hora local de Panamá las duraciones daban +5 h.
    Lab. 3: 'intento' guarda el número de intento de Airflow (1, 2, …): un reintento es una fila más."""
    with engine.begin() as cx:
        cx.execute(text("""
            INSERT INTO etl_control.auditoria_ejecucion
                   (run_id, dag_id, task_id, inicio, fin, filas_leidas, filas_escritas, filas_rechazadas, estado, mensaje_error, intento)
            VALUES (:run_id, :dag_id, :tarea, :inicio, :fin, :l, :e, :r, :estado, :error, :intento)"""),
            {"run_id": run_id, "dag_id": DAG_ID, "tarea": tarea, "inicio": inicio, "fin": datetime.now(), "l": leidas, "e": escritas,
             "r": rechazadas, "estado": estado, "error": error[:500] if error else None, "intento": intento})


def auditoria(run_id):
    """Las tareas de una ejecución, en orden, con su duración."""
    with engine.connect() as cx:
        return pd.read_sql(text("""
            SELECT task_id AS tarea, estado, filas_leidas, filas_escritas, filas_rechazadas,
                   ROUND(EXTRACT(EPOCH FROM fin - inicio)::numeric, 1) AS segundos, mensaje_error
            FROM etl_control.auditoria_ejecucion WHERE run_id = :r ORDER BY id"""), cx, params={"r": run_id},
            dtype={"filas_leidas": "Int64", "filas_escritas": "Int64", "filas_rechazadas": "Int64"})
