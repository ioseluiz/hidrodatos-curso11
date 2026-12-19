-- =====================================================================
-- Laboratorio No. 2 · Paso 4 · Zona de cuarentena
-- quarantine.lecturas_rechazadas: registro original, regla incumplida,
-- motivo, _id_ejecucion y fecha (lo que pide el cuaderno).
--
-- IDEMPOTENTE: el script 01 del curso ya crea la tabla con esas columnas.
-- Aquí se crea solo si no existe y se le agregan las columnas que el
-- pipeline necesita, sin borrar nada:
--   · _hash_registro      vínculo con bronze.lecturas_api: identifica en Bronze
--                         el registro rechazado.
--   · estacion_id, ts     del registro original, para consultar sin abrir el JSON.
--   · ultima_ejecucion,   la última ejecución que recibió y rechazó el registro, y
--     veces_recibido      cuántas veces llegó. Silver excluye lo que rechazó SU
--                         ejecución (ultima_ejecucion = run_id), no todo lo pendiente:
--                         un registro que vuelve sin cambios pero ya cumple (p. ej. su
--                         estación se catalogó) debe poder entrar.
--   · fecha_reproceso,    cuándo y en qué ejecución salió de cuarentena
--     reprocesado_en      (ver pipeline.reprocesar_cuarentena).
--
-- Un registro PENDIENTE aparece una sola vez (índice único parcial). Las 12
-- lecturas futuras vuelven a llegar en cada ejecución: no se duplican, se
-- actualiza ultima_ejecucion y suma veces_recibido.
-- (Sin punto y coma en los comentarios: el script se ejecuta completo.)
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS quarantine;
COMMENT ON SCHEMA quarantine IS 'Zona de cuarentena: registros que incumplen una regla crítica de calidad.';

CREATE TABLE IF NOT EXISTS quarantine.lecturas_rechazadas (
    id                 BIGSERIAL PRIMARY KEY,
    registro_original  JSONB NOT NULL,                -- la fila de Bronze tal como llegó (texto)
    regla              TEXT NOT NULL,                 -- id(s) de la matriz: 'R01' o 'R01, R09'
    motivo             TEXT,                          -- valor encontrado + criterio incumplido
    _id_ejecucion      TEXT,                          -- ejecución que lo rechazó
    fecha              TIMESTAMP DEFAULT now(),
    reprocesado        BOOLEAN DEFAULT FALSE
);

ALTER TABLE quarantine.lecturas_rechazadas
    ADD COLUMN IF NOT EXISTS _hash_registro  TEXT,
    ADD COLUMN IF NOT EXISTS estacion_id     TEXT,
    ADD COLUMN IF NOT EXISTS ts              TEXT,       -- texto: puede ser justo el valor inválido
    ADD COLUMN IF NOT EXISTS ultima_ejecucion TEXT,
    ADD COLUMN IF NOT EXISTS veces_recibido  INTEGER DEFAULT 1,
    ADD COLUMN IF NOT EXISTS fecha_reproceso TIMESTAMP,
    ADD COLUMN IF NOT EXISTS reprocesado_en  TEXT;       -- _id_ejecucion del reproceso

CREATE UNIQUE INDEX IF NOT EXISTS ux_rechazadas_pendientes
    ON quarantine.lecturas_rechazadas (_hash_registro) WHERE NOT reprocesado;
CREATE INDEX IF NOT EXISTS ix_rechazadas_ejecucion ON quarantine.lecturas_rechazadas (_id_ejecucion);
CREATE INDEX IF NOT EXISTS ix_rechazadas_ultima    ON quarantine.lecturas_rechazadas (ultima_ejecucion, _hash_registro);

-- Vista de apoyo del curso, ampliada con pendientes y reprocesados
CREATE OR REPLACE VIEW quarantine.resumen_rechazos AS
SELECT _id_ejecucion, regla, COUNT(*) AS registros,
       COUNT(*) FILTER (WHERE NOT reprocesado) AS pendientes,
       COUNT(*) FILTER (WHERE reprocesado)     AS reprocesados
FROM   quarantine.lecturas_rechazadas
GROUP  BY _id_ejecucion, regla;

-- Advertencias: el registro PASA a Silver, pero la falla queda registrada (severidad del Paso 2)
CREATE TABLE IF NOT EXISTS etl_control.advertencias_calidad (
    id              BIGSERIAL PRIMARY KEY,
    _id_ejecucion   TEXT NOT NULL,
    _hash_registro  TEXT NOT NULL,
    regla           TEXT NOT NULL,
    motivo          TEXT,
    fecha           TIMESTAMP DEFAULT now(),
    UNIQUE (_id_ejecucion, _hash_registro, regla)
);
