"""
extraccion · Paso 2: una función por fuente.

Cada función SOLO extrae y devuelve el dato tal como llega de la fuente. No
transforma, no carga y no mueve la marca de agua: eso ocurre en los pasos 3, 4
y 8. Así cada responsabilidad se puede probar por separado.

    F1 extraer_ordenes()   incremental por updated_at
    F2 extraer_activos()   completa
    F3 extraer_lecturas()  incremental con ?desde= (paginación y reintentos)
    F4 extraer_estaciones() / F5 extraer_subcuencas()   completa, en el CRS original
    (extraer_geo() devuelve ambas)

Los parámetros opcionales (archivo, api_url, espera) permiten provocar fallas en
las pruebas del Paso 7 sin tocar los datos reales.
"""
import time
from datetime import datetime

import pandas as pd
import requests
from sqlalchemy import text

from . import config
from .control import leer_watermark
from .db import engine

FORMATOS_TS = ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M")   # los 2 formatos vistos en F3 + variante


def extraer_activos(archivo=None):
    """F2 · CARGA COMPLETA. Catálogo CSV semanal de ~1 500 filas sin campo de control:
    se lee entero en cada ejecución. dtype=str conserva el texto original (ceros a la
    izquierda, fechas, variantes de 'tipo') para que Bronze guarde exactamente lo recibido."""
    archivo = archivo or config.DATOS_DIR / "F2_activos" / "activos_catalogo.csv"
    return pd.read_csv(archivo, dtype=str, keep_default_na=False, na_values=[""])


def extraer_ordenes(desde=None):
    """F1 · INCREMENTAL POR MARCA DE AGUA. Lee solo las órdenes con updated_at > marca.
    'desde' permite forzar otra marca (para pruebas); por defecto usa etl_control.watermark.
    Devuelve (DataFrame, marca_usada, marca_propuesta)."""
    wm = desde if desde is not None else leer_watermark("ordenes_trabajo")
    df = pd.read_sql(text("SELECT * FROM mant.ordenes_trabajo WHERE updated_at > :wm ORDER BY updated_at"),
                     engine, params={"wm": wm})
    propuesta = df["updated_at"].max() if len(df) else wm      # sin filas nuevas, la marca no se mueve
    return df, wm, propuesta


def _get_con_reintentos(url, params, intentos=3, espera=5, timeout=10):
    """Cliente HTTP del código base del curso: reintenta ante errores 5xx o de conexión,
    con espera exponencial (5 s, 10 s). Los errores 4xx no se reintentan: no se arreglan solos."""
    motivo = ""
    for k in range(1, intentos + 1):
        try:
            r = requests.get(url, params=params, timeout=timeout)
            if r.status_code < 500:
                r.raise_for_status()
                return r.json()
            motivo = f"HTTP {r.status_code}"
        except (requests.ConnectionError, requests.Timeout) as e:
            motivo = type(e).__name__
        if k < intentos:
            print(f"  Intento {k} fallido ({motivo}); nuevo intento en {espera * 2 ** (k - 1)} s")
            time.sleep(espera * 2 ** (k - 1))
    raise RuntimeError(f"La API no respondió después de {intentos} intentos ({motivo})")


def parsear_ts(serie):
    """Convierte ts de texto a datetime probando los formatos conocidos de F3 (ISO y dd/mm/aaaa).
    Lo que no encaja en ningún formato queda NaT (se tratará como inválido en Silver)."""
    resultado = pd.Series(pd.NaT, index=serie.index, dtype="datetime64[ns]")
    for fmt in FORMATOS_TS:
        faltan = resultado.isna()
        resultado[faltan] = pd.to_datetime(serie[faltan], format=fmt, errors="coerce")
    return resultado


def marca_propuesta_lecturas(df, marca_actual, ahora=None):
    """TODO del código base resuelto: ¿qué valor debe tomar la nueva marca de agua de F3?
    El máximo ts VÁLIDO y NO FUTURO. Si se usara el máximo a secas, las 12 lecturas de 2027
    llevarían la marca al futuro y desde entonces ?desde= no traería ninguna lectura real."""
    ahora = ahora or datetime.now()
    ts = parsear_ts(df["ts"]) if len(df) else pd.Series(dtype="datetime64[ns]")
    validos = ts[ts.notna() & (ts <= ahora)]
    return max(validos.max(), marca_actual) if len(validos) else marca_actual


def extraer_lecturas(desde=None, limite=10000, api_url=None, espera=5):
    """F3 · INCREMENTAL CON ?desde=. Recorre todas las páginas de la API.
    Todo se guarda como TEXTO (None se conserva como nulo): Bronze debe recibir "0,8"
    tal cual; convertir aquí lo volvería nulo y se perdería la evidencia.
    Devuelve (DataFrame, marca_usada, marca_propuesta, paginas)."""
    wm = desde if desde is not None else leer_watermark("lecturas_api")
    registros, pagina = [], 1
    while True:
        resp = _get_con_reintentos(f"{api_url or config.API_URL}/lecturas",
                                   {"desde": wm.strftime("%Y-%m-%dT%H:%M:%S"), "pagina": pagina, "limite": limite},
                                   espera=espera)
        registros.extend(resp["datos"])
        if pagina >= resp["total_paginas"]:
            break
        pagina += 1
    df = pd.DataFrame(registros, columns=["estacion_id", "ts", "lluvia_mm", "nivel_m", "temp_c"])
    df = df.astype(object).map(lambda v: None if v is None else str(v))
    return df, wm, marca_propuesta_lecturas(df, wm), pagina


def extraer_estaciones(archivo=None):
    """F4 · CARGA COMPLETA con GeoPandas, en su CRS ORIGINAL (EPSG:32617)."""
    import geopandas as gpd
    return gpd.read_file(archivo or config.DATOS_DIR / "F4_estaciones" / "estaciones.gpkg")


def extraer_subcuencas(archivo=None):
    """F5 · CARGA COMPLETA con GeoPandas, en su CRS ORIGINAL (EPSG:4326).
    Reproyectar es una transformación y corresponde a Silver (Paso 4)."""
    import geopandas as gpd
    return gpd.read_file(archivo or config.DATOS_DIR / "F5_subcuencas" / "subcuencas.shp")


def extraer_geo():
    """F4 y F5 juntas (usada en el Paso 2 del notebook)."""
    return extraer_estaciones(), extraer_subcuencas()
