"""
reglas · Pasos 1 y 2 del Laboratorio 2: matriz de reglas de calidad y severidad.

La matriz del cuaderno vive aquí como DATOS, no como texto suelto: es la única
fuente de verdad. La misma lista sirve para:
    · mostrar la matriz en el notebook y en respuestas_cuaderno.md (Paso 1),
    · clasificar por severidad (Paso 2),
    · construir el esquema Pandera y la cuarentena (Paso 3 y 4),
    · agrupar los indicadores por dimensión del reporte de calidad (Paso 6).

Severidad (definición del cuaderno):
    Crítica     → el registro va a cuarentena y NO llega a Silver.
    Advertencia → el registro pasa a Silver y la falla queda registrada.

Cada regla trae una consulta de LÍNEA BASE: cuenta sobre Bronze cuántos
registros la incumplen ANTES de implementar la validación. Esa cifra se
contrasta en el Paso 3 con lo que reporte Pandera (deben coincidir).
Los umbrales salen del contrato de datos de la Actividad 2.2.
"""
from dataclasses import dataclass

import pandas as pd
from sqlalchemy import text

from .db import engine

CRITICA, ADVERTENCIA = "Crítica", "Advertencia"

# Lecturas del lote tipificadas igual que en Silver (sql/04c): ts en sus 2 formatos y coma decimal.
# Solo para MEDIR: la línea base no transforma ni escribe nada.
_LECTURAS = r"""
WITH crudo AS (
    SELECT b.*, CASE WHEN TRIM(b.ts) ~ '^\d{4}-\d{2}-\d{2}[T ]\d{1,2}:\d{2}(:\d{2})?$' THEN 'iso'
                     WHEN TRIM(b.ts) ~ '^\d{1,2}/\d{1,2}/\d{4} \d{1,2}:\d{2}$'       THEN 'dmy' END AS formato_ts
    FROM bronze.lecturas_api b WHERE b._id_ejecucion = :run_id
), l AS (
    SELECT c.*,
           CASE formato_ts WHEN 'iso' THEN REPLACE(TRIM(c.ts), 'T', ' ')::timestamp
                           WHEN 'dmy' THEN to_timestamp(TRIM(c.ts), 'DD/MM/YYYY HH24:MI')::timestamp END AS ts_t,
           CASE WHEN REPLACE(TRIM(c.lluvia_mm), ',', '.') ~ '^-?\d+(\.\d+)?$'
                THEN REPLACE(TRIM(c.lluvia_mm), ',', '.')::numeric END AS lluvia,
           c.nivel_m::numeric AS nivel, c.temp_c::numeric AS temp
    FROM crudo c
)
"""


@dataclass(frozen=True)
class Regla:
    id: str
    fuente: str          # F1 … F5
    campo: str
    tipo: str            # tipo de validación (columna del cuaderno)
    criterio: str        # criterio de aceptación
    severidad: str       # Crítica | Advertencia
    accion: str          # acción si falla
    dimension: str       # dimensión del reporte de calidad (Paso 6)
    linea_base: str      # SQL que devuelve un solo número: registros que fallan en Bronze/Silver


