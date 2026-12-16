"""
etl_hidrodatos.py · Pipeline del caso HidroDatos · Laboratorio No. 1 (Curso 11)

Se construye paso a paso sobre el código base del curso
(Recursos-Cuaderno-de-trabajo/04 Código Base/etl_hidrodatos.py).
Cada bloque indica el paso del laboratorio al que pertenece.

    Paso 0 · Reiniciar el entorno de práctica ........ reiniciar_entorno()
    Paso 1 · Preparar la base ........................ preparar_base()
    Paso 2 · Extraer ................................. extraer_activos(), extraer_ordenes(),
                                                       extraer_lecturas(), extraer_geo()
    Paso 3 · Cargar en Bronze ........................ agregar_columnas_tecnicas(), cargar_bronze()
    Paso 4 · Transformar a Silver .................... preparar_homologacion(), cargar_silver()
                                                       (SQL en sql/02_homologacion.sql y sql/04*_silver_*.sql)
    Paso 5 · Construir Gold .......................... construir_gold() (sql/05a y 05b)
    Paso 6 · Idempotencia ............................ (pendiente)
    Paso 7 · Manejo de errores ....................... (pendiente)
    Paso 8 · Marca de agua y doble ejecución ......... (pendiente)

Configuración: lee el archivo .env de la raíz del repositorio (PG_URL, API_URL, DATOS_DIR).
"""
import os
import time
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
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
# Paso 0 · Reiniciar el entorno de práctica (para que el notebook sea reproducible)
# ---------------------------------------------------------------------------
SCRIPTS_CURSO = RAIZ / "Recursos-Cuaderno-de-trabajo" / "02 Base de datos"


def reiniciar_entorno():
    """Ejecuta el script 04 del curso: borra las tablas de Bronze, vacía Silver, Gold,
    cuarentena y auditoría, y devuelve las marcas de agua a 1900-01-01.
    NO toca la fuente mant.ordenes_trabajo."""
    ejecutar_sql(SCRIPTS_CURSO / "04_reiniciar_entorno.sql")


# ---------------------------------------------------------------------------
# Paso 1 · Preparar la base
# ---------------------------------------------------------------------------
def ejecutar_sql(archivo):
    """Ejecuta un archivo .sql completo dentro de una transacción.
    'archivo' puede ser un nombre dentro de sql/ o una ruta completa."""
    ruta = Path(archivo) if Path(archivo).is_absolute() else SQL_DIR / archivo
    sql = ruta.read_text(encoding="utf-8")
    with engine.begin() as cx:
        # Cursor directo del driver y SIN parámetros: así ni ':' ni '%' (p. ej. format('%I.%I')
        # en el script 04 del curso) se interpretan como marcadores de parámetro.
        cx.connection.cursor().execute(sql)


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


# ---------------------------------------------------------------------------
# Paso 2 · Extraer
#   Cada función SOLO extrae y devuelve el dato tal como llega de la fuente.
#   No transforma, no carga y no mueve la marca de agua: eso ocurre en los
#   pasos 3, 4 y 8. Así cada responsabilidad se puede probar por separado.
# ---------------------------------------------------------------------------
FORMATOS_TS = ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M")   # los 2 formatos vistos en F3 + variante


def extraer_activos():
    """F2 · CARGA COMPLETA. Catálogo CSV semanal de ~1 500 filas sin campo de control:
    se lee entero en cada ejecución. dtype=str conserva el texto original (ceros a la
    izquierda, fechas, variantes de 'tipo') para que Bronze guarde exactamente lo recibido."""
    archivo = DATOS_DIR / "F2_activos" / "activos_catalogo.csv"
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


def extraer_lecturas(desde=None, limite=10000):
    """F3 · INCREMENTAL CON ?desde=. Recorre todas las páginas de la API.
    Todo se guarda como TEXTO (None se conserva como nulo): Bronze debe recibir "0,8"
    tal cual; convertir aquí lo volvería nulo y se perdería la evidencia.
    Devuelve (DataFrame, marca_usada, marca_propuesta, paginas)."""
    wm = desde if desde is not None else leer_watermark("lecturas_api")
    registros, pagina = [], 1
    while True:
        resp = _get_con_reintentos(f"{API_URL}/lecturas",
                                   {"desde": wm.strftime("%Y-%m-%dT%H:%M:%S"), "pagina": pagina, "limite": limite})
        registros.extend(resp["datos"])
        if pagina >= resp["total_paginas"]:
            break
        pagina += 1
    df = pd.DataFrame(registros, columns=["estacion_id", "ts", "lluvia_mm", "nivel_m", "temp_c"])
    df = df.astype(object).map(lambda v: None if v is None else str(v))
    return df, wm, marca_propuesta_lecturas(df, wm), pagina


