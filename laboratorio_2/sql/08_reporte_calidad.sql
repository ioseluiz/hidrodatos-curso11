-- =====================================================================
-- Laboratorio No. 2 · Paso 6 · Reporte de calidad y decisión sobre el lote
-- etl_control.reporte_calidad: un indicador por dimensión y ejecución, con
--   su umbral y su estado (verde, amarillo, rojo).
-- etl_control.decision_lote: la decisión de la ejecución (publicar,
--   publicar con advertencia o retener) y su justificación. Es lo que un
--   tablero consultaría para saber si el Gold del día viene con advertencia.
-- IDEMPOTENTE. (Sin punto y coma en los comentarios.)
-- =====================================================================

CREATE TABLE IF NOT EXISTS etl_control.reporte_calidad (
    run_id         TEXT NOT NULL,
    orden          INTEGER NOT NULL,
    dimension      TEXT NOT NULL,
    reglas         TEXT,              -- reglas críticas que definen "válido" · advertencias entre paréntesis
    total          INTEGER,           -- registros u objetos evaluados (NULL en oportunidad)
    validos        INTEGER,
    pct_calidad    NUMERIC(6,2),      -- validos / total × 100 (en oportunidad: horas)
    umbral         TEXT NOT NULL,
    estado         TEXT NOT NULL,     -- verde | amarillo | rojo | sin datos
    advertencias   INTEGER,           -- fallas de reglas de advertencia (no restan)
    detalle        TEXT,
    fecha          TIMESTAMP DEFAULT now(),
    PRIMARY KEY (run_id, dimension)
);

CREATE TABLE IF NOT EXISTS etl_control.decision_lote (
    run_id         TEXT PRIMARY KEY,
    decision       TEXT NOT NULL CHECK (decision IN ('Publicar en Gold', 'Publicar con advertencia', 'Retener el lote')),
    justificacion  TEXT NOT NULL,
    fecha          TIMESTAMP DEFAULT now()
);
