"""
verificacion · Pruebas de idempotencia (Paso 6) y de doble ejecución (Paso 8).

Idempotente = ejecutar el pipeline otra vez con los mismos datos deja las tablas
EXACTAMENTE iguales. Para comprobarlo no basta contar filas: dos tablas con el
mismo número de filas pueden tener valores distintos. Por eso se calcula una
HUELLA por tabla: un MD5 de todas sus filas (solo columnas de negocio).
"""
import pandas as pd
from sqlalchemy import text

from .db import engine

TABLAS_VERIFICADAS = [
    "silver.activos", "silver.ordenes_trabajo", "silver.lecturas", "silver.estaciones", "silver.subcuencas",
    "gold.disponibilidad_activos_diaria", "gold.lluvia_subcuenca_diaria",
]

_COLUMNAS = """SELECT column_name FROM information_schema.columns
               WHERE table_schema = :e AND table_name = :t AND column_name NOT LIKE '\\_%'
               ORDER BY ordinal_position"""
_CLAVE = """SELECT a.attname FROM pg_index i
            JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
            WHERE i.indrelid = CAST(:tabla AS regclass) AND i.indisprimary
            ORDER BY array_position(i.indkey, a.attnum)"""


def _partes(tabla):
    esquema, nombre = tabla.split(".")
    return esquema, nombre


def huella(tablas=TABLAS_VERIFICADAS):
    """Filas y MD5 del contenido de cada tabla. Excluye las columnas técnicas (_id_ejecucion,
    _fecha_carga), que cambian en cada corrida sin que cambie el dato. Las filas se ordenan
    antes de agregarlas, así que la huella no depende del orden físico en disco."""
    filas = []
    with engine.connect() as cx:
        for tabla in tablas:
            esquema, nombre = _partes(tabla)
            cols = [r[0] for r in cx.execute(text(_COLUMNAS), {"e": esquema, "t": nombre})]
            fila = "ROW(" + ", ".join(f'"{c}"' for c in cols) + ")::text"
            n, md5 = cx.execute(text(f"SELECT COUNT(*), md5(COALESCE(string_agg(h, '' ORDER BY h), '')) "
                                     f"FROM (SELECT md5({fila}) AS h FROM {tabla}) x")).one()
            filas.append({"tabla": tabla, "filas": n, "huella_md5": md5})
    return pd.DataFrame(filas)


def comparar_huellas(antes, despues):
    """Une dos huellas y marca si cada tabla quedó idéntica."""
    df = antes.merge(despues, on="tabla", suffixes=("_antes", "_despues"))
    df["identica"] = (df["filas_antes"] == df["filas_despues"]) & (df["huella_md5_antes"] == df["huella_md5_despues"])
    df["huella_md5_antes"] = df["huella_md5_antes"].str[:12] + "…"
    df["huella_md5_despues"] = df["huella_md5_despues"].str[:12] + "…"
    return df


def duplicados_por_clave(tablas=TABLAS_VERIFICADAS):
    """Para cada tabla: su clave primaria (leída del catálogo, no escrita a mano) y cuántas
    filas sobran respecto de las claves distintas. Debe ser 0 en todas."""
    filas = []
    with engine.connect() as cx:
        for tabla in tablas:
            clave = [r[0] for r in cx.execute(text(_CLAVE), {"tabla": tabla})]
            lista = ", ".join(f'"{c}"' for c in clave)
            n, distintas = cx.execute(text(f"SELECT COUNT(*), COUNT(DISTINCT ({lista})) FROM {tabla}")).one() \
                if len(clave) > 1 else cx.execute(text(f"SELECT COUNT(*), COUNT(DISTINCT {lista}) FROM {tabla}")).one()
            filas.append({"tabla": tabla, "clave_primaria": ", ".join(clave), "filas": n,
                          "claves_distintas": distintas, "duplicados": n - distintas})
    return pd.DataFrame(filas)
