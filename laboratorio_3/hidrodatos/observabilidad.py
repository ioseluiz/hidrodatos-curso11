"""
observabilidad · Laboratorio No. 3 · Paso 5: métricas de cada ejecución con umbral y alerta.

Las calcula la tarea monitorear, la última del DAG, que corre SIEMPRE (trigger_rule
all_done): una ejecución con fallas es justo la que más hay que medir. Lee la auditoría
de la ejecución y guarda una fila por métrica en etl_control.metricas_ejecucion. Cada
métrica en advertencia o crítica emite una alerta de tipo «umbral».

    Métrica         Cómo se mide                                       Umbral
    ─────────────   ────────────────────────────────────────────────   ───────────────────────────────
    volumen         filas leídas por cada extracción frente a la       completas (F2, F4+F5): 0 filas =
                    mediana de las 5 ejecuciones exitosas anteriores   crítica; ±20 % = advertencia ·
                                                                       incrementales (F1, F3): ±50 % y
                                                                       ≥ 100 filas de diferencia =
                                                                       advertencia (con ≥ 3 previas)
    frescura        hora en que Gold quedó actualizado frente al        después del límite = crítica;
                    límite del SLA (fecha lógica 05:00 + 1 h = 06:00)  Gold sin actualizar = crítica
    duracion        minutos desde la primera tarea hasta monitorear    > 30 min advertencia · > 60 crítica
    tasa_rechazo    rechazos NUEVOS de F3 ÷ (válidos + rechazos         > 2 % advertencia (contrato 98 %) ·
                    nuevos); los re-recibidos ya pendientes no cuentan > 5 % crítica
    errores_tarea   intentos fallidos y tareas que fallaron            reintentos = advertencia ·
                    definitivamente                                    alguna falla definitiva = crítica

Para no repetir la misma alerta: las fallas definitivas ya avisaron por su callback (errores_tarea
las cuenta pero solo alerta por los reintentos), y si el DeadlineAlert ya avisó del SLA, la
métrica de frescura queda en crítica pero no vuelve a alertar.
"""
from datetime import datetime

import pandas as pd
from sqlalchemy import text

from . import alertas
from .db import engine

EXTRACCIONES = {"extraer_ordenes": "incremental", "extraer_lecturas": "incremental",
                "extraer_activos": "completa", "extraer_geo": "completa"}
UMBRALES = {
    "volumen_completa": 20.0,          # % de variación frente a la mediana
    "volumen_incremental": 50.0,
    "volumen_incremental_min_filas": 100,  # piso: en lotes pequeños, ±50 % es ruido (0 frente a 35 órdenes)
    "duracion_advertencia": 30.0,      # minutos
    "duracion_critica": 60.0,
    "rechazo_advertencia": 2.0,        # %
    "rechazo_critica": 5.0,
}
PATRON_AIRFLOW = r"^[a-z_]+__\d{4}-\d{2}-\d{2}T"     # run_id de Airflow (no los de los labs 1 y 2)


def _auditoria(cx, run_id):
    return pd.read_sql(text("""SELECT task_id, estado, intento, inicio, fin, filas_leidas, filas_escritas,
                                      filas_rechazadas FROM etl_control.auditoria_ejecucion
                               WHERE run_id = :r ORDER BY id"""), cx, params={"r": run_id})


def _historial_volumen(cx, task_id, run_id, n=5):
    return pd.read_sql(text("""SELECT filas_leidas FROM etl_control.auditoria_ejecucion
                               WHERE task_id = :t AND estado = 'success' AND run_id <> :r AND run_id ~ :p
                               ORDER BY inicio DESC LIMIT :n"""), cx,
                       params={"t": task_id, "r": run_id, "p": PATRON_AIRFLOW, "n": n}).filas_leidas


def medir_volumen(cx, aud, run_id):
    filas = []
    for tarea, tipo in EXTRACCIONES.items():
        ok = aud[(aud.task_id == tarea) & (aud.estado == "success")]
        if ok.empty:
            filas.append(dict(metrica="volumen", detalle=tarea, valor=None, unidad="filas",
                              umbral="sin extracción exitosa", estado="sin_dato"))
            continue
        valor = int(ok.filas_leidas.iloc[-1] or 0)
        hist = _historial_volumen(cx, tarea, run_id)
        mediana = float(hist.median()) if len(hist) else None
        lim = UMBRALES[f"volumen_{tipo}"]
        estado, umbral = "ok", f"±{lim:g} % frente a la mediana"
        if tipo == "completa" and valor == 0:
            estado, umbral = "critica", "carga completa con 0 filas"
        elif mediana and (tipo == "completa" or len(hist) >= 3):
            variacion = abs(valor - mediana) / mediana * 100
            piso = UMBRALES["volumen_incremental_min_filas"] if tipo == "incremental" else 0
            if variacion > lim and abs(valor - mediana) >= piso:
                estado = "advertencia"
            if piso:
                umbral += f" y ≥ {piso} filas de diferencia"
            umbral += f" ({mediana:g}; variación {variacion:.0f} %)"
        else:
            umbral += " (sin historial suficiente)"
        filas.append(dict(metrica="volumen", detalle=tarea, valor=valor, unidad="filas", umbral=umbral, estado=estado))
    return filas


def medir_frescura(aud, limite):
    gold = aud[(aud.task_id == "construir_gold") & (aud.estado == "success")]
    if gold.empty:
        return dict(metrica="frescura", detalle="Gold sin actualizar en esta ejecución", valor=None, unidad="min",
                    umbral=f"Gold listo antes de las {limite:%H:%M}", estado="critica")
    listo = pd.Timestamp(gold.fin.iloc[-1]).to_pydatetime()
    margen = (limite - listo).total_seconds() / 60          # minutos que sobraron (negativo = tarde)
    return dict(metrica="frescura", detalle=f"Gold listo a las {listo:%Y-%m-%d %H:%M}",
                valor=round(margen, 1), unidad="min de margen", umbral=f"Gold listo antes de {limite:%Y-%m-%d %H:%M}",
                estado="ok" if margen >= 0 else "critica")


