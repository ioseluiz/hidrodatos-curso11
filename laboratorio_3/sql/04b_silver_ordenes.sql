-- Paso 4 · silver.ordenes_trabajo ← bronze.ordenes_trabajo (F1, incremental: UPSERT por id_orden)
-- · Solo el lote de ESTA ejecución (_id_ejecucion = :run_id)
-- · estado homologado con etl_control.homologacion (10 variantes → 3); UPPER(TRIM) no bastaba
-- · id_activo en mayúsculas ('act-0042' → 'ACT-0042')
-- · fecha_cierre nula si la orden no está CERRADA (regla del cuaderno)
-- · DISTINCT ON + ORDER BY updated_at DESC: si una orden viene 2 veces en el lote, gana la más reciente
--   (sin esto, ON CONFLICT abortaría: "cannot affect row a second time")
-- · El UPDATE solo aplica si lo que llega no es más viejo que lo que ya hay (protege ante reprocesos)
WITH lote AS (
    SELECT DISTINCT ON (b.id_orden)
           b.id_orden,
           UPPER(TRIM(b.id_activo))                           AS id_activo,
           b.fecha_apertura,
           b.fecha_cierre,
           COALESCE(h.valor_canonico, UPPER(TRIM(b.estado)))  AS estado,
           TRIM(b.tipo_mantenimiento)                         AS tipo_mantenimiento,
           b.costo,
           b.updated_at
    FROM   bronze.ordenes_trabajo b
    LEFT   JOIN etl_control.homologacion h
           ON h.dominio = 'estado' AND h.valor_normalizado = etl_control.normalizar(b.estado)
    WHERE  b._id_ejecucion = :run_id
    ORDER  BY b.id_orden, b.updated_at DESC
), escritas AS (
    INSERT INTO silver.ordenes_trabajo AS s
           (id_orden, id_activo, fecha_apertura, fecha_cierre, estado, tipo_mantenimiento, costo, updated_at, _id_ejecucion, _fecha_carga)
    SELECT id_orden, id_activo, fecha_apertura,
           CASE WHEN estado = 'CERRADA' THEN fecha_cierre END,
           estado, tipo_mantenimiento, costo, updated_at, :run_id, now()
    FROM   lote
    ON CONFLICT (id_orden) DO UPDATE
       SET id_activo = EXCLUDED.id_activo, fecha_apertura = EXCLUDED.fecha_apertura,
           fecha_cierre = EXCLUDED.fecha_cierre, estado = EXCLUDED.estado,
           tipo_mantenimiento = EXCLUDED.tipo_mantenimiento, costo = EXCLUDED.costo,
           updated_at = EXCLUDED.updated_at, _id_ejecucion = EXCLUDED._id_ejecucion, _fecha_carga = now()
     WHERE s.updated_at <= EXCLUDED.updated_at                    -- un lote viejo no pisa uno nuevo
       AND (s.id_activo, s.fecha_apertura, s.fecha_cierre, s.estado, s.tipo_mantenimiento, s.costo, s.updated_at)
           IS DISTINCT FROM                                       -- Paso 6: si nada cambió, no se reescribe:
           (EXCLUDED.id_activo, EXCLUDED.fecha_apertura, EXCLUDED.fecha_cierre, EXCLUDED.estado,
            EXCLUDED.tipo_mantenimiento, EXCLUDED.costo, EXCLUDED.updated_at)   -- reejecutar = 0 actualizadas
    RETURNING (xmax = 0) AS insertada            -- truco de PostgreSQL: xmax = 0 → fila nueva; ≠ 0 → actualizada
)
SELECT COUNT(*) FILTER (WHERE insertada)     AS insertadas,
       COUNT(*) FILTER (WHERE NOT insertada) AS actualizadas,
       0                                     AS descartadas
FROM   escritas;
