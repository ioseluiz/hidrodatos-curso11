"""
bronze · Paso 3: cargar en Bronze.

Bronze = el dato TAL COMO LLEGÓ + 4 columnas técnicas. No se limpia, no se
deduplica y no se convierten tipos. El modo de escritura sigue al patrón de
extracción: lo incremental se ACUMULA (append), lo completo se REEMPLAZA.

Idempotencia (Paso 6): en modo append, antes de insertar se borra el lote del
mismo _id_ejecucion. Si Airflow reintenta la tarea con el mismo run_id, el lote
se reemplaza en lugar de duplicarse. Un run_id nuevo sí acumula: eso es historia.
"""
import hashlib

import pandas as pd
from sqlalchemy import inspect, text

from .db import engine

TABLAS_BRONZE = {
    #  fuente: (tabla en bronze,   modo,      patrón de extracción)
    "F1": ("ordenes_trabajo",  "append",  "incremental"),
    "F2": ("activos_catalogo", "replace", "completa"),
    "F3": ("lecturas_api",     "append",  "incremental"),
    "F4": ("estaciones",       "replace", "completa"),
    "F5": ("subcuencas",       "replace", "completa"),
}


def hash_registro(df):
    """SHA-256 del CONTENIDO de cada fila (solo columnas de negocio, sin las técnicas).
    Es determinista: la misma fila produce el mismo hash en cualquier ejecución, así que
    sirve para detectar duplicados exactos y registros que cambiaron entre cargas.
    (El código base usaba hash_pandas_object, que depende del tipo de dato de pandas.)"""
    if df.empty:                                                   # lote incremental sin filas nuevas (Paso 7)
        return pd.Series(index=df.index, dtype=object)
    columnas = [c for c in df.columns if not c.startswith("_")]
    datos = pd.DataFrame({c: df[c] for c in columnas if c != "geometry"}, index=df.index).astype(object)
    if "geometry" in columnas:                                     # la geometría entra al hash como WKB
        datos["geometry"] = df.geometry.to_wkb(hex=True).values
    texto = datos.where(datos.notna(), "").astype(str).agg("|".join, axis=1)
    return texto.map(lambda t: hashlib.sha256(t.encode("utf-8")).hexdigest())


def agregar_columnas_tecnicas(df, fuente, run_id):
    """Agrega las 4 columnas técnicas que exige el laboratorio."""
    df = df.copy()
    df["_fuente"] = fuente                       # de dónde vino la fila
    df["_fecha_ingesta"] = pd.Timestamp.now()    # cuándo se cargó (igual para todo el lote)
    df["_id_ejecucion"] = run_id                 # en qué corrida: permite reprocesar o borrar un lote exacto
    df["_hash_registro"] = hash_registro(df)     # huella del contenido
    return df


def cargar_bronze(df, fuente, run_id):
    """Escribe un lote en Bronze dentro de UNA transacción: en modo replace, si la carga
    falla a mitad, el DROP se revierte y la versión anterior de la tabla sigue intacta.
    En modo append, reemplaza el lote si ya existía uno con el mismo run_id (reintento).
    Devuelve el número de filas escritas."""
    tabla, modo, _ = TABLAS_BRONZE[fuente]
    lote = agregar_columnas_tecnicas(df, fuente, run_id)
    with engine.begin() as cx:
        # Reintento con el mismo run_id: se reemplaza su lote. Un lote VACÍO nunca borra uno existente:
        # si el intento anterior ya movió la marca, el reintento no trae filas y sin esta condición
        # borraría la historia de Bronze sin reponerla (Paso 7).
        if modo == "append" and len(lote) and inspect(cx).has_table(tabla, schema="bronze"):
            cx.execute(text(f"DELETE FROM bronze.{tabla} WHERE _id_ejecucion = :r"), {"r": run_id})
        if hasattr(lote, "to_postgis") and "geometry" in lote.columns:
            lote.to_postgis(tabla, cx, schema="bronze", if_exists=modo, index=False)
        else:
            lote.to_sql(tabla, cx, schema="bronze", if_exists=modo, index=False, chunksize=10000)
    return len(lote)
