"""
cuarentena · Paso 4 del Laboratorio 2: zona de cuarentena y registro de advertencias.

    validar_lecturas (Paso 3)
        ├─ rechazados   ──▶ quarantine.lecturas_rechazadas   (NO llegan a Silver)
        └─ advertencias ──▶ etl_control.advertencias_calidad (SÍ llegan a Silver)

Silver (sql/04c) excluye los registros de Bronze que rechazó la validación de SU
ejecución (ultima_ejecucion = run_id). Así la decisión de Pandera se respeta aunque
Silver se escriba en SQL.

Idempotencia:
  · Reintento con el mismo run_id: se deshace lo que ese run_id había escrito y se
    vuelve a escribir.
  · Un registro pendiente no se duplica entre ejecuciones (índice único parcial): las
    12 lecturas futuras llegan de nuevo en cada ejecución y quedan una sola vez, con
    ultima_ejecucion actualizada y veces_recibido + 1.

Reproceso (pipeline.reprocesar_cuarentena): los registros corregidos vuelven a entrar al
pipeline como un lote nuevo de Bronze y pasan por la MISMA validación. Si ya cumplen,
llegan a Silver y Gold; si no, vuelven a cuarentena. Nunca se insertan directamente en
Silver. Los originales se marcan como reprocesados solo si esa ejecución termina bien.
"""
import json

import pandas as pd
from sqlalchemy import text

from . import calidad
from .db import engine, ejecutar_sql


def preparar_cuarentena():
    """Crea o completa quarantine.lecturas_rechazadas y etl_control.advertencias_calidad (idempotente)."""
    ejecutar_sql("06_cuarentena.sql")


def _json(fila):
    """El registro original como JSON: texto tal como llegó, nulos como null."""
    return json.dumps({k: (None if pd.isna(v) else v) for k, v in fila.items()}, ensure_ascii=False, default=str)


def enviar_a_cuarentena(resultado, run_id):
    """Escribe los rechazados y las advertencias de un ResultadoValidacion.
    Devuelve cuántos rechazados son nuevos y cuántos ya estaban pendientes de otra ejecución."""
    rech = resultado.rechazados
    filas = [{"reg": _json(r[calidad.COLUMNAS_NEGOCIO + ["_hash_registro"]]), "regla": r["regla"],
              "motivo": r["motivo"], "run": run_id, "hash": r["_hash_registro"],
              "est": None if pd.isna(r["estacion_id"]) else r["estacion_id"],
              "ts": None if pd.isna(r["ts"]) else r["ts"]} for _, r in rech.iterrows()]
    adv = [{"run": run_id, "hash": a["_hash_registro"], "regla": a["regla"], "motivo": a["motivo"]}
           for _, a in resultado.advertencias.iterrows()]
    with engine.begin() as cx:
        # Reintento con el mismo run_id: se deshace lo que ese run_id había escrito
        cx.execute(text("DELETE FROM quarantine.lecturas_rechazadas WHERE _id_ejecucion = :r AND NOT reprocesado"),
                   {"r": run_id})
        cx.execute(text("UPDATE quarantine.lecturas_rechazadas SET ultima_ejecucion = _id_ejecucion, "
                        "veces_recibido = veces_recibido - 1 WHERE ultima_ejecucion = :r AND _id_ejecucion <> :r"),
                   {"r": run_id})
        cx.execute(text("DELETE FROM etl_control.advertencias_calidad WHERE _id_ejecucion = :r"), {"r": run_id})
        nuevos = 0
        for f in filas:                     # ya pendiente de otra ejecución: se actualiza, no se duplica
            nuevos += cx.execute(text("""
                INSERT INTO quarantine.lecturas_rechazadas
                       (registro_original, regla, motivo, _id_ejecucion, _hash_registro, estacion_id, ts,
                        ultima_ejecucion, veces_recibido)
                VALUES (CAST(:reg AS jsonb), :regla, :motivo, :run, :hash, :est, :ts, :run, 1)
                ON CONFLICT (_hash_registro) WHERE NOT reprocesado DO UPDATE
                   SET ultima_ejecucion = EXCLUDED.ultima_ejecucion,
                       veces_recibido   = quarantine.lecturas_rechazadas.veces_recibido + 1
                RETURNING (xmax = 0) AS nuevo"""), f).scalar()
        if adv:
            cx.execute(text("INSERT INTO etl_control.advertencias_calidad (_id_ejecucion, _hash_registro, regla, motivo) "
                            "VALUES (:run, :hash, :regla, :motivo) ON CONFLICT DO NOTHING"), adv)
    return {"rechazados": len(filas), "nuevos_en_cuarentena": nuevos,
            "ya_pendientes": len(filas) - nuevos, "advertencias": len(adv)}