REGLAS = [
    # ── F3 · Lecturas (Pandera, entre Bronze y Silver) ──────────────────────────────────────
    Regla("R01", "F3", "lluvia_mm", "Rango",
          "0 ≤ lluvia_mm ≤ 200 por intervalo de 15 min", CRITICA, "Cuarentena", "Validez de rangos",
          _LECTURAS + "SELECT COUNT(*) FROM l WHERE lluvia < 0 OR lluvia > 200"),
    Regla("R02", "F3", "lluvia_mm", "Completitud",
          "lluvia_mm no nula (campo obligatorio del contrato)", CRITICA, "Cuarentena", "Completitud",
          _LECTURAS + "SELECT COUNT(*) FROM l WHERE lluvia IS NULL"),
    Regla("R03", "F3", "estacion_id", "Formato",
          "Cumple el patrón ^EST-\\d{3}$", CRITICA, "Cuarentena", "Validez de formato",
          _LECTURAS + r"SELECT COUNT(*) FROM l WHERE estacion_id IS NULL OR estacion_id !~ '^EST-\d{3}$'"),
    Regla("R04", "F3", "estacion_id", "Integridad referencial",
          "Existe en el catálogo F4 cargado en la misma ejecución", CRITICA, "Cuarentena y aviso al productor",
          "Integridad referencial",
          # bronze.estaciones y no silver: la validación corre ANTES de Silver (ver calidad.estaciones_catalogo)
          _LECTURAS + "SELECT COUNT(*) FROM l WHERE estacion_id NOT IN "
                      "(SELECT UPPER(TRIM(estacion_id)) FROM bronze.estaciones)"),
    Regla("R05", "F3", "(estacion_id, ts)", "Unicidad",
          "Una sola lectura por estación e instante", CRITICA,
          "Copia exacta: se conserva una y se descarta el resto · contenido distinto: cuarentena", "Unicidad",
          _LECTURAS + "SELECT COUNT(*) - COUNT(DISTINCT (estacion_id, ts_t)) FROM l"),
    Regla("R06", "F3", "ts", "Rango temporal",
          "ts ≤ momento de la carga (no futura)", CRITICA, "Cuarentena · no mueve la marca de agua",
          "Validez de rangos",
          _LECTURAS + "SELECT COUNT(*) FROM l WHERE ts_t > now()"),
    Regla("R07", "F3", "ts", "Formato",
          "ISO 8601 (AAAA-MM-DD HH:MM). dd/mm/aaaa h:mm se normaliza · otro formato: crítica",
          ADVERTENCIA, "Normalizar en Silver y registrar", "Validez de formato",
          _LECTURAS + "SELECT COUNT(*) FROM l WHERE formato_ts IS DISTINCT FROM 'iso'"),
    Regla("R08", "F3", "lluvia_mm", "Formato",
          "Número con punto decimal", ADVERTENCIA, "Normalizar la coma en Silver y registrar",
          "Validez de formato",
          _LECTURAS + "SELECT COUNT(*) FROM l WHERE lluvia_mm LIKE '%,%'"),
    Regla("R09", "F3", "temp_c", "Rango",
          "10 ≤ temp_c ≤ 45 · admite nulo", CRITICA, "Cuarentena", "Validez de rangos",
          _LECTURAS + "SELECT COUNT(*) FROM l WHERE temp < 10 OR temp > 45"),
    Regla("R10", "F3", "nivel_m", "Rango",
          "0 ≤ nivel_m ≤ 10 · admite nulo", CRITICA, "Cuarentena", "Validez de rangos",
          _LECTURAS + "SELECT COUNT(*) FROM l WHERE nivel < 0 OR nivel > 10"),
    Regla("R11", "F3", "lluvia_mm", "Rango (evento extremo)",
          "lluvia_mm ≤ 50 por intervalo de 15 min", ADVERTENCIA, "Pasa a Silver y se registra para revisión",
          "Validez de rangos",
          _LECTURAS + "SELECT COUNT(*) FROM l WHERE lluvia > 50 AND lluvia <= 200"),
    Regla("R12", "F3", "ts", "Formato (granularidad)",
          "Minutos ∈ {00, 15, 30, 45} y segundos = 00", ADVERTENCIA, "Pasa a Silver y se registra",
          "Validez de formato",
          _LECTURAS + "SELECT COUNT(*) FROM l WHERE EXTRACT(MINUTE FROM ts_t)::int % 15 <> 0 "
                      "OR EXTRACT(SECOND FROM ts_t) <> 0"),

    # ── F4 y F5 · Geoespaciales (GeoPandas + PostGIS) ───────────────────────────────────────
    Regla("G01", "F5", "geometry", "Geoespacial · validez",
          "Geometría válida (ST_IsValid) y CRS final EPSG:32617", CRITICA,
          "make_valid(); si sigue inválida, cuarentena", "Validez geoespacial",
          "SELECT COUNT(*) FROM bronze.subcuencas WHERE NOT ST_IsValid(geometry)"),
    Regla("G02", "F4", "geometry", "Geoespacial · CRS",
          "CRS de origen = EPSG:32617", CRITICA, "Detener la carga de F4 (assert)", "Validez geoespacial",
          "SELECT COUNT(*) FROM bronze.estaciones WHERE ST_SRID(geometry) <> 32617"),
    Regla("G03", "F4", "geometry", "Geoespacial · coordenadas",
          "Punto no nulo, no vacío y distinto de (0, 0)", CRITICA,
          "Cuarentena de la estación · sus lecturas pasan con advertencia", "Validez geoespacial",
          "SELECT COUNT(*) FROM bronze.estaciones WHERE geometry IS NULL OR ST_IsEmpty(geometry) "
          "OR (ST_X(geometry) = 0 AND ST_Y(geometry) = 0)"),
    Regla("G04", "F4", "geometry", "Geoespacial · dentro de la cuenca",
          "ST_Within(estación, unión de subcuencas F5)", ADVERTENCIA,
          "Se conserva marcada · su lluvia no entra a Gold · aviso al productor", "Validez geoespacial",
          "SELECT COUNT(*) FROM silver.estaciones e "
          "WHERE NOT ST_Within(e.geom, (SELECT ST_Union(geom) FROM silver.subcuencas))"),
    Regla("G05", "F5", "geometry", "Geoespacial · solapamiento",
          "Las subcuencas no se solapan (ST_Overlaps)", ADVERTENCIA,
          "Se registra el par y el área · revisión con el productor", "Validez geoespacial",
          "SELECT COUNT(*) FROM silver.subcuencas a JOIN silver.subcuencas b "
          "ON a.id_subcuenca < b.id_subcuenca AND ST_Overlaps(a.geom, b.geom)"),

    # ── F1 · Órdenes de trabajo (pendientes del Laboratorio 1, evidencia 4.7) ──────────────
    Regla("O01", "F1", "fecha_cierre", "Completitud condicional",
          "Si estado = CERRADA, fecha_cierre no nula", ADVERTENCIA, "Pasa a Silver y se registra",
          "Completitud",
          "SELECT COUNT(*) FROM silver.ordenes_trabajo WHERE estado = 'CERRADA' AND fecha_cierre IS NULL"),
    Regla("O02", "F1", "fecha_cierre", "Consistencia",
          "fecha_cierre ≥ fecha_apertura", ADVERTENCIA, "Pasa a Silver · no suma horas fuera de servicio",
          "Validez de rangos",
          "SELECT COUNT(*) FROM silver.ordenes_trabajo WHERE fecha_cierre < fecha_apertura"),
    Regla("O03", "F1", "costo", "Rango",
          "costo ≥ 0", ADVERTENCIA, "Pasa a Silver y se registra", "Validez de rangos",
          "SELECT COUNT(*) FROM silver.ordenes_trabajo WHERE costo < 0"),
    Regla("O04", "F1", "id_activo", "Integridad referencial",
          "Existe en silver.activos (catálogo F2)", ADVERTENCIA,
          "Pasa a Silver con tipo_activo nulo (LEFT JOIN en Gold) · aviso al productor", "Integridad referencial",
          "SELECT COUNT(*) FROM silver.ordenes_trabajo WHERE id_activo NOT IN (SELECT id_activo FROM silver.activos)"),
]

