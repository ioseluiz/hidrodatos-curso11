"""
reporte · Paso 6 del Laboratorio 2: reporte de calidad del lote y decisión sobre Gold.

Calcula un indicador por dimensión, lo compara con su umbral, asigna el semáforo y decide
si el lote se publica en Gold. Corre como la tarea reporte_calidad del pipeline, entre Silver
y Gold: si la decisión es retener, Gold no se construye y la marca de agua no avanza.
Se guarda en etl_control.reporte_calidad y etl_control.decision_lote.

Definiciones (el cuaderno: % calidad = registros válidos ÷ total × 100):
  · VÁLIDO = cumple todas las reglas CRÍTICAS de la dimensión. Las advertencias se
    informan en su columna y no restan: es la severidad del Paso 2 y el criterio del
    contrato de la Actividad 2.2 (≥ 98 % sin reglas críticas incumplidas).
  · Base de las dimensiones de registro = lecturas DISTINTAS del lote de F3 (las copias
    exactas no son registros nuevos) menos las RE-RECIBIDAS: registros que ya estaban
    pendientes en cuarentena por un lote anterior (las 12 lecturas de 2027 llegan en cada
    ejecución). Ya se evaluaron y contarlos de nuevo dejaría toda ejecución en rojo.
  · Unicidad: el contrato la mide tras descartar copias exactas; falla un conflicto
    (misma clave, distinto contenido). Las copias se informan en el detalle.
  · Validez geoespacial: objetos de F4 y F5 sin una falla crítica SIN corregir. Si una capa se
    retiene (CRS de F4, F5 sin CRS), todos sus objetos cuentan como inválidos.
  · Oportunidad: latencia del pipeline (inicio de la ejecución → lote listo para Gold).
    El dataset es un histórico simulado de octubre de 2026: la antigüedad del dato daría
    semanas y retendría todo lote por diseño del dataset, no por su calidad. En producción
    se mediría la antigüedad de la última lectura válida contra el SLA (< 2 h).

Semáforo (cuaderno): verde si cumple el umbral · amarillo si queda hasta 2 puntos por
debajo · rojo en otro caso.
Decisión: algún rojo → Retener el lote · algún amarillo → Publicar con advertencia ·
todo verde → Publicar en Gold.
"""
from datetime import datetime

import pandas as pd
from sqlalchemy import text

from . import reglas
from .db import engine, ejecutar_sql

UMBRALES = {"Completitud": 98.0, "Unicidad": 100.0, "Validez de rangos": 99.0, "Validez de formato": 99.0,
            "Integridad referencial": 100.0, "Oportunidad (frescura)": 2.0, "Validez geoespacial": 100.0}
PUBLICAR, CON_ADVERTENCIA, RETENER = "Publicar en Gold", "Publicar con advertencia", "Retener el lote"


def preparar_reporte():
    ejecutar_sql("08_reporte_calidad.sql")


def estado(pct, umbral):
    if pct is None:
        return "sin datos"
    return "verde" if pct >= umbral else "amarillo" if pct >= umbral - 2 else "rojo"


def _reglas_de(dimension):
    crit = [r.id for r in reglas.REGLAS if r.dimension == dimension and r.severidad == reglas.CRITICA]
    adv = [r.id for r in reglas.REGLAS if r.dimension == dimension and r.severidad == reglas.ADVERTENCIA]
    return " · ".join(crit) + (f" ({' · '.join(adv)})" if adv else "")


