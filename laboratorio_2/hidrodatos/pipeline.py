"""
pipeline · Paso 7: orquestación con manejo de errores.

    1. Extraer y cargar en Bronze cada fuente, cada una en su propio try/except.
       Si una falla, se registra el error y se continúa con las demás.
    1b. (Lab. 2) Validar la calidad del lote de F3 con Pandera: los rechazados van a
       cuarentena y Silver los excluye. Si el lote no cumple la ESTRUCTURA del contrato,
       se retiene completo: silver.lecturas no se carga y la marca de F3 no se mueve.
    1c. (Lab. 2) Validar F4 y F5 con GeoPandas (reglas G01–G05). Los hallazgos se registran
       y Silver aplica sus correcciones. Si una capa incumple el CRS, se retiene: su tabla
       Silver conserva la última versión buena.
    2. Silver, solo si al menos una fuente llegó a Bronze. Si falla, toda su
       transacción se revierte y Gold no se ejecuta.
    2b. (Lab. 2) Reporte de calidad: un indicador por dimensión con su semáforo y la
       decisión sobre el lote. Si es "Retener el lote", Gold no se construye y conserva
       su última versión; con "Publicar con advertencia", Gold se construye y la
       advertencia queda en etl_control.decision_lote.
    3. Gold, solo si Silver terminó bien y el reporte no retuvo el lote.
    4. Marca de agua de F1 y F3: se mueve SOLO si su extracción, Silver y Gold
       terminaron bien (Paso 8). En cualquier otro caso queda donde estaba y la
       próxima ejecución vuelve a leer el mismo rango sin perder nada.

Cada tarea deja una fila en etl_control.auditoria_ejecucion (success, failed o
skipped). En el Laboratorio 3, cada tarea será una tarea del DAG de Airflow.

'extractores' permite reemplazar la extracción de una fuente (por ejemplo, para
provocar una falla en las pruebas) sin modificar el código del pipeline.
"""
from datetime import datetime

from . import reporte
from . import bronze
from . import config
from . import control
from . import extraccion
from . import gold
from . import silver
from . import calidad
from . import cuarentena
from . import geo

# fuente: (tarea de auditoría, extractor por defecto, fuente de marca de agua o None)
FUENTES = {
    "F1": ("extraer_F1_ordenes",    lambda: extraccion.extraer_ordenes(),   "ordenes_trabajo"),
    "F2": ("extraer_F2_activos",    lambda: extraccion.extraer_activos(),   None),
    "F3": ("extraer_F3_lecturas",   lambda: extraccion.extraer_lecturas(),  "lecturas_api"),
    "F4": ("extraer_F4_estaciones", lambda: extraccion.extraer_estaciones(), None),
    "F5": ("extraer_F5_subcuencas", lambda: extraccion.extraer_subcuencas(), None),
}


def _error(e):
    """Mensaje legible: tipo de excepción + primera línea del detalle. Las rutas se dejan
    relativas al repositorio para no exponer la carpeta personal en la auditoría."""
    detalle = str(getattr(e, "orig", None) or e).strip().splitlines()
    texto = f"{type(e).__name__}: {detalle[0] if detalle else ''}"
    return texto.replace(str(config.RAIZ) + "/", "")


