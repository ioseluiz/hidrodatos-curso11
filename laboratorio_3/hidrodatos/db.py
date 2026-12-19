"""
db · Conexión a PostgreSQL/PostGIS y utilidades para ejecutar SQL.
"""
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

from . import config

# pool_pre_ping (Paso 7): antes de entregar una conexión del pool se verifica que siga viva.
# Si la base se reinició o cortó la sesión, se descarta y se abre otra, en lugar de fallar
# en la siguiente tarea con una conexión muerta.
engine = create_engine(config.PG_URL, future=True, pool_pre_ping=True)


def resumen_configuracion():
    """Muestra la configuración sin exponer la contraseña."""
    url = engine.url
    return {"host": url.host, "puerto": url.port, "base": url.database, "usuario": url.username,
            "api": config.API_URL, "datos_dir": str(config.DATOS_DIR.relative_to(config.RAIZ)),
            "datos_dir_existe": config.DATOS_DIR.is_dir()}


def consulta(sql, **params):
    """Ejecuta un SELECT y devuelve un DataFrame (útil para evidencias en el notebook)."""
    with engine.connect() as cx:
        return pd.read_sql(text(sql), cx, params=params)


def leer_sql(archivo):
    """Devuelve el texto de un script: un nombre dentro de sql/ o una ruta completa."""
    ruta = Path(archivo) if Path(archivo).is_absolute() else config.SQL_DIR / archivo
    return ruta.read_text(encoding="utf-8")


def ejecutar_sql(archivo):
    """Ejecuta un archivo .sql completo dentro de una transacción."""
    sql = leer_sql(archivo)
    with engine.begin() as cx:
        # Cursor directo del driver y SIN parámetros: así ni ':' ni '%' (p. ej. format('%I.%I')
        # en el script 04 del curso) se interpretan como marcadores de parámetro.
        cx.connection.cursor().execute(sql)
