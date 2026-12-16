"""
etl_hidrodatos.py · Pipeline del caso HidroDatos · Laboratorio No. 1 (Curso 11)

Se construye paso a paso sobre el código base del curso
(Recursos-Cuaderno-de-trabajo/04 Código Base/etl_hidrodatos.py).
Cada bloque indica el paso del laboratorio al que pertenece.

    Paso 1 · Preparar la base ........................ preparar_base()
    Paso 2 · Extraer ................................. (pendiente)
    Paso 3 · Cargar en Bronze ........................ (pendiente)
    Paso 4 · Transformar a Silver .................... (pendiente)
    Paso 5 · Construir Gold .......................... (pendiente)
    Paso 6 · Idempotencia ............................ (pendiente)
    Paso 7 · Manejo de errores ....................... (pendiente)
    Paso 8 · Marca de agua y doble ejecución ......... (pendiente)

Configuración: lee el archivo .env de la raíz del repositorio (PG_URL, API_URL, DATOS_DIR).
"""
import os
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------
LAB_DIR = Path(__file__).resolve().parent          # .../curso_11/laboratorio_1
RAIZ = LAB_DIR.parent                               # .../curso_11 (donde está el .env)
load_dotenv(RAIZ / ".env")

PG_URL = os.environ["PG_URL"]                       # sin valor por defecto: nunca credenciales en el código
API_URL = os.environ.get("API_URL", "http://localhost:8000")

# DATOS_DIR en el .env es relativo a la raíz del repo; se resuelve aquí para que
# funcione igual desde el notebook (cwd = laboratorio_1) o desde la terminal.
_datos = Path(os.environ.get("DATOS_DIR", "Recursos-Cuaderno-de-trabajo/01-Datasets"))
DATOS_DIR = _datos if _datos.is_absolute() else RAIZ / _datos
SQL_DIR = LAB_DIR / "sql"
CRS_TRABAJO = 32617

engine = create_engine(PG_URL, future=True)


def resumen_configuracion():
    """Muestra la configuración sin exponer la contraseña."""
    url = engine.url
    return {"host": url.host, "puerto": url.port, "base": url.database, "usuario": url.username,
            "api": API_URL, "datos_dir": str(DATOS_DIR.relative_to(RAIZ)), "datos_dir_existe": DATOS_DIR.is_dir()}


def consulta(sql, **params):
    """Ejecuta un SELECT y devuelve un DataFrame (útil para evidencias en el notebook)."""
    with engine.connect() as cx:
        return pd.read_sql(text(sql), cx, params=params)


# ---------------------------------------------------------------------------
# Paso 1 · Preparar la base
# ---------------------------------------------------------------------------
def ejecutar_sql(archivo):
    """Ejecuta un archivo .sql completo dentro de una transacción."""
    sql = (SQL_DIR / archivo).read_text(encoding="utf-8")
    with engine.begin() as cx:
        cx.exec_driver_sql(sql)      # exec_driver_sql: el SQL va tal cual, sin interpretar ':' como parámetros


def preparar_base():
    """Paso 1: crea esquemas y etl_control.watermark (idempotente)."""
    ejecutar_sql("01_preparar_base.sql")


# ---------------------------------------------------------------------------
# Infraestructura común (del código base del curso; se usa desde el Paso 2)
# ---------------------------------------------------------------------------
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
