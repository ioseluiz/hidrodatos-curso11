"""
entorno · Paso 0 (reiniciar el entorno de práctica) y Paso 1 (preparar la base).
"""
from . import config
from .db import ejecutar_sql


def reiniciar_entorno():
    """Paso 0: ejecuta el script 04 del curso. Borra las tablas de Bronze, vacía Silver,
    Gold, cuarentena y auditoría, y devuelve las marcas de agua a 1900-01-01.
    NO toca la fuente mant.ordenes_trabajo. Hace reproducible el notebook."""
    ejecutar_sql(config.SCRIPTS_CURSO / "04_reiniciar_entorno.sql")


def preparar_base():
    """Paso 1: crea los esquemas y etl_control.watermark (idempotente)."""
    ejecutar_sql("01_preparar_base.sql")
