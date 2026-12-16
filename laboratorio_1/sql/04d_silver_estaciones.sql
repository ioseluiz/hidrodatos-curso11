-- Paso 4 · silver.estaciones ← bronze.estaciones (F4, carga completa: TRUNCATE + INSERT)
-- · activa 0/1 → BOOLEAN   · geometría a EPSG:32617 (ya venía en 32617; ST_Transform lo garantiza)
-- · Validar ubicación (fuera de la cuenca, (0,0)) es una regla de calidad: Laboratorio 2
WITH escritas AS (
    INSERT INTO silver.estaciones (estacion_id, nombre, tipo, elevacion_m, activa, geom)
    SELECT DISTINCT ON (UPPER(TRIM(estacion_id)))
           UPPER(TRIM(estacion_id)), TRIM(nombre), TRIM(tipo), elevacion_m,
           (activa::int = 1),
           ST_Transform(geometry, 32617)::geometry(Point, 32617)
    FROM   bronze.estaciones
    ORDER  BY UPPER(TRIM(estacion_id)), _hash_registro
    RETURNING 1
)
SELECT COUNT(*) AS insertadas, 0 AS actualizadas, 0 AS descartadas FROM escritas;
