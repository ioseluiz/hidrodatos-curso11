-- =====================================================================
-- Laboratorio No. 1 · Paso 1 · Preparar la base
-- Crea los esquemas bronze, silver, gold y etl_control, y la tabla
-- etl_control.watermark (fuente, ultimo_valor).
--
-- Es IDEMPOTENTE: usa IF NOT EXISTS y ON CONFLICT DO NOTHING, así que se
-- puede ejecutar las veces que sea sin borrar datos ni duplicar filas.
-- (El script 01 del curso, en cambio, hace DROP SCHEMA ... CASCADE.)
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS postgis;          -- necesaria para las geometrías de F4 y F5

CREATE SCHEMA IF NOT EXISTS bronze;              -- dato crudo + columnas técnicas
CREATE SCHEMA IF NOT EXISTS silver;              -- limpio, validado, EPSG:32617
CREATE SCHEMA IF NOT EXISTS gold;                -- productos de consumo
CREATE SCHEMA IF NOT EXISTS etl_control;         -- control del pipeline
COMMENT ON SCHEMA etl_control IS 'Control del pipeline: marca de agua y auditoría de ejecuciones.';

CREATE TABLE IF NOT EXISTS etl_control.watermark (
    fuente          TEXT PRIMARY KEY,            -- una fila por fuente incremental
    ultimo_valor    TIMESTAMP NOT NULL,          -- último updated_at / ts cargado con éxito
    actualizado_en  TIMESTAMP DEFAULT now()      -- cuándo se movió la marca por última vez
);

-- Solo las fuentes INCREMENTALES tienen marca de agua (F1 y F3).
-- F2, F4 y F5 son cargas completas: no la necesitan.
-- '1900-01-01' = "nunca se ha cargado": la primera corrida trae todo.
INSERT INTO etl_control.watermark (fuente, ultimo_valor) VALUES
    ('ordenes_trabajo', '1900-01-01'),
    ('lecturas_api',    '1900-01-01')
ON CONFLICT (fuente) DO NOTHING;                 -- si ya existe, no se toca la marca actual