def ejecutar_pipeline(run_id=None, extractores=None, verbose=True, validar=True, fuentes=None):
    """Ejecuta el pipeline completo y devuelve (run_id, auditoría de la ejecución).
    La auditoría trae en .attrs["silver"], .attrs["gold"], .attrs["calidad"] (ResultadoValidacion)
    y .attrs["cuarentena"] el detalle de cada etapa.
    · validar=False reproduce el pipeline del Laboratorio 1 (sin calidad): es el "antes".
    · fuentes limita la extracción a un subconjunto (p. ej. ["F3"] en un reproceso)."""
    run_id = run_id or control.nuevo_run_id()
    extractores = extractores or {}
    log = print if verbose else (lambda *a, **k: None)
    log(f"Ejecución {run_id}" + ("" if validar else " · SIN validación de calidad"))
    propuestas, fuentes_ok = {}, []
    detalle = {"silver": None, "gold": None, "calidad": None, "cuarentena": None, "geo": None, "reporte": None}
    seleccion = {f: v for f, v in FUENTES.items() if fuentes is None or f in fuentes}

    # 1 · Extraer + Bronze, una fuente a la vez -------------------------------------------
    for fuente, (tarea, por_defecto, fuente_marca) in seleccion.items():
        inicio = datetime.now()
        try:
            resultado = extractores.get(fuente, por_defecto)()
            df = resultado[0] if isinstance(resultado, tuple) else resultado
            if fuente_marca:
                propuestas[fuente_marca] = resultado[2]          # (df, marca_usada, propuesta, ...)
            escritas = bronze.cargar_bronze(df, fuente, run_id)
            control.registrar_auditoria(run_id, tarea, inicio, "success", leidas=len(df), escritas=escritas)
            fuentes_ok.append(fuente)
            log(f"  ✔ {fuente}: {escritas} filas en Bronze")
        except Exception as e:                                    # continuación controlada
            control.registrar_auditoria(run_id, tarea, inicio, "failed", error=_error(e))
            log(f"  ✘ {fuente}: {_error(e)} · se continúa con las demás fuentes")

    # 1b · Validar la calidad de F3 (Laboratorio 2) ----------------------------------------
    inicio, omitir = datetime.now(), set()
    if "F3" not in fuentes_ok:
        control.registrar_auditoria(run_id, "validar_calidad", inicio, "skipped", error="F3 no llegó a Bronze")
    elif not validar:
        control.registrar_auditoria(run_id, "validar_calidad", inicio, "skipped", error="Validación desactivada")
    else:
        try:
            val = detalle["calidad"] = calidad.validar_lecturas(run_id)
            q = detalle["cuarentena"] = cuarentena.enviar_a_cuarentena(val, run_id)
            control.registrar_auditoria(run_id, "validar_calidad", inicio, "success",
                                        leidas=len(val.validos) + len(val.rechazados) + len(val.descartados),
                                        escritas=len(val.validos), rechazadas=len(val.rechazados))
            log(f"  ✔ Calidad F3: {len(val.validos)} válidas, {len(val.rechazados)} a cuarentena "
                f"({q['nuevos_en_cuarentena']} nuevas, {q['ya_pendientes']} ya pendientes), "
                f"{len(val.descartados)} copias descartadas, {q['advertencias']} advertencias")
        except Exception as e:                                    # lote retenido: no pasa a Silver
            control.registrar_auditoria(run_id, "validar_calidad", inicio, "failed", error=_error(e))
            fuentes_ok.remove("F3")
            omitir.add("silver.lecturas")
            log(f"  ✘ Calidad F3: {_error(e)} · lote retenido, no pasa a Silver")

    # 1c · Validar las geometrías de F4 y F5 (Laboratorio 2) ------------------------------
    inicio = datetime.now()
    if not ({"F4", "F5"} & set(fuentes_ok)):
        control.registrar_auditoria(run_id, "validar_geo", inicio, "skipped", error="Ni F4 ni F5 llegaron a Bronze")
    elif not validar:
        control.registrar_auditoria(run_id, "validar_geo", inicio, "skipped", error="Validación desactivada")
    else:
        try:
            h, lotes, retenidas, _, _ = geo.validar_geo()
            geo.registrar(h, lotes)
            detalle["geo"] = h
            for capa in retenidas:
                omitir.add("silver.estaciones" if capa == "F4" else "silver.subcuencas")
            criticos = h[h.severidad == "Crítica"]
            control.registrar_auditoria(run_id, "validar_geo", inicio, "failed" if retenidas else "success",
                                        escritas=int(h.corregida.sum()),
                                        rechazadas=len(criticos) - int(criticos.corregida.sum()),
                                        error="; ".join(f"{c} retenida: {m}" for c, m in retenidas.items()) or None)
            log(f"  {'✘' if retenidas else '✔'} Calidad geo: {len(h)} hallazgos ({int(h.corregida.sum())} corregidos "
                f"en Silver, {len(h) - int(h.corregida.sum())} registrados para el productor)"
                + "".join(f" · {c} retenida ({m}), conserva su última versión en Silver" for c, m in retenidas.items()))
        except Exception as e:                                    # falla inesperada: no se tocan F4 ni F5
            omitir.update({"silver.estaciones", "silver.subcuencas"})
            control.registrar_auditoria(run_id, "validar_geo", inicio, "failed", error=_error(e))
            log(f"  ✘ Calidad geo: {_error(e)} · F4 y F5 conservan su última versión en Silver")

    # 2 · Silver ------------------------------------------------------------------------
    inicio = datetime.now()
    silver_ok = False
    if not fuentes_ok:
        control.registrar_auditoria(run_id, "cargar_silver", inicio, "skipped", error="Ninguna fuente llegó a Bronze")
        log("  – Silver omitido: ninguna fuente llegó a Bronze")
    else:
        try:
            r = detalle["silver"] = silver.cargar_silver(run_id, omitir=omitir)
            control.registrar_auditoria(run_id, "cargar_silver", inicio, "success",
                                        leidas=int(r.filas_bronze_leidas.sum()),
                                        escritas=int((r.insertadas + r.actualizadas).sum()),
                                        rechazadas=int(r.descartadas.sum()))
            silver_ok = True
            log(f"  ✔ Silver: {int(r.insertadas.sum())} insertadas, {int(r.actualizadas.sum())} actualizadas, "
                f"{int(r.descartadas.sum())} descartadas")
        except Exception as e:
            control.registrar_auditoria(run_id, "cargar_silver", inicio, "failed", error=_error(e))
            log(f"  ✘ Silver: {_error(e)} · transacción revertida")

    # 2b · Reporte de calidad y decisión sobre el lote (Laboratorio 2) ---------------------
    inicio, retenido = datetime.now(), None
    if not validar:
        control.registrar_auditoria(run_id, "reporte_calidad", inicio, "skipped", error="Validación desactivada")
    elif not silver_ok:
        control.registrar_auditoria(run_id, "reporte_calidad", inicio, "skipped", error="Silver no terminó con éxito")
    else:
        try:
            ind, decision, justificacion = reporte.generar(run_id)
            detalle["reporte"] = ind
            retenido = justificacion if decision == reporte.RETENER else None
            control.registrar_auditoria(run_id, "reporte_calidad", inicio, "failed" if retenido else "success",
                                        error=f"{decision}: {justificacion}" if decision != reporte.PUBLICAR else None)
            semaforo = " · ".join(f"{e} {n}" for e, n in ind.estado.value_counts().items())
            log(f"  {'✘' if retenido else '✔'} Reporte de calidad: {semaforo} → {decision}")
        except Exception as e:                    # sin reporte no se puede certificar el lote
            retenido = f"El reporte de calidad falló: {_error(e)}"
            control.registrar_auditoria(run_id, "reporte_calidad", inicio, "failed", error=_error(e))
            log(f"  ✘ Reporte de calidad: {_error(e)} · el lote no se publica")

    # 3 · Gold --------------------------------------------------------------------------
    inicio = datetime.now()
    gold_ok = False
    if retenido:
        control.registrar_auditoria(run_id, "construir_gold", inicio, "skipped", error="Lote retenido por calidad")
        log("  – Gold omitido: lote retenido por calidad, conserva su última versión")
    elif not silver_ok:
        control.registrar_auditoria(run_id, "construir_gold", inicio, "skipped", error="Silver no terminó con éxito")
        log("  – Gold omitido: Silver no terminó con éxito")
    else:
        try:
            r = detalle["gold"] = gold.construir_gold(run_id)
            control.registrar_auditoria(run_id, "construir_gold", inicio, "success",
                                        escritas=int(r.filas_insertadas.sum()))
            gold_ok = True
            log(f"  ✔ Gold: {int(r.fechas_recalculadas.sum())} días recalculados")
        except Exception as e:
            control.registrar_auditoria(run_id, "construir_gold", inicio, "failed", error=_error(e))
            log(f"  ✘ Gold: {_error(e)}")

    # 4 · Marca de agua (solo con éxito de punta a punta) ----------------------------------
    for fuente, (_, _, fuente_marca) in seleccion.items():
        if not fuente_marca:
            continue
        inicio, tarea = datetime.now(), f"actualizar_marca_{fuente}"
        if fuente in fuentes_ok and silver_ok and gold_ok:
            control.actualizar_watermark(fuente_marca, propuestas[fuente_marca])
            control.registrar_auditoria(run_id, tarea, inicio, "success", error=None)
            log(f"  ✔ Marca de {fuente_marca} → {propuestas[fuente_marca]}")
        else:
            motivo = ("la extracción o la validación falló" if fuente not in fuentes_ok
                      else "lote retenido por calidad" if retenido
                      else "Silver o Gold no terminaron con éxito")
            control.registrar_auditoria(run_id, tarea, inicio, "skipped", error=f"Marca sin cambios: {motivo}")
            log(f"  – Marca de {fuente_marca} sin cambios ({motivo})")

    resultado = control.auditoria(run_id)
    resultado.attrs.update(detalle)          # detalle por tabla de Silver y Gold (Paso 8)
    return run_id, resultado


