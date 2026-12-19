-- Paso 4 · silver.lecturas ← bronze.lecturas_api (F3, incremental: UPSERT por estacion_id + ts)
-- · Solo el lote de ESTA ejecución (_id_ejecucion = :run_id)
-- · ts de texto a TIMESTAMP (ISO 8601) aceptando los 2 formatos vistos: '2026-10-18T06:00:00' y '19/10/2026 0:45'
-- · Coma decimal → punto ('0,8' → 0.8); conversión SEGURA: lo que no es número queda NULL, no aborta el lote
-- · Las filas cuyo ts no encaja en ningún formato se DESCARTAN de Silver (siguen en Bronze;
--   en el Laboratorio 2 irán a cuarentena)
-- · Paso 7: el formato se reconoce con regex, pero el VALOR se valida con pg_input_is_valid()
--   antes de convertir. '2026-10-32 08:00' encaja en el formato y un ::timestamp directo
--   abortaba la transacción de TODO Silver; ahora esa fila queda NULL y se descarta sola.
-- · Deduplicación por (estacion_id, ts): elimina las 250 copias exactas
-- · Laboratorio 2 · Paso 4: se EXCLUYEN los registros pendientes en quarantine.lecturas_rechazadas
--   que rechazó la validación de ESTA ejecución (ultima_ejecucion = :run_id). Las reglas se
--   deciden en Python (calidad.py) y Silver las respeta por _hash_registro. Si la validación no
--   se ejecutó, ningún registro tiene esta marca y Silver se comporta igual que en el Laboratorio 1.
WITH tipificado AS (
    SELECT UPPER(TRIM(estacion_id)) AS estacion_id,
           CASE WHEN pg_input_is_valid(ts_iso, 'timestamp') THEN ts_iso::timestamp END AS ts,   -- 2) el VALOR se valida
           CASE WHEN REPLACE(TRIM(lluvia_mm), ',', '.') ~ '^-?\d+(\.\d+)?$' THEN REPLACE(TRIM(lluvia_mm), ',', '.')::numeric END AS lluvia_mm,
           CASE WHEN REPLACE(TRIM(nivel_m),   ',', '.') ~ '^-?\d+(\.\d+)?$' THEN REPLACE(TRIM(nivel_m),   ',', '.')::numeric END AS nivel_m,
           CASE WHEN REPLACE(TRIM(temp_c),    ',', '.') ~ '^-?\d+(\.\d+)?$' THEN REPLACE(TRIM(temp_c),    ',', '.')::numeric END AS temp_c,
           _hash_registro
    FROM  (SELECT b.*,
                  CASE WHEN TRIM(b.ts) ~ '^\d{4}-\d{2}-\d{2}[T ]\d{1,2}:\d{2}(:\d{2})?$'
                       THEN REPLACE(TRIM(b.ts), 'T', ' ')
                       WHEN TRIM(b.ts) ~ '^\d{1,2}/\d{1,2}/\d{4} \d{1,2}:\d{2}$'
                       THEN regexp_replace(TRIM(b.ts), '^(\d{1,2})/(\d{1,2})/(\d{4}) ', '\3-\2-\1 ')
                  END AS ts_iso                          -- 1) el FORMATO se reconoce con regex
           FROM   bronze.lecturas_api b
           WHERE  b._id_ejecucion = :run_id
             AND  NOT EXISTS (SELECT 1 FROM quarantine.lecturas_rechazadas q        -- Lab. 2 · Paso 4
                              WHERE q._hash_registro = b._hash_registro AND q.ultima_ejecucion = :run_id
                                AND NOT q.reprocesado)) b
), lote AS (
    SELECT DISTINCT ON (estacion_id, ts) *
    FROM   tipificado
    WHERE  ts IS NOT NULL
    ORDER  BY estacion_id, ts, _hash_registro
), escritas AS (
    INSERT INTO silver.lecturas AS s (estacion_id, ts, lluvia_mm, nivel_m, temp_c, _id_ejecucion, _fecha_carga)
    SELECT estacion_id, ts, lluvia_mm, nivel_m, temp_c, :run_id, now()
    FROM   lote
    ON CONFLICT (estacion_id, ts) DO UPDATE
       SET lluvia_mm = EXCLUDED.lluvia_mm, nivel_m = EXCLUDED.nivel_m, temp_c = EXCLUDED.temp_c,
           _id_ejecucion = EXCLUDED._id_ejecucion, _fecha_carga = now()
     WHERE (s.lluvia_mm, s.nivel_m, s.temp_c) IS DISTINCT FROM          -- Paso 6: solo si el valor cambió
           (EXCLUDED.lluvia_mm, EXCLUDED.nivel_m, EXCLUDED.temp_c)      -- (IS DISTINCT FROM compara bien los NULL)
    RETURNING (xmax = 0) AS insertada
)
SELECT (SELECT COUNT(*) FILTER (WHERE insertada)     FROM escritas) AS insertadas,
       (SELECT COUNT(*) FILTER (WHERE NOT insertada) FROM escritas) AS actualizadas,
       (SELECT COUNT(*) FROM tipificado WHERE ts IS NULL)           AS descartadas,
       (SELECT COUNT(*) FROM bronze.lecturas_api b
        WHERE  b._id_ejecucion = :run_id
          AND  EXISTS (SELECT 1 FROM quarantine.lecturas_rechazadas q
                       WHERE q._hash_registro = b._hash_registro AND q.ultima_ejecucion = :run_id
                         AND NOT q.reprocesado)) AS en_cuarentena;