def resumen(run_id=None):
    """Registros en cuarentena por regla (de una ejecución o de todas)."""
    filtro = "WHERE _id_ejecucion = :r" if run_id else ""
    with engine.connect() as cx:
        return pd.read_sql(text(f"""
            SELECT regla, COUNT(*) AS registros, COUNT(*) FILTER (WHERE NOT reprocesado) AS pendientes,
                   COUNT(*) FILTER (WHERE reprocesado) AS reprocesados, MIN(motivo) AS ejemplo_de_motivo
            FROM quarantine.lecturas_rechazadas {filtro} GROUP BY regla ORDER BY regla"""), cx, params={"r": run_id})


def pendientes(regla=None):
    """Registros pendientes en cuarentena, con el registro original desplegado en columnas."""
    with engine.connect() as cx:
        df = pd.read_sql(text("""
            SELECT id, regla, motivo, _id_ejecucion, fecha, registro_original
            FROM quarantine.lecturas_rechazadas
            WHERE NOT reprocesado AND (CAST(:g AS text) IS NULL OR regla = :g) ORDER BY id"""),
            cx, params={"g": regla})
    original = pd.json_normalize(df.pop("registro_original"))
    return pd.concat([df, original], axis=1)


def preparar_reproceso(ids, corregir):
    """Lee de cuarentena los registros pendientes 'ids' y les aplica 'corregir' (función que
    recibe y devuelve el DataFrame de registros originales). Devuelve (lote corregido, ids
    leídos). Solo lee: los originales siguen pendientes hasta que el reproceso termine bien."""
    with engine.connect() as cx:
        df = pd.read_sql(text("SELECT id, registro_original FROM quarantine.lecturas_rechazadas "
                              "WHERE id = ANY(:ids) AND NOT reprocesado ORDER BY id"), cx, params={"ids": list(ids)})
    lote = corregir(pd.json_normalize(df["registro_original"]))[calidad.COLUMNAS_NEGOCIO]
    return lote.astype(object).where(lote.notna(), None), list(df["id"])


def marcar_reprocesados(ids, run_id, motivo_correccion):
    """Marca los originales como reprocesados. Llamar SOLO cuando el pipeline del reproceso
    terminó con éxito: si fallara antes, los originales deben seguir pendientes.
    Se excluyen los que el reproceso volvió a rechazar SIN cambios (mismo hash: su fila tiene
    ultima_ejecucion = run_id): siguen pendientes. Si la corrección cambió el registro pero
    sigue sin cumplir, la versión corregida queda pendiente en su propia fila y el original
    se marca como reprocesado (reemplazado)."""
    with engine.begin() as cx:
        return cx.execute(text(
            "UPDATE quarantine.lecturas_rechazadas SET reprocesado = TRUE, fecha_reproceso = now(), "
            "reprocesado_en = :run, motivo = motivo || ' · reproceso: ' || :m "
            "WHERE id = ANY(:ids) AND NOT reprocesado AND ultima_ejecucion IS DISTINCT FROM :run"),
            {"run": run_id, "m": motivo_correccion, "ids": list(ids)}).rowcount
