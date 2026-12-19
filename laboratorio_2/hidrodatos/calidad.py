"""
calidad · Paso 3 del Laboratorio 2: validación de las lecturas (F3) con Pandera.

Se ejecuta ENTRE Bronze y Silver, sobre el lote de un run_id:

    bronze.lecturas_api ──▶ preparar_tipos ──▶ copias exactas (R05) ──▶ esquema CRÍTICO ──▶ válidos
         (texto crudo)       (igual que 04c)      se descartan              lazy=True        │
                                                                              │              ▼
                                                                         rechazados   esquema de ADVERTENCIAS
                                                                        (→ cuarentena,   lazy=True: no rechaza,
                                                                           Paso 4)        solo registra

Parte de Recursos-Cuaderno-de-trabajo/04 Código Base/validaciones_calidad.py y
resuelve sus TODO:
  · las estaciones válidas se leen del catálogo F4 cargado en Bronze, no de una lista fija;
  · preparar_tipos acepta los DOS formatos de ts de F3 y la coma decimal (el código base
    solo aceptaba ISO con 'T' y, con errors="coerce", volvía nulos los '0,8' sin avisar);
  · se agregan las reglas de la matriz que faltaban (unicidad, granularidad, formatos,
    evento extremo) y la severidad: dos esquemas, uno crítico y uno de advertencias;
  · cada falla de Pandera se traduce al id de la matriz (R01…R12) para la cuarentena y el reporte.

Con pandas 3 las fechas se crean como datetime64[us]; el esquema del código base pedía
datetime64[ns] y fallaba por tipo. preparar_tipos fija la unidad.
"""
from dataclasses import dataclass, field

import pandas as pd
import pandera.pandas as pa
from pandera.pandas import Check, Column
from sqlalchemy import text

from . import reglas
from .db import engine

COLUMNAS_NEGOCIO = ["estacion_id", "ts", "lluvia_mm", "nivel_m", "temp_c"]
_ISO = r"^\d{4}-\d{2}-\d{2}[T ]\d{1,2}:\d{2}(:\d{2})?$"
_DMY = r"^\d{1,2}/\d{1,2}/\d{4} \d{1,2}:\d{2}$"


# ── Lectura y tipificación ─────────────────────────────────────────────────────────────────
def leer_lote(run_id):
    """El lote de F3 tal como quedó en Bronze (todo texto), con su _hash_registro."""
    with engine.connect() as cx:
        return pd.read_sql(text("SELECT estacion_id, ts, lluvia_mm, nivel_m, temp_c, _hash_registro "
                                "FROM bronze.lecturas_api WHERE _id_ejecucion = :r ORDER BY _hash_registro"),
                           cx, params={"r": run_id})


def estaciones_catalogo():
    """estacion_id del catálogo F4 cargado en Bronze en esta ejecución. Se usa Bronze y no Silver
    porque la validación corre ANTES de Silver: en la primera carga silver.estaciones aún está vacía."""
    with engine.connect() as cx:
        return set(cx.execute(text("SELECT UPPER(TRIM(estacion_id)) FROM bronze.estaciones")).scalars())


def preparar_tipos(df):
    """Texto crudo de Bronze → tipos, con la MISMA lógica que sql/04c_silver_lecturas.sql.
    · ts: ISO 8601 (con 'T' o espacio) o dd/mm/aaaa h:mm. Un valor con formato correcto pero
      fecha imposible (2026-10-32) queda NaT, igual que pg_input_is_valid() en Silver.
    · lluvia_mm, nivel_m, temp_c: coma decimal → punto; lo que no es número queda NaN.
    Agrega dos columnas auxiliares para las reglas de formato: _formato_ts y _coma_decimal."""
    out = df.copy()
    crudo_ts = out["ts"].astype("str").str.strip()
    es_iso, es_dmy = crudo_ts.str.match(_ISO, na=False), crudo_ts.str.match(_DMY, na=False)
    ts = pd.Series(pd.NaT, index=out.index, dtype="datetime64[ns]")
    ts[es_iso] = pd.to_datetime(crudo_ts[es_iso].str.replace("T", " "), format="ISO8601", errors="coerce")
    ts[es_dmy] = pd.to_datetime(crudo_ts[es_dmy], format="%d/%m/%Y %H:%M", errors="coerce")
    out["ts"] = ts.astype("datetime64[ns]")
    out["_formato_ts"] = es_iso.map({True: "iso"}).where(es_iso, es_dmy.map({True: "dmy"})).fillna("otro")
    out["_coma_decimal"] = out["lluvia_mm"].astype("str").str.contains(",", regex=False, na=False)
    out["estacion_id"] = out["estacion_id"].str.strip().str.upper()
    for c in ["lluvia_mm", "nivel_m", "temp_c"]:
        out[c] = pd.to_numeric(out[c].astype("str").str.strip().str.replace(",", ".", regex=False),
                               errors="coerce").astype("float64")
    return out


