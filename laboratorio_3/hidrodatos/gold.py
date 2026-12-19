"""
gold · Paso 5: construir los productos Gold.

Reemplazo de PARTICIÓN POR FECHA: se recalculan solo los días que tocó la
ejecución (o un rango explícito). DELETE + INSERT en una transacción, de modo
que ejecutarlo dos veces deja el mismo resultado.
"""
import pandas as pd
from sqlalchemy import text

from .db import engine, leer_sql

PASOS_GOLD = [
    # (producto,                           script,                         tabla temporal de fechas)
    ("gold.disponibilidad_activos_diaria", "05a_gold_disponibilidad.sql", "_fechas_disponibilidad"),
    ("gold.lluvia_subcuenca_diaria",       "05b_gold_lluvia.sql",         "_fechas_lluvia"),
]


def construir_gold(run_id, desde=None, hasta=None):
    """Construye los dos productos Gold.
    Sin desde/hasta: recalcula las fechas tocadas por este run_id.
    Con desde/hasta: recalcula ese rango completo (útil para reprocesos).
    Devuelve por producto: fechas recalculadas, filas borradas, insertadas y total."""
    params = {"run_id": run_id, "desde": desde, "hasta": hasta}
    resultados = []
    with engine.begin() as cx:
        for tabla, script, tabla_fechas in PASOS_GOLD:
            sentencias = [s.strip() for s in leer_sql(script).split(";") if s.strip()]
            crear_fechas, borrar, insertar = sentencias[0], sentencias[1], sentencias[2]
            cx.execute(text(crear_fechas), params)
            fechas = cx.execute(text(f"SELECT COUNT(*), MIN(fecha), MAX(fecha) FROM {tabla_fechas}")).one()
            borradas = cx.execute(text(borrar), params).rowcount
            insertadas = cx.execute(text(insertar), params).rowcount
            total = cx.execute(text(f"SELECT COUNT(*) FROM {tabla}")).scalar()
            resultados.append({"producto": tabla, "fechas_recalculadas": fechas[0], "desde": fechas[1],
                               "hasta": fechas[2], "filas_borradas": borradas, "filas_insertadas": insertadas,
                               "total_en_gold": total})
    return pd.DataFrame(resultados)
