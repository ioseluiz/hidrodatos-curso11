"""
tareas · Laboratorio No. 3 · Paso 1: las funciones de los laboratorios 1 y 2 como tareas del DAG.

pipeline.ejecutar_pipeline() hacía todo en un solo proceso y pasaba los datos en memoria.
En Airflow cada tarea corre por separado y puede reintentarse sola, así que aquí cada
bloque de ese orquestador es una función independiente:

    task_id             Función (lab. 1 y 2) que reutiliza            Lee → escribe
    ─────────────────   ───────────────────────────────────────────   ─────────────────────────────
    extraer_ordenes     extraccion.extraer_ordenes + bronze           F1 → bronze.ordenes_trabajo
    extraer_activos     extraccion.extraer_activos + bronze           F2 → bronze.activos_catalogo
    extraer_lecturas    extraccion.extraer_lecturas + bronze          F3 → bronze.lecturas_api
    extraer_geo         extraer_estaciones/subcuencas + bronze        F4, F5 → bronze.estaciones/subcuencas
    validar_calidad     calidad.validar_lecturas + cuarentena         bronze.lecturas_api → cuarentena
    validar_geo         geo.validar_geo + geo.registrar               bronze geo → geometrias_observadas
    cargar_silver       silver.cargar_silver                          bronze + cuarentena → silver
    reporte_calidad     reporte.generar                               silver + cuarentena → reporte
    construir_gold      gold.construir_gold                           silver → gold
    actualizar_marcas   control.actualizar_watermark                  marcas propuestas → watermark
    monitorear          observabilidad.calcular                       auditoría → métricas y alertas

Lo que antes viajaba en memoria (la marca propuesta, qué fuentes llegaron) ahora viaja
por XCom: cada tarea devuelve un diccionario pequeño y el DAG se lo pasa a las siguientes.

Cada tarea registra su intento en etl_control.auditoria_ejecucion y, si termina bien, su
linaje en etl_control.linaje. Se ejecuta como programa desde el DAG:

    python -m hidrodatos.tareas <task_id> '<json con run_id, intento y demás argumentos>'

Códigos de salida: 0 = bien (la última línea trae «RESULTADO {json}») · 3 = ERROR DE DATOS
(Airflow falla la tarea SIN reintentar: repetirla daría el mismo resultado) · 1 = otro
error (red, base de datos, …: Airflow reintenta).

Simulación de fallas (Paso 6): el argumento «simular» provoca una falla sin tocar los datos
del curso. Lo envía el DAG cuando la ejecución se lanza con --conf '{"simular": "..."}':
    api_caida            F3 apunta a un puerto donde no hay API (falla 1)
    esquema_csv          F2 lee activos_catalogo_v2_esquema_cambiado.csv (falla 2)
    lecturas_negativas   F3 apunta a la API del curso en modo «negativos», puerto 8001 (falla 3)
"""
import json
import sys
import traceback
from datetime import datetime

from . import bronze, calidad, config, control, cuarentena, extraccion, geo, gold, observabilidad, reporte, silver


class ErrorDeDatos(Exception):
    """Falla que no se arregla reintentando: el DAG la convierte en AirflowFailException."""


API_SIMULADAS = {"api_caida": "http://localhost:8999", "lecturas_negativas": "http://localhost:8001"}
COLUMNAS_F2 = {"id_activo", "nombre", "tipo", "ubicacion_id", "fecha_instalacion", "criticidad"}   # contrato de F2


def _linaje(run_id, task_id, pares):
    """pares: [(entrada, salida, filas)]"""
    from sqlalchemy import text
    from .db import engine
    with engine.begin() as cx:
        cx.execute(text("DELETE FROM etl_control.linaje WHERE run_id = :r AND task_id = :t"), {"r": run_id, "t": task_id})
        cx.execute(text("INSERT INTO etl_control.linaje (run_id, task_id, entrada, salida, filas) "
                        "VALUES (:r, :t, :e, :s, :f)"),
                   [{"r": run_id, "t": task_id, "e": e, "s": s, "f": None if f is None else int(f)} for e, s, f in pares])


def _ts(v):
    return None if v is None else str(v)


# ── Extracciones ────────────────────────────────────────────────────────────────────────
def extraer_ordenes(run_id, **_):
    df, usada, propuesta = extraccion.extraer_ordenes()
    n = bronze.cargar_bronze(df, "F1", run_id)
    _linaje(run_id, "extraer_ordenes", [("F1 · mant.ordenes_trabajo (PostgreSQL)", "bronze.ordenes_trabajo", n)])
    return {"leidas": len(df), "escritas": n, "marca_usada": _ts(usada), "marca_propuesta": _ts(propuesta)}