# ── Esquemas Pandera construidos desde la matriz ──────────────────────────────────────────
# Por columna: lista de (id de regla, check) EN ORDEN. Pandera informa cada falla con la
# posición del check en su columna (check_number); con esa posición se recupera la regla.
# Los nulos no son un check sino nullable=False: NULOS dice a qué regla corresponde cada uno.

def _checks_criticos(estaciones, ahora):
    return {
        "estacion_id": [("R03", Check.str_matches(r"^EST-\d{3}$")),
                        ("R04", Check.isin(sorted(estaciones)))],
        "ts":          [("R06", Check.le(ahora))],
        "lluvia_mm":   [("R01", Check.in_range(0, 200))],
        "nivel_m":     [("R10", Check.in_range(0, 10))],
        "temp_c":      [("R09", Check.in_range(10, 45))],
    }


NULOS = {"estacion_id": "R03",   # sin estación no hay formato válido
         "ts": "R07",            # NaT = formato no reconocido o fecha imposible: la parte CRÍTICA de R07
         "lluvia_mm": "R02"}     # campo obligatorio del contrato
OPCIONALES = {"nivel_m", "temp_c"}

CHECKS_ADVERTENCIA = {
    "_formato_ts":   [("R07", Check.eq("iso"))],
    "_coma_decimal": [("R08", Check.eq(False))],
    "lluvia_mm":     [("R11", Check.le(50, ignore_na=True))],
    "ts":            [("R12", Check(lambda s: (s.dt.minute % 15 == 0) & (s.dt.second == 0), element_wise=False,
                                    ignore_na=True))],
}
TIPOS = {"estacion_id": str, "ts": "datetime64[ns]", "lluvia_mm": float, "nivel_m": float, "temp_c": float,
         "_formato_ts": str, "_coma_decimal": bool}


def _esquema(checks, nulos, unicos=None):
    columnas = {c: Column(TIPOS[c], [chk for _, chk in lista], nullable=c not in nulos, required=True)
                for c, lista in checks.items()}
    return pa.DataFrameSchema(columnas, unique=unicos, strict=False, coerce=False)


def _mapa(checks):
    return {(c, i): rid for c, lista in checks.items() for i, (rid, _) in enumerate(lista)}


def esquemas(estaciones, ahora=None):
    """Devuelve el esquema crítico y el de advertencias, cada uno con SU mapa
    (columna, n.º de check) → regla. Un mapa por esquema: la misma columna tiene un check 0
    en cada uno (lluvia_mm: R01 crítico y R11 advertencia) y un mapa común los confundiría."""
    ahora = ahora or pd.Timestamp.now()
    criticos = _checks_criticos(estaciones, ahora)
    critico = _esquema(criticos, nulos=set(NULOS), unicos=["estacion_id", "ts"])
    advertencia = _esquema(CHECKS_ADVERTENCIA, nulos=set())
    return (critico, _mapa(criticos)), (advertencia, _mapa(CHECKS_ADVERTENCIA))


# ── Validación ─────────────────────────────────────────────────────────────────────────────
@dataclass
class ResultadoValidacion:
    validos: pd.DataFrame               # tipificados, sin copias exactas ni rechazados → Silver
    rechazados: pd.DataFrame            # registro ORIGINAL de Bronze + regla + motivo → cuarentena
    advertencias: pd.DataFrame          # _hash_registro + regla + motivo (pasan a Silver)
    descartados: pd.DataFrame           # copias exactas (R05): no se rechazan, se descartan
    fallas: pd.DataFrame = field(repr=False)   # failure_cases de Pandera con su regla

    def resumen(self):
        """Fallas por regla, como la columna N.º fallas de la matriz."""
        n = pd.concat([self.rechazados[["regla"]], self.advertencias[["regla"]],
                       pd.DataFrame({"regla": ["R05"] * len(self.descartados)})])
        conteo = n.groupby("regla").size()
        m = reglas.matriz().query("fuente == 'F3'")[["id", "campo", "tipo", "severidad"]]
        return m.assign(fallas_pandera=m["id"].map(conteo).fillna(0).astype(int)).reset_index(drop=True)


