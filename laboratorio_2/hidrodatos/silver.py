"""
silver · Paso 4: transformar Bronze → Silver.

Las transformaciones se escriben en SQL (sql/04a…04e_silver_*.sql) y se ejecutan
DENTRO de PostgreSQL (enfoque ELT). Todo Silver se escribe en UNA transacción:
o se actualizan todas las tablas o ninguna (si se cae la conexión a mitad, no
quedan cargas parciales).

Si una fuente nunca llegó a Bronze (falló en su primera extracción), su tabla
Silver se OMITE en lugar de abortar las demás (Paso 7). Si la tabla de Bronze
existe, una fuente completa que falló hoy conserva su última versión buena.
"""
import pandas as pd
from sqlalchemy import inspect, text

from .db import engine, ejecutar_sql, leer_sql

PASOS_SILVER = [
    # (tabla destino,          script,                       origen Bronze,             estrategia)
    ("silver.activos",         "04a_silver_activos.sql",     "bronze.activos_catalogo", "TRUNCATE + INSERT"),
    ("silver.ordenes_trabajo", "04b_silver_ordenes.sql",     "bronze.ordenes_trabajo",  "UPSERT"),
    ("silver.lecturas",        "04c_silver_lecturas.sql",    "bronze.lecturas_api",     "UPSERT"),
    ("silver.estaciones",      "04d_silver_estaciones.sql",  "bronze.estaciones",       "TRUNCATE + INSERT"),
    ("silver.subcuencas",      "04e_silver_subcuencas.sql",  "bronze.subcuencas",       "TRUNCATE + INSERT"),
]


def preparar_homologacion():
    """Crea/actualiza etl_control.homologacion y etl_control.normalizar() (idempotente)."""
    ejecutar_sql("02_homologacion.sql")


def cargar_silver(run_id):
    """Transforma Bronze → Silver.
    · Fuentes incrementales (F1, F3): solo el lote de este run_id y UPSERT por clave natural.
    · Fuentes completas (F2, F4, F5): TRUNCATE + INSERT de la versión vigente en Bronze.
    Devuelve un DataFrame con filas leídas, insertadas, actualizadas y descartadas por tabla."""
    preparar_homologacion()
    resultados = []
    with engine.begin() as cx:                                    # una sola transacción para todo Silver
        for tabla, script, origen, estrategia in PASOS_SILVER:
            if not inspect(cx).has_table(origen.split(".")[1], schema="bronze"):
                resultados.append({"tabla": tabla, "origen": origen, "estrategia": "omitida: no existe en Bronze",
                                   "filas_bronze_leidas": 0, "insertadas": 0, "actualizadas": 0, "descartadas": 0,
                                   "total_en_silver": cx.execute(text(f"SELECT COUNT(*) FROM {tabla}")).scalar()})
                continue
            incremental = estrategia == "UPSERT"
            filtro = " WHERE _id_ejecucion = :run_id" if incremental else ""
            leidas = cx.execute(text(f"SELECT COUNT(*) FROM {origen}{filtro}"), {"run_id": run_id}).scalar()
            if not incremental:
                cx.execute(text(f"TRUNCATE {tabla}"))
            sql = leer_sql(script)
            params = {"run_id": run_id} if ":run_id" in sql else {}
            r = cx.execute(text(sql), params).mappings().one()
            total = cx.execute(text(f"SELECT COUNT(*) FROM {tabla}")).scalar()
            resultados.append({"tabla": tabla, "origen": origen, "estrategia": estrategia,
                               "filas_bronze_leidas": leidas, "insertadas": r["insertadas"],
                               "actualizadas": r["actualizadas"], "descartadas": r["descartadas"],
                               "total_en_silver": total})
    return pd.DataFrame(resultados)
