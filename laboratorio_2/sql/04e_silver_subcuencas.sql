-- Paso 4 · silver.subcuencas ← bronze.subcuencas (F5, carga completa: TRUNCATE + INSERT)
-- · Reparar (ST_MakeValid) la geometría inválida de SC-07 y REPROYECTAR de EPSG:4326 a 32617
-- · ST_CollectionExtract(…, 3) + ST_Multi: la reparación convierte SC-07 en MultiPolygon y la
--   columna de Silver es geometry(MultiPolygon, 32617): todas se fuerzan a multi o el INSERT falla
-- · id_subcuen (recortado a 10 caracteres por el .dbf) → id_subcuenca
-- · area_km2 se calcula DESPUÉS de reproyectar: en grados el área no tiene sentido
WITH reparado AS (
    SELECT DISTINCT ON (UPPER(TRIM(id_subcuen)))
           UPPER(TRIM(id_subcuen)) AS id_subcuenca,
           TRIM(nombre)            AS nombre,
           TRIM(cod_cuenca)        AS cod_cuenca,
           ST_Multi(ST_CollectionExtract(ST_Transform(ST_MakeValid(geometry), 32617), 3))::geometry(MultiPolygon, 32617) AS geom
    FROM   bronze.subcuencas
    ORDER  BY UPPER(TRIM(id_subcuen)), _hash_registro
), escritas AS (
    INSERT INTO silver.subcuencas (id_subcuenca, nombre, cod_cuenca, area_km2, geom)
    SELECT id_subcuenca, nombre, cod_cuenca, ROUND((ST_Area(geom) / 1e6)::numeric, 2), geom
    FROM   reparado
    RETURNING 1
)
SELECT COUNT(*) AS insertadas, 0 AS actualizadas, 0 AS descartadas FROM escritas;