def reprocesar_cuarentena(ids, corregir, motivo_correccion, verbose=True):
    """Laboratorio 2 · Paso 4: reprocesa registros corregidos que estaban en cuarentena.
    Los registros corregidos entran como un lote NUEVO de F3 y recorren el pipeline completo
    (Bronze → validación → Silver → Gold), sin tocar la marca de agua. Los originales se marcan
    como reprocesados solo si esa ejecución terminó con éxito.
    Devuelve (run_id, auditoría, registros marcados como reprocesados)."""
    lote, ids_leidos = cuarentena.preparar_reproceso(ids, corregir)
    marca = control.leer_watermark("lecturas_api")
    run_id, aud = ejecutar_pipeline(fuentes=["F3"], extractores={"F3": lambda: (lote, marca, marca)},
                                    verbose=verbose)
    estados = dict(zip(aud.tarea, aud.estado))
    exito = all(estados.get(t) == "success" for t in ("validar_calidad", "cargar_silver", "construir_gold"))
    marcados = cuarentena.marcar_reprocesados(ids_leidos, run_id, motivo_correccion) if exito else 0
    if verbose:
        val = aud.attrs["calidad"]
        print(f"  {'✔' if exito else '✘'} Reproceso: {len(ids_leidos)} registros · "
              f"{len(val.validos) if val is not None else 0} pasan a Silver · "
              f"{len(val.rechazados) if val is not None else 0} vuelven a cuarentena · "
              f"{marcados} originales marcados como reprocesados")
    return run_id, aud, marcados