def extraer_activos(run_id, simular=None, **_):
    archivo = config.DATOS_DIR / "F2_activos" / ("activos_catalogo_v2_esquema_cambiado.csv" if simular == "esquema_csv"
                                                 else "activos_catalogo.csv")
    df = extraccion.extraer_activos(archivo)
    faltan = COLUMNAS_F2 - set(df.columns)
    if faltan:   # se detiene ANTES de Bronze: si no, Silver fallaría completo con la tabla cambiada
        raise ErrorDeDatos(f"Cambio de esquema en F2 ({archivo.name}): faltan las columnas {sorted(faltan)}; "
                           f"llegaron {list(df.columns)}. Bronze conserva el catálogo anterior.")
    n = bronze.cargar_bronze(df, "F2", run_id)
    _linaje(run_id, "extraer_activos", [(f"F2 · {archivo.name} (CSV)", "bronze.activos_catalogo", n)])
    return {"leidas": len(df), "escritas": n}


def extraer_lecturas(run_id, simular=None, **_):
    api = API_SIMULADAS.get(simular, config.API_URL)
    df, usada, propuesta, paginas = extraccion.extraer_lecturas(api_url=api)
    n = bronze.cargar_bronze(df, "F3", run_id)
    _linaje(run_id, "extraer_lecturas", [(f"F3 · API {api}/lecturas ({paginas} páginas)", "bronze.lecturas_api", n)])
    return {"leidas": len(df), "escritas": n, "marca_usada": _ts(usada), "marca_propuesta": _ts(propuesta),
            "api": api}


def extraer_geo(run_id, **_):
    est, sub = extraccion.extraer_estaciones(), extraccion.extraer_subcuencas()
    ne, ns = bronze.cargar_bronze(est, "F4", run_id), bronze.cargar_bronze(sub, "F5", run_id)
    _linaje(run_id, "extraer_geo", [("F4 · estaciones.gpkg (GeoPackage · EPSG:32617)", "bronze.estaciones", ne),
                                    ("F5 · subcuencas.shp (shapefile · EPSG:4326)", "bronze.subcuencas", ns)])
    return {"leidas": len(est) + len(sub), "escritas": ne + ns}


# ── Validaciones ────────────────────────────────────────────────────────────────────────
def validar_calidad(run_id, **_):
    try:
        val = calidad.validar_lecturas(run_id)
    except ValueError as e:
        if "no cumple el esquema" in str(e):
            raise ErrorDeDatos(f"Lote de F3 retenido: {e}") from e
        raise
    q = cuarentena.enviar_a_cuarentena(val, run_id)
    _linaje(run_id, "validar_calidad", [("bronze.lecturas_api", "quarantine.lecturas_rechazadas", q["nuevos_en_cuarentena"]),
                                        ("bronze.lecturas_api", "etl_control.advertencias_calidad", q["advertencias"])])
    leidas = len(val.validos) + len(val.rechazados) + len(val.descartados)
    return {"leidas": leidas, "escritas": len(val.validos), "rechazadas": len(val.rechazados),
            "nuevos_en_cuarentena": q["nuevos_en_cuarentena"], "ya_pendientes": q["ya_pendientes"]}


def validar_geo(run_id, **_):
    h, lotes, retenidas, _, _ = geo.validar_geo()
    geo.registrar(h, lotes)
    corregidos = int(h.corregida.sum())
    criticos = h[h.severidad == "Crítica"]
    _linaje(run_id, "validar_geo", [("bronze.estaciones, bronze.subcuencas", "quarantine.geometrias_observadas", len(h))])
    resultado = {"hallazgos": len(h), "corregidos": corregidos,
                 "rechazadas": len(criticos) - int(criticos.corregida.sum()), "retenidas": sorted(retenidas)}
    if retenidas:
        raise ErrorDeDatos("Capa retenida por CRS: " + "; ".join(f"{c}: {m}" for c, m in retenidas.items())
                           + ". Su tabla Silver conserva la última versión buena.")
    return resultado


# ── Silver, reporte, Gold y marcas ──────────────────────────────────────────────────────
def cargar_silver(run_id, omitir=(), **_):
    r = silver.cargar_silver(run_id, omitir=set(omitir))
    _linaje(run_id, "cargar_silver", [(f.origen, f.tabla, int(f.insertadas + f.actualizadas)) for f in r.itertuples()
                                      if not str(f.estrategia).startswith("omitida")])
    return {"leidas": int(r.filas_bronze_leidas.sum()), "escritas": int((r.insertadas + r.actualizadas).sum()),
            "rechazadas": int(r.descartadas.sum()), "omitidas": sorted(omitir)}