def calcular_indicadores(run_id):
    """Indicadores por dimensión de la ejecución run_id (lee Bronze, cuarentena, advertencias,
    hallazgos geoespaciales y auditoría). Devuelve un DataFrame con la tabla del cuaderno."""
    with engine.connect() as cx:
        q = lambda sql, **p: cx.execute(text(sql), {"r": run_id, **p})
        recibidos, distintos = q("SELECT COUNT(*), COUNT(DISTINCT _hash_registro) FROM bronze.lecturas_api "
                                 "WHERE _id_ejecucion = :r").one()
        re_recibidos = q("SELECT COUNT(*) FROM quarantine.lecturas_rechazadas WHERE ultima_ejecucion = :r "
                         "AND _id_ejecucion <> :r AND NOT reprocesado").scalar()
        # rechazos NUEVOS de esta ejecución, una fila por (registro, regla)
        rech = pd.DataFrame(q("SELECT id, unnest(string_to_array(regla, ', ')) AS regla "
                              "FROM quarantine.lecturas_rechazadas WHERE _id_ejecucion = :r").all(),
                            columns=["id", "regla"])
        adv = pd.DataFrame(q("SELECT regla, COUNT(*) FROM etl_control.advertencias_calidad "
                             "WHERE _id_ejecucion = :r GROUP BY regla").all(), columns=["regla", "n"])
        geo = pd.DataFrame(q("""SELECT capa, id_objeto, regla, severidad, corregida FROM quarantine.geometrias_observadas
                                WHERE _id_ejecucion IN (SELECT _id_ejecucion FROM bronze.estaciones
                                                        UNION SELECT _id_ejecucion FROM bronze.subcuencas)""").all(),
                           columns=["capa", "id_objeto", "regla", "severidad", "corregida"])
        por_capa = dict(zip(["F4", "F5"], q("SELECT (SELECT COUNT(*) FROM bronze.estaciones), "
                                               "(SELECT COUNT(*) FROM bronze.subcuencas)").one()))
        objetos = sum(por_capa.values())
        inicio = q("SELECT MIN(inicio) FROM etl_control.auditoria_ejecucion WHERE run_id = :r").scalar()
        f1 = {r.id: cx.execute(text(r.linea_base)).scalar() for r in reglas.REGLAS if r.fuente == "F1"}
        ultimo_dato = q("SELECT MAX(ts) FROM silver.lecturas").scalar()

    base = distintos - re_recibidos
    dim_de = {r.id: r.dimension for r in reglas.REGLAS}
    rech["dimension"] = rech.regla.map(dim_de)
    adv_por_dim = adv.assign(dimension=adv.regla.map(dim_de)).groupby("dimension").n.sum()
    f1_por_dim = pd.Series(f1).groupby(lambda i: dim_de[i]).sum()

    filas = []
    for orden, dim in enumerate(UMBRALES, start=1):
        umbral = UMBRALES[dim]
        n_adv = int(adv_por_dim.get(dim, 0)) + int(f1_por_dim.get(dim, 0))
        if dim == "Oportunidad (frescura)":
            horas = round((datetime.now() - inicio).total_seconds() / 3600, 4) if inicio else None
            filas.append({"orden": orden, "dimension": dim, "reglas": "SLA del contrato 2.2", "total": None,
                          "validos": None, "pct_calidad": horas, "umbral": f"< {umbral:g} h",
                          "estado": "verde" if horas is not None and horas < umbral else "rojo",
                          "advertencias": 0,
                          "detalle": f"Latencia del pipeline: {horas * 60:.1f} min (extracción → listo para Gold)"
                                     f" · última lectura en Silver: {ultimo_dato:%Y-%m-%d %H:%M} (histórico simulado)"
                                     if ultimo_dato else "Latencia del pipeline"})
            continue
        if dim == "Validez geoespacial":
            g = geo[(geo.severidad == reglas.CRITICA) & ~geo.corregida]
            completas = set(g.capa[g.id_objeto.str.endswith("capa completa")])   # capa retenida: todos sus objetos
            invalidos = sum(por_capa[c] for c in completas) + g[~g.capa.isin(completas)].id_objeto.nunique()
            total, validos = objetos, objetos - invalidos
            n_adv = int((geo.severidad == reglas.ADVERTENCIA).sum())
            detalle = (f"{len(geo)} hallazgos · {int(geo.corregida.sum())} corregidos en Silver · "
                       f"sin corregir: {', '.join(sorted(set(geo.loc[~geo.corregida, 'id_objeto']))) or 'ninguno'}")
        else:
            total = base
            validos = base - rech.loc[rech.dimension == dim, "id"].nunique()
            detalle = f"{recibidos} recibidas · {recibidos - distintos} copias exactas · {re_recibidos} re-recibidas"
            if dim == "Unicidad":
                detalle += " · falla solo un conflicto de contenido"
            if f1_por_dim.get(dim, 0):
                detalle += f" · F1 en Silver (advertencia): {int(f1_por_dim[dim])}"
        pct = round(100 * validos / total, 2) if total else None
        filas.append({"orden": orden, "dimension": dim, "reglas": _reglas_de(dim), "total": total,
                      "validos": validos, "pct_calidad": pct, "umbral": f"{'≥' if umbral < 100 else ''} {umbral:g} %".strip(),
                      "estado": estado(pct, umbral), "advertencias": n_adv, "detalle": detalle})
    return pd.DataFrame(filas)


