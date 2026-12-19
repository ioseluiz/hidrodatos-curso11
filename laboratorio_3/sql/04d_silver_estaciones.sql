-- Paso 4 · silver.estaciones ← bronze.estaciones (F4, carga completa: TRUNCATE + INSERT)
-- · activa 0/1 → BOOLEAN   · geometría a EPSG:32617 (ya venía en 32617; ST_Transform lo garantiza)
-- · Laboratorio 2 · Paso 5: si la validación geoespacial (geo.py) registró para el lote de Bronze
--   la acción 'geom_nula' (regla G03, coordenada nula o en (0,0)), la estación se carga SIN
--   geometría: sigue existiendo para las lecturas, pero no entra a la unión espacial de Gold.
--   Sin validación no hay hallazgos y la estación se carga igual que en el Laboratorio 1.
WITH escritas AS (
    INSERT INTO silver.estaciones (estacion_id, nombre, tipo, elevacion_m, activa, geom)
    SELECT DISTINCT ON (UPPER(TRIM(b.estacion_id)))
           UPPER(TRIM(b.estacion_id)), TRIM(b.nombre), TRIM(b.tipo), b.elevacion_m,
           (b.activa::int = 1),
           CASE WHEN EXISTS (SELECT 1 FROM quarantine.geometrias_observadas g
                             WHERE g._id_ejecucion = b._id_ejecucion AND g.capa = 'F4'
                               AND g.id_objeto = UPPER(TRIM(b.estacion_id)) AND g.accion_silver = 'geom_nula')
                THEN NULL
                ELSE ST_Transform(b.geometry, 32617)::geometry(Point, 32617) END
    FROM   bronze.estaciones b
    ORDER  BY UPPER(TRIM(b.estacion_id)), b._hash_registro
    RETURNING geom
)
SELECT COUNT(*) AS insertadas, 0 AS actualizadas, 0 AS descartadas,
       COUNT(*) FILTER (WHERE geom IS NULL) AS sin_geometria FROM escritas;