COLUMNAS_MATRIZ = ["id", "fuente", "campo", "tipo", "criterio", "severidad", "accion", "dimension"]


def matriz():
    """La matriz de reglas del cuaderno como DataFrame (sin conteos)."""
    return pd.DataFrame([{c: getattr(r, c) for c in COLUMNAS_MATRIZ} for r in REGLAS])


def regla(id_regla):
    return next(r for r in REGLAS if r.id == id_regla)


def medir_linea_base(run_id):
    """Cuenta, para cada regla, los registros que la incumplen en el lote de run_id
    (F3) o en la versión vigente de F1, F4 y F5. Solo lee: no valida ni escribe."""
    filas = []
    with engine.connect() as cx:
        for r in REGLAS:
            n = cx.execute(text(r.linea_base), {"run_id": run_id} if ":run_id" in r.linea_base else {}).scalar()
            filas.append({"id": r.id, "fuente": r.fuente, "campo": r.campo, "tipo": r.tipo,
                          "severidad": r.severidad, "fallas_linea_base": int(n)})
    return pd.DataFrame(filas)


# Registros de F3 que incumplen AL MENOS UNA regla crítica de registro (R01–R04, R06, R09, R10).
# R05 se trata aparte: la copia exacta no es un rechazo. Un registro con dos fallas cuenta una vez.
_CRITICAS_F3 = _LECTURAS + r"""
SELECT COUNT(*) AS registros_a_cuarentena,
       COUNT(*) FILTER (WHERE n_reglas > 1) AS con_mas_de_una_regla
FROM (
    SELECT _hash_registro,
           -- COALESCE: una comparación con NULL da NULL, y NULL + 1 anularía la suma
           COALESCE((lluvia < 0 OR lluvia > 200)::int, 0)
         + (lluvia IS NULL)::int
         + COALESCE((estacion_id !~ '^EST-\d{3}$')::int, 1)
         + COALESCE((estacion_id NOT IN (SELECT UPPER(TRIM(estacion_id)) FROM bronze.estaciones))::int, 0)
         + COALESCE((ts_t > now())::int, 0)
         + COALESCE((temp < 10 OR temp > 45)::int, 0)
         + COALESCE((nivel < 0 OR nivel > 10)::int, 0) AS n_reglas
    FROM (SELECT DISTINCT ON (_hash_registro) * FROM l) sin_copias
) x
WHERE n_reglas > 0
"""


def impacto_criticas(run_id):
    """Paso 2: cuántos registros distintos de F3 irían a cuarentena con las reglas críticas
    (sin contar dos veces un registro que incumple varias reglas ni las copias exactas)."""
    with engine.connect() as cx:
        r = cx.execute(text(_CRITICAS_F3), {"run_id": run_id}).mappings().one()
        total = cx.execute(text("SELECT COUNT(DISTINCT _hash_registro) FROM bronze.lecturas_api "
                                "WHERE _id_ejecucion = :r"), {"r": run_id}).scalar()
    return {"lecturas_distintas_en_lote": total, **dict(r),
            "porcentaje_validas": round(100 * (total - r["registros_a_cuarentena"]) / total, 2)}