def decidir(indicadores):
    """(decisión, justificación) a partir de los estados."""
    rojos = indicadores[indicadores.estado == "rojo"]
    amarillos = indicadores[indicadores.estado == "amarillo"]
    fmt = lambda df: "; ".join(f"{r.dimension} {r.pct_calidad:g}{' h' if r.total is None else ' %'} "
                               f"(umbral {r.umbral})" for r in df.itertuples())
    if len(rojos):
        return RETENER, (f"Rojo en {fmt(rojos)}. Gold conserva su última versión, la marca de agua no avanza "
                         f"y se alerta al productor. Los registros válidos quedan en Silver.")
    if len(amarillos):
        return CON_ADVERTENCIA, (f"Ninguna dimensión en rojo. Amarillo en {fmt(amarillos)}. Los registros que "
                                 f"incumplen reglas críticas ya están en cuarentena o fuera de Gold, así que los "
                                 f"indicadores publicados no los incluyen; se publica marcando la advertencia y se "
                                 f"avisa al productor.")
    return PUBLICAR, "Todas las dimensiones cumplen su umbral."


def generar(run_id):
    """Calcula, decide y registra. Devuelve (indicadores, decisión, justificación)."""
    ind = calcular_indicadores(run_id)
    decision, justificacion = decidir(ind)
    registrar(ind, decision, justificacion, run_id)
    return ind, decision, justificacion


def registrar(indicadores, decision, justificacion, run_id):
    """Guarda reporte y decisión (borra y reescribe: idempotente ante reintentos). La fecha se
    toma del reloj de Python, como en la auditoría: now() de la base está en UTC."""
    ahora = datetime.now()
    filas = [{**f, "run_id": run_id, "fecha": ahora}
             for f in indicadores.astype(object).where(indicadores.notna(), None).to_dict("records")]
    with engine.begin() as cx:
        cx.execute(text("DELETE FROM etl_control.reporte_calidad WHERE run_id = :r"), {"r": run_id})
        cx.execute(text("DELETE FROM etl_control.decision_lote WHERE run_id = :r"), {"r": run_id})
        cx.execute(text("""INSERT INTO etl_control.reporte_calidad (run_id, orden, dimension, reglas, total, validos,
                               pct_calidad, umbral, estado, advertencias, detalle, fecha)
                           VALUES (:run_id, :orden, :dimension, :reglas, :total, :validos, :pct_calidad, :umbral,
                                   :estado, :advertencias, :detalle, :fecha)"""), filas)
        cx.execute(text("INSERT INTO etl_control.decision_lote (run_id, decision, justificacion, fecha) "
                        "VALUES (:r, :d, :j, :f)"), {"r": run_id, "d": decision, "j": justificacion, "f": ahora})


def leer(run_id):
    """Reporte guardado de una ejecución, en el formato de la tabla del cuaderno."""
    with engine.connect() as cx:
        rep = pd.read_sql(text("""SELECT dimension, reglas, total, validos, pct_calidad, umbral, estado, advertencias, detalle
                                  FROM etl_control.reporte_calidad WHERE run_id = :r ORDER BY orden"""), cx,
                          params={"r": run_id}, dtype={"total": "Int64", "validos": "Int64"})
        dec = cx.execute(text("SELECT decision, justificacion FROM etl_control.decision_lote WHERE run_id = :r"),
                         {"r": run_id}).one_or_none()
    rep.attrs["decision"], rep.attrs["justificacion"] = (dec or (None, None))
    return rep


def historial():
    """Decisión de cada ejecución con su resumen de estados."""
    with engine.connect() as cx:
        return pd.read_sql(text("""
            SELECT d.run_id, d.fecha, d.decision,
                   string_agg(r.dimension || ': ' || r.estado, ' · ' ORDER BY r.orden)
                       FILTER (WHERE r.estado <> 'verde') AS dimensiones_no_verdes
            FROM etl_control.decision_lote d JOIN etl_control.reporte_calidad r USING (run_id)
            GROUP BY d.run_id, d.fecha, d.decision ORDER BY d.fecha"""), cx)