def _traducir(err, mapa, df_tipado):
    """failure_cases de Pandera → una fila por (índice, regla) con un motivo legible."""
    f = err.failure_cases.copy()
    if f["index"].isna().any():          # falla de ESTRUCTURA (columna ausente o tipo incorrecto)
        raise ValueError("El lote no cumple el esquema del contrato: "
                         + "; ".join(f.loc[f["index"].isna(), ["column", "check"]].astype(str).agg(" ".join, axis=1)))
    def regla_de(fila):
        if fila["check"] == "not_nullable":
            return NULOS.get(fila["column"])
        if fila["check"] == "multiple_fields_uniqueness":
            return "R05"
        return mapa[(fila["column"], int(fila["check_number"]))]
    f["regla"] = f.apply(regla_de, axis=1)
    f["index"] = f["index"].astype(int)
    f = f.drop_duplicates(["index", "regla"])        # la unicidad informa una fila por columna de la clave
    # Motivo legible: valor encontrado + criterio de la matriz (no la firma del check de Pandera,
    # que en isin() lista las 40 estaciones)
    f["motivo"] = f.apply(lambda r: "clave (estacion_id, ts) repetida con contenido distinto" if r["regla"] == "R05"
                          else f"{r['column']} = {r['failure_case']} · {reglas.regla(r['regla']).criterio}", axis=1)
    f["_hash_registro"] = df_tipado.loc[f["index"], "_hash_registro"].values
    return f[["index", "_hash_registro", "regla", "column", "check", "failure_case", "motivo"]]


def validar_lecturas(run_id=None, lote=None, estaciones=None, ahora=None):
    """Valida un lote de F3 con Pandera en modo lazy (todas las fallas, no solo la primera).
    Por defecto lee el lote de run_id en Bronze y el catálogo F4 de Bronze. Para probar con
    otros datos (p. ej. la muestra de la Actividad 2.1) se pasan 'lote' y 'estaciones'."""
    crudo = leer_lote(run_id) if lote is None else lote.copy()
    faltan = [c for c in COLUMNAS_NEGOCIO if c not in crudo.columns]
    if faltan:                                             # estructura: se retiene el lote completo
        raise ValueError(f"El lote no cumple el esquema del contrato: faltan las columnas {faltan}")
    if "_hash_registro" not in crudo:                      # muestras externas: hash del contenido
        crudo["_hash_registro"] = pd.util.hash_pandas_object(crudo[COLUMNAS_NEGOCIO], index=False).astype(str)
    estaciones = estaciones_catalogo() if estaciones is None else set(estaciones)
    (critico, mapa_crit), (advertencia, mapa_adv) = esquemas(estaciones, ahora)

    # R05 · copias exactas: mismo hash = mismo contenido. Se conserva la primera.
    copia = crudo.duplicated("_hash_registro", keep="first")
    descartados, crudo = crudo[copia], crudo[~copia].reset_index(drop=True)
    df = preparar_tipos(crudo)

    # Esquema crítico: lo que falle aquí va a cuarentena con el registro ORIGINAL de Bronze
    vacio = pd.DataFrame(columns=["index", "_hash_registro", "regla", "column", "check", "failure_case", "motivo"])
    try:
        critico.validate(df, lazy=True)
        f_crit = vacio
    except pa.errors.SchemaErrors as err:
        f_crit = _traducir(err, mapa_crit, df)
    idx_rech = sorted(f_crit["index"].unique())
    motivos = f_crit.groupby("index").agg(regla=("regla", lambda s: ", ".join(sorted(s.unique()))),
                                          motivo=("motivo", "; ".join))
    rechazados = crudo.loc[idx_rech, COLUMNAS_NEGOCIO + ["_hash_registro"]].join(motivos)

    # Esquema de advertencias: solo sobre los que pasaron; no rechaza, registra
    validos = df.drop(index=idx_rech)
    try:
        advertencia.validate(validos, lazy=True)
        f_adv = vacio
    except pa.errors.SchemaErrors as err:
        f_adv = _traducir(err, mapa_adv, df)
    advertencias = f_adv[["_hash_registro", "regla", "motivo"]].reset_index(drop=True)

    return ResultadoValidacion(
        validos=validos.drop(columns=["_formato_ts", "_coma_decimal"]).reset_index(drop=True),
        rechazados=rechazados.reset_index(drop=True),
        advertencias=advertencias,
        descartados=descartados.reset_index(drop=True),
        fallas=pd.concat([f_crit.assign(severidad=reglas.CRITICA),
                          f_adv.assign(severidad=reglas.ADVERTENCIA)], ignore_index=True))


def contrastar_linea_base(resultado, linea_base):
    """Paso 3: Pandera vs. la línea base SQL del Paso 1, regla por regla."""
    r = resultado.resumen().merge(linea_base[["id", "fallas_linea_base"]], on="id")
    return r.assign(coincide=r.fallas_pandera == r.fallas_linea_base)
