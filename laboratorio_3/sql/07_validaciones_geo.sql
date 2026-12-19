-- =====================================================================
-- Laboratorio No. 2 · Paso 5 · Registro de validaciones geoespaciales
-- quarantine.geometrias_observadas: una fila por hallazgo de las reglas
-- G01–G05 sobre F4 (estaciones) y F5 (subcuencas).
--
-- Mismo principio que las lecturas: la validación (GeoPandas, geo.py)
-- DECIDE y registra la acción, y Silver (sql/04d y 04e) la APLICA. Silver
-- busca los hallazgos del lote de Bronze que está cargando (_id_ejecucion de
-- la fila de Bronze), no de la ejecución actual: un reproceso de F3 que no
-- recarga F4 ni F5 sigue aplicando las correcciones de su última carga.
-- Sin validación no hay hallazgos y Silver se comporta como en el Laboratorio 1.
--
-- Acciones que Silver entiende (columna accion_silver):
--   'geom_nula'        F4 · la estación se conserva sin geometría (G03)
--   'descartar_parte'  F5 · se eliminan las partes de la reparación contenidas (99 % o más de
--                      su área) en otra subcuenca. La parte descartada queda en geometria_original (G05)
--   'excluir'          F5 · la subcuenca no entra a Silver (G01 sin reparación posible)
--   NULL               solo se registra (advertencias, o corrección que Silver ya hace)
-- IDEMPOTENTE. (Sin punto y coma en los comentarios.)
-- =====================================================================

CREATE TABLE IF NOT EXISTS quarantine.geometrias_observadas (
    id                 BIGSERIAL PRIMARY KEY,
    _id_ejecucion      TEXT NOT NULL,              -- ejecución que cargó la capa en Bronze
    capa               TEXT NOT NULL,              -- F4 | F5
    id_objeto          TEXT NOT NULL,              -- estacion_id, id_subcuenca o par 'SC-07 × SC-11'
    regla              TEXT NOT NULL,              -- G01 … G05
    severidad          TEXT NOT NULL,              -- Crítica | Advertencia
    detalle            TEXT,                       -- qué se encontró (motivo, distancia, área)
    accion             TEXT,                       -- acción tomada, legible
    accion_silver      TEXT,                       -- acción que ejecuta Silver (ver arriba)
    corregida          BOOLEAN NOT NULL,           -- ¿el problema quedó resuelto en Silver?
    geometria_original TEXT,                       -- WKT de Bronze o de la parte descartada
    fecha              TIMESTAMP DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_geo_obs_ejecucion ON quarantine.geometrias_observadas (_id_ejecucion, capa, id_objeto);
