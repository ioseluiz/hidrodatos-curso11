-- =====================================================================
-- Laboratorio No. 1 · Paso 4 · Tablas de homologación (idempotente)
-- El perfilado (Act. 1.3) mostró que UPPER(TRIM()) NO basta:
--   estado:      10 variantes → UPPER(TRIM) deja 5 → se necesitan 3 canónicos
--   tipo_activo: 22 variantes → 8 tipos canónicos
-- Una tabla (en lugar de un CASE escondido en el código) deja las reglas a la
-- vista, se puede auditar y se amplía sin tocar el pipeline.
-- =====================================================================

-- Clave de búsqueda: mayúsculas, sin espacios extremos, sin tildes y '_' → ' '
CREATE OR REPLACE FUNCTION etl_control.normalizar(valor TEXT) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT REPLACE(TRANSLATE(UPPER(TRIM(valor)), 'ÁÉÍÓÚÜÑ', 'AEIOUUN'), '_', ' ')
$$;

CREATE TABLE IF NOT EXISTS etl_control.homologacion (
    dominio            TEXT NOT NULL,      -- 'estado' | 'tipo_activo'
    valor_normalizado  TEXT NOT NULL,      -- resultado de etl_control.normalizar(valor_origen)
    valor_canonico     TEXT NOT NULL,      -- valor estándar que se guarda en Silver
    PRIMARY KEY (dominio, valor_normalizado)
);

INSERT INTO etl_control.homologacion (dominio, valor_normalizado, valor_canonico) VALUES
    -- F1 · estado de la orden (CERRADA, Cerrada, 'cerrada ', CERRADO → CERRADA; en_proceso → EN PROCESO)
    ('estado', 'ABIERTA',    'ABIERTA'),
    ('estado', 'EN PROCESO', 'EN PROCESO'),
    ('estado', 'CERRADA',    'CERRADA'),
    ('estado', 'CERRADO',    'CERRADA'),
    -- F2 · tipo de activo (22 variantes en texto libre → 8 tipos)
    ('tipo_activo', 'BOMBA',               'Bomba'),
    ('tipo_activo', 'BOMBA CENTRIFUGA',    'Bomba'),             -- subtipo: se agrupa en su tipo
    ('tipo_activo', 'COMPUERTA',           'Compuerta'),
    ('tipo_activo', 'GENERADOR',           'Generador'),
    ('tipo_activo', 'GENERADOR ELECTRICO', 'Generador'),
    ('tipo_activo', 'PLUVIOMETRO',         'Pluviómetro'),
    ('tipo_activo', 'SENSOR DE NIVEL',     'Sensor de nivel'),
    ('tipo_activo', 'SENSOR NIVEL',        'Sensor de nivel'),
    ('tipo_activo', 'TABLERO ELECTRICO',   'Tablero eléctrico'),
    ('tipo_activo', 'TUBERIA',             'Tubería'),
    ('tipo_activo', 'VALVULA',             'Válvula')
ON CONFLICT (dominio, valor_normalizado) DO UPDATE SET valor_canonico = EXCLUDED.valor_canonico;
