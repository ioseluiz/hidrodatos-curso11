"""
pipeline · Paso 7: orquestación con manejo de errores.

    1. Extraer y cargar en Bronze cada fuente, cada una en su propio try/except.
       Si una falla, se registra el error y se continúa con las demás.
    2. Silver, solo si al menos una fuente llegó a Bronze. Si falla, toda su
       transacción se revierte y Gold no se ejecuta.
    3. Gold, solo si Silver terminó bien.
    4. Marca de agua de F1 y F3: se mueve SOLO si su extracción, Silver y Gold
       terminaron bien (Paso 8). En cualquier otro caso queda donde estaba y la
       próxima ejecución vuelve a leer el mismo rango sin perder nada.

Cada tarea deja una fila en etl_control.auditoria_ejecucion (success, failed o
skipped). En el Laboratorio 3, cada tarea será una tarea del DAG de Airflow.

'extractores' permite reemplazar la extracción de una fuente (por ejemplo, para
provocar una falla en las pruebas) sin modificar el código del pipeline.
"""
from datetime import datetime

from . import bronze, config, control, extraccion, gold, silver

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


def ejecutar_pipeline(run_id=None, extractores=None, verbose=True):
    """Ejecuta el pipeline completo y devuelve (run_id, auditoría de la ejecución).
    La auditoría trae en .attrs["silver"] y .attrs["gold"] el detalle por tabla."""
    run_id = run_id or control.nuevo_run_id()
    extractores = extractores or {}
    log = print if verbose else (lambda *a, **k: None)
    log(f"Ejecución {run_id}")
    propuestas, fuentes_ok = {}, []
    detalle = {"silver": None, "gold": None}

    # 1 · Extraer + Bronze, una fuente a la vez -------------------------------------------
    for fuente, (tarea, por_defecto, fuente_marca) in FUENTES.items():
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

    # 2 · Silver ------------------------------------------------------------------------
    inicio = datetime.now()
    silver_ok = False
    if not fuentes_ok:
        control.registrar_auditoria(run_id, "cargar_silver", inicio, "skipped", error="Ninguna fuente llegó a Bronze")
        log("  – Silver omitido: ninguna fuente llegó a Bronze")
    else:
        try:
            r = detalle["silver"] = silver.cargar_silver(run_id)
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

    # 3 · Gold --------------------------------------------------------------------------
    inicio = datetime.now()
    gold_ok = False
    if not silver_ok:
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
    for fuente, (_, _, fuente_marca) in FUENTES.items():
        if not fuente_marca:
            continue
        inicio, tarea = datetime.now(), f"actualizar_marca_{fuente}"
        if fuente in fuentes_ok and silver_ok and gold_ok:
            control.actualizar_watermark(fuente_marca, propuestas[fuente_marca])
            control.registrar_auditoria(run_id, tarea, inicio, "success", error=None)
            log(f"  ✔ Marca de {fuente_marca} → {propuestas[fuente_marca]}")
        else:
            motivo = "la extracción falló" if fuente not in fuentes_ok else "Silver o Gold no terminaron con éxito"
            control.registrar_auditoria(run_id, tarea, inicio, "skipped", error=f"Marca sin cambios: {motivo}")
            log(f"  – Marca de {fuente_marca} sin cambios ({motivo})")

    resultado = control.auditoria(run_id)
    resultado.attrs.update(detalle)          # detalle por tabla de Silver y Gold (Paso 8)
    return run_id, resultado