def medir_duracion(aud):
    minutos = (datetime.now() - pd.Timestamp(aud.inicio.min()).to_pydatetime()).total_seconds() / 60
    estado = ("critica" if minutos > UMBRALES["duracion_critica"] else
              "advertencia" if minutos > UMBRALES["duracion_advertencia"] else "ok")
    return dict(metrica="duracion", detalle="primera tarea → monitorear", valor=round(minutos, 1), unidad="min",
                umbral=f"> {UMBRALES['duracion_advertencia']:g} min advertencia · > {UMBRALES['duracion_critica']:g} crítica",
                estado=estado)


def medir_rechazo(cx, aud, run_id):
    val = aud[(aud.task_id == "validar_calidad") & (aud.estado == "success")]
    umbral = f"> {UMBRALES['rechazo_advertencia']:g} % advertencia · > {UMBRALES['rechazo_critica']:g} % crítica"
    if val.empty:
        # Un lote retenido por estructura (validar_calidad falló) también es un rechazo: lo mide errores_tarea
        return dict(metrica="tasa_rechazo", detalle="validar_calidad sin éxito", valor=None, unidad="%",
                    umbral=umbral, estado="sin_dato")
    nuevos = cx.execute(text("SELECT COUNT(*) FROM quarantine.lecturas_rechazadas WHERE _id_ejecucion = :r"),
                        {"r": run_id}).scalar()
    validos = int(val.filas_escritas.iloc[-1] or 0)
    base = validos + nuevos
    if base == 0:
        return dict(metrica="tasa_rechazo", detalle="sin lecturas nuevas en el lote", valor=0, unidad="%",
                    umbral=umbral, estado="ok")
    pct = nuevos / base * 100
    estado = ("critica" if pct > UMBRALES["rechazo_critica"] else
              "advertencia" if pct > UMBRALES["rechazo_advertencia"] else "ok")
    return dict(metrica="tasa_rechazo", detalle=f"{nuevos} rechazos nuevos de {base} lecturas",
                valor=round(pct, 2), unidad="%", umbral=umbral, estado=estado)


def medir_errores(aud):
    fallidos = aud[aud.estado == "failed"]
    ultimo = aud.sort_values("inicio").groupby("task_id").tail(1)
    definitivas = sorted(ultimo[ultimo.estado == "failed"].task_id)
    reintentadas = sorted(set(fallidos.task_id) - set(definitivas))
    estado = "critica" if definitivas else "advertencia" if reintentadas else "ok"
    detalle = (f"fallaron: {', '.join(definitivas) or '—'} · se recuperaron con reintento: "
               f"{', '.join(reintentadas) or '—'}")
    return dict(metrica="errores_tarea", detalle=detalle, valor=len(fallidos), unidad="intentos fallidos",
                umbral="reintento = advertencia · falla definitiva = crítica", estado=estado)


def calcular(run_id, limite_sla):
    """Calcula y guarda las métricas de la ejecución; emite las alertas por umbral.
    limite_sla: datetime local del límite (fecha lógica 05:00 + 1 h). Devuelve un DataFrame."""
    with engine.begin() as cx:
        aud = _auditoria(cx, run_id)
        filas = medir_volumen(cx, aud, run_id)
        filas += [medir_frescura(aud, limite_sla), medir_duracion(aud), medir_rechazo(cx, aud, run_id),
                  medir_errores(aud)]
        df = pd.DataFrame(filas)
        cx.execute(text("DELETE FROM etl_control.metricas_ejecucion WHERE run_id = :r"), {"r": run_id})
        cx.execute(text("""INSERT INTO etl_control.metricas_ejecucion (run_id, metrica, detalle, valor, unidad, umbral, estado)
                           VALUES (:run_id, :metrica, :detalle, :valor, :unidad, :umbral, :estado)"""),
                   [{**f, "run_id": run_id} for f in filas])
    with engine.connect() as cx:             # ¿el DeadlineAlert ya avisó del SLA en esta ejecución?
        sla_avisado = cx.execute(text("SELECT EXISTS (SELECT 1 FROM etl_control.alertas WHERE run_id = :r "
                                      "AND tipo = 'sla_frescura')"), {"r": run_id}).scalar()
    for f in filas:
        alertar = f["estado"] in ("advertencia", "critica")
        if f["metrica"] == "errores_tarea" and f["estado"] == "critica":
            alertar = False                  # la falla definitiva ya avisó con su callback
        if f["metrica"] == "frescura" and sla_avisado:
            alertar = False                  # el DeadlineAlert ya avisó al vencer el plazo
        if alertar:
            tipo = "sla_frescura" if f["metrica"] == "frescura" else "umbral"
            valor = "" if f["valor"] is None else f": {f['valor']:g} {f['unidad']}"
            alertas.registrar(tipo, f"{f['metrica']} · {f['detalle']}{valor} (umbral: {f['umbral']})",
                              severidad=f["estado"], run_id=run_id, task_id="monitorear", metrica=f["metrica"])
    return df


def leer(run_id):
    with engine.connect() as cx:
        return pd.read_sql(text("""SELECT metrica, detalle, valor, unidad, umbral, estado
                                   FROM etl_control.metricas_ejecucion WHERE run_id = :r ORDER BY id"""),
                           cx, params={"r": run_id})