def extraer_geo():
    """F4 y F5 · CARGA COMPLETA con GeoPandas. Se leen en su CRS ORIGINAL (F4 en 32617,
    F5 en 4326): reproyectar es una transformación y corresponde a Silver (Paso 4)."""
    import geopandas as gpd
    estaciones = gpd.read_file(DATOS_DIR / "F4_estaciones" / "estaciones.gpkg")
    subcuencas = gpd.read_file(DATOS_DIR / "F5_subcuencas" / "subcuencas.shp")
    return estaciones, subcuencas


# ---------------------------------------------------------------------------
# Paso 3 · Cargar en Bronze
#   Bronze = el dato TAL COMO LLEGÓ + 4 columnas técnicas. No se limpia, no se
#   deduplica y no se convierten tipos. El modo de escritura sigue al patrón de
#   extracción: lo incremental se ACUMULA (append), lo completo se REEMPLAZA.
# ---------------------------------------------------------------------------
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
    import hashlib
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
    Devuelve el número de filas escritas."""
    tabla, modo, _ = TABLAS_BRONZE[fuente]
    lote = agregar_columnas_tecnicas(df, fuente, run_id)
    with engine.begin() as cx:
        if hasattr(lote, "to_postgis") and "geometry" in lote.columns:
            lote.to_postgis(tabla, cx, schema="bronze", if_exists=modo, index=False)
        else:
            lote.to_sql(tabla, cx, schema="bronze", if_exists=modo, index=False, chunksize=10000)
    return len(lote)


# ---------------------------------------------------------------------------
# Paso 4 · Transformar a Silver
#   Las transformaciones se hacen en SQL DENTRO de PostgreSQL (enfoque ELT):
#   el dato ya está en Bronze y el motor de la base hace el trabajo.
#   Todo Silver se escribe en UNA transacción: o se actualizan todas las tablas
#   o ninguna (si se cae la conexión a mitad, no quedan cargas parciales).
# ---------------------------------------------------------------------------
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
    """Paso 4: transforma Bronze → Silver.
    · Fuentes incrementales (F1, F3): solo el lote de este run_id y UPSERT por clave natural.
    · Fuentes completas (F2, F4, F5): TRUNCATE + INSERT de la versión vigente en Bronze.
    Devuelve un DataFrame con filas leídas, insertadas, actualizadas y descartadas por tabla."""
    preparar_homologacion()
    resultados = []
    with engine.begin() as cx:                                    # una sola transacción para todo Silver
        for tabla, script, origen, estrategia in PASOS_SILVER:
            incremental = estrategia == "UPSERT"
            filtro = " WHERE _id_ejecucion = :run_id" if incremental else ""
            leidas = cx.execute(text(f"SELECT COUNT(*) FROM {origen}{filtro}"), {"run_id": run_id}).scalar()
            if not incremental:
                cx.execute(text(f"TRUNCATE {tabla}"))
            sql = (SQL_DIR / script).read_text(encoding="utf-8")
            params = {"run_id": run_id} if ":run_id" in sql else {}
            r = cx.execute(text(sql), params).mappings().one()
            total = cx.execute(text(f"SELECT COUNT(*) FROM {tabla}")).scalar()
            resultados.append({"tabla": tabla, "origen": origen, "estrategia": estrategia,
                               "filas_bronze_leidas": leidas, "insertadas": r["insertadas"],
                               "actualizadas": r["actualizadas"], "descartadas": r["descartadas"],
                               "total_en_silver": total})
    return pd.DataFrame(resultados)


# ---------------------------------------------------------------------------
# Paso 5 · Construir Gold
#   Reemplazo de PARTICIÓN POR FECHA: se recalculan solo los días que tocó esta
#   ejecución (o un rango explícito). DELETE + INSERT en una transacción.
# ---------------------------------------------------------------------------
PASOS_GOLD = [
    ("gold.disponibilidad_activos_diaria", "05a_gold_disponibilidad.sql", "_fechas_disponibilidad"),
    ("gold.lluvia_subcuenca_diaria",       "05b_gold_lluvia.sql",         "_fechas_lluvia"),
]


def construir_gold(run_id, desde=None, hasta=None):
    """Paso 5: construye los dos productos Gold.
    Sin desde/hasta: recalcula las fechas tocadas por este run_id.
    Con desde/hasta: recalcula ese rango completo (útil para reprocesos).
    Devuelve por producto: fechas recalculadas, filas borradas, insertadas y total."""
    params = {"run_id": run_id, "desde": desde, "hasta": hasta}
    resultados = []
    with engine.begin() as cx:
        for tabla, script, tabla_fechas in PASOS_GOLD:
            sentencias = [s.strip() for s in (SQL_DIR / script).read_text(encoding="utf-8").split(";") if s.strip()]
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