def reporte_calidad(run_id, **_):
    ind, decision, justificacion = reporte.generar(run_id)
    _linaje(run_id, "reporte_calidad", [("silver.*, quarantine.*", "etl_control.reporte_calidad", len(ind)),
                                        ("etl_control.reporte_calidad", "etl_control.decision_lote", 1)])
    if decision == reporte.RETENER:
        raise ErrorDeDatos(f"{decision}: {justificacion}")
    return {"decision": decision, "justificacion": justificacion}


def construir_gold(run_id, **_):
    r = gold.construir_gold(run_id)
    entradas = {"gold.disponibilidad_activos_diaria": "silver.ordenes_trabajo, silver.activos, silver.estaciones, silver.subcuencas",
                "gold.lluvia_subcuenca_diaria": "silver.lecturas, silver.estaciones, silver.subcuencas"}
    _linaje(run_id, "construir_gold", [(entradas[f.producto], f.producto, f.filas_insertadas) for f in r.itertuples()])
    return {"escritas": int(r.filas_insertadas.sum()), "fechas": int(r.fechas_recalculadas.sum())}


def actualizar_marcas(run_id, propuestas=None, **_):
    """propuestas = {"ordenes_trabajo": "...", "lecturas_api": "..."}: solo las fuentes cuya extracción
    (y validación, en F3) terminó bien. Esta tarea corre solo si Silver y Gold terminaron bien."""
    movidas = {}
    for fuente, valor in (propuestas or {}).items():
        if valor:
            control.actualizar_watermark(fuente, valor)
            movidas[fuente] = valor
    _linaje(run_id, "actualizar_marcas", [(f"marca propuesta de {f}", "etl_control.watermark", None) for f in movidas])
    return {"marcas": movidas}


def monitorear(run_id, limite_sla, **_):
    m = observabilidad.calcular(run_id, datetime.fromisoformat(limite_sla))
    _linaje(run_id, "monitorear", [("etl_control.auditoria_ejecucion", "etl_control.metricas_ejecucion", len(m))])
    errores = m[m.metrica == "errores_tarea"].iloc[0]
    if errores.estado == "critica":
        # Airflow decide el estado de la ejecución por su última tarea: sin esto, una ejecución con una
        # fuente caída quedaría en «success» solo porque monitorear terminó bien.
        raise ErrorDeDatos(f"Métricas guardadas, pero la ejecución tuvo fallas definitivas ({errores.detalle})")
    return {"metricas": len(m), "alertas": int(m.estado.isin(["advertencia", "critica"]).sum()),
            "estados": m.groupby("estado").size().to_dict()}


TAREAS = {f.__name__: f for f in (extraer_ordenes, extraer_activos, extraer_lecturas, extraer_geo, validar_calidad,
                                  validar_geo, cargar_silver, reporte_calidad, construir_gold, actualizar_marcas,
                                  monitorear)}
SIN_AUDITORIA = {"monitorear"}       # mide la ejecución: no se cuenta a sí misma


def ejecutar(task_id, args):
    """Corre una tarea, registra su auditoría y devuelve (código de salida, resultado)."""
    run_id, intento = args["run_id"], args.get("intento")
    inicio = datetime.now()
    try:
        res = TAREAS[task_id](**args)
        if task_id not in SIN_AUDITORIA:
            control.registrar_auditoria(run_id, task_id, inicio, "success", leidas=res.get("leidas"),
                                        escritas=res.get("escritas"), rechazadas=res.get("rechazadas"), intento=intento)
        return 0, res
    except Exception as e:
        datos = isinstance(e, ErrorDeDatos)
        msg = f"{'ErrorDeDatos' if datos else type(e).__name__}: {str(getattr(e, 'orig', None) or e).strip()}"
        msg = msg.replace(str(config.RAIZ) + "/", "")
        if task_id not in SIN_AUDITORIA:
            control.registrar_auditoria(run_id, task_id, inicio, "failed", error=msg, intento=intento)
        traceback.print_exc()
        return (3 if datos else 1), {"error": msg}


if __name__ == "__main__":
    codigo, resultado = ejecutar(sys.argv[1], json.loads(sys.argv[2]))
    print("RESULTADO " + json.dumps(resultado, ensure_ascii=False, default=str))
    sys.exit(codigo)
