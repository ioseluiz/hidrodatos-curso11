-- Paso 4 · silver.activos ← bronze.activos_catalogo (F2, carga completa: TRUNCATE + INSERT)
-- · tipo → tipo_activo homologado (22 → 8)   · fechas a DATE   · claves en mayúsculas sin espacios
-- · DEDUPLICACIÓN 1 560 → 1 500 con regla DETERMINISTA: entre versiones del mismo id_activo se
--   prefiere el nombre que NO está todo en mayúsculas (las 15 diferencias son "  BOMBA 001-0228  "
--   vs "Bomba 001-0228"); el hash desempata el resto (copias exactas). Misma entrada → mismo resultado.
WITH normalizado AS (
    SELECT UPPER(TRIM(b.id_activo))                       AS id_activo,
           TRIM(b.nombre)                                 AS nombre,
           COALESCE(h.valor_canonico, TRIM(b.tipo))       AS tipo_activo,
           UPPER(TRIM(b.ubicacion_id))                    AS ubicacion_id,
           CASE WHEN TRIM(b.fecha_instalacion) ~ '^\d{4}-\d{2}-\d{2}$'          -- formato con regex,
                 AND pg_input_is_valid(TRIM(b.fecha_instalacion), 'date')          -- valor con PostgreSQL (Paso 7)
                THEN TRIM(b.fecha_instalacion)::date END  AS fecha_instalacion,
           INITCAP(TRIM(b.criticidad))                    AS criticidad,
           b._hash_registro
    FROM   bronze.activos_catalogo b
    LEFT   JOIN etl_control.homologacion h
           ON h.dominio = 'tipo_activo' AND h.valor_normalizado = etl_control.normalizar(b.tipo)
), lote AS (
    SELECT DISTINCT ON (id_activo) *
    FROM   normalizado
    ORDER  BY id_activo, (nombre = UPPER(nombre)), _hash_registro
), escritas AS (
    INSERT INTO silver.activos (id_activo, nombre, tipo_activo, ubicacion_id, fecha_instalacion, criticidad, _id_ejecucion, _fecha_carga)
    SELECT id_activo, nombre, tipo_activo, ubicacion_id, fecha_instalacion, criticidad, :run_id, now()
    FROM   lote
    RETURNING 1
)
SELECT COUNT(*) AS insertadas, 0 AS actualizadas, 0 AS descartadas FROM escritas;
