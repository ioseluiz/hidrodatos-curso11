-- =====================================================================
-- Paso 5 · gold.disponibilidad_activos_diaria  (reemplazo de partición por fecha)
-- Una fila por (fecha de apertura, activo): órdenes abiertas y cerradas, horas
-- fuera de servicio, tipo de activo y subcuenca.
--
-- · Fechas a recalcular: las que tocó ESTA ejecución (órdenes de Silver con
--   _id_ejecucion = :run_id), o un rango explícito :desde–:hasta si se indica.
--   Se BORRAN y se vuelven a INSERTAR en la misma transacción: idempotente.
-- · TODO del código base resuelto: id_subcuenca por la cadena
--   activo → ubicacion_id (estación) → subcuenca (unión espacial ST_Within).
-- · LEFT JOIN con activos: el código base usaba JOIN y perdía las 93 órdenes de
--   activos inexistentes en el catálogo. Aquí se conservan (tipo_activo NULL).
-- · Horas fuera de servicio (definición del código base): duración de las órdenes
--   CORRECTIVAS cerradas, solo si el cierre es posterior a la apertura.
--   Preventivo e inspección son planificados: no cuentan como falla.
-- (Sin punto y coma en los comentarios: el script se divide por sentencias.)
-- =====================================================================
CREATE TEMP TABLE _fechas_disponibilidad ON COMMIT DROP AS
SELECT DISTINCT fecha_apertura::date AS fecha
FROM   silver.ordenes_trabajo
WHERE  (CAST(:desde AS date) IS NULL AND _id_ejecucion = :run_id)
   OR  (fecha_apertura::date BETWEEN CAST(:desde AS date) AND CAST(:hasta AS date));

DELETE FROM gold.disponibilidad_activos_diaria
WHERE  fecha IN (SELECT fecha FROM _fechas_disponibilidad);

INSERT INTO gold.disponibilidad_activos_diaria
       (fecha, id_activo, tipo_activo, id_subcuenca, ordenes_abiertas, ordenes_cerradas, horas_fuera_servicio, _id_ejecucion)
SELECT o.fecha_apertura::date,
       o.id_activo,
       a.tipo_activo,
       ub.id_subcuenca,
       COUNT(*) FILTER (WHERE o.estado <> 'CERRADA'),
       COUNT(*) FILTER (WHERE o.estado =  'CERRADA'),
       COALESCE(ROUND(SUM(EXTRACT(EPOCH FROM (o.fecha_cierre - o.fecha_apertura)) / 3600.0)
                      FILTER (WHERE o.tipo_mantenimiento = 'Correctivo' AND o.fecha_cierre > o.fecha_apertura), 2), 0),
       :run_id
FROM   silver.ordenes_trabajo o
LEFT   JOIN silver.activos a ON a.id_activo = o.id_activo
LEFT   JOIN LATERAL (
         SELECT s.id_subcuenca
         FROM   silver.estaciones e
         JOIN   silver.subcuencas s ON ST_Within(e.geom, s.geom)
         WHERE  e.estacion_id = a.ubicacion_id
         LIMIT  1
       ) ub ON TRUE
WHERE  o.fecha_apertura::date IN (SELECT fecha FROM _fechas_disponibilidad)
GROUP  BY o.fecha_apertura::date, o.id_activo, a.tipo_activo, ub.id_subcuenca;
