-- Paso 4 · silver.subcuencas ← bronze.subcuencas (F5, carga completa: TRUNCATE + INSERT)
-- · Reparar (ST_MakeValid) la geometría inválida de SC-07 y REPROYECTAR de EPSG:4326 a 32617
-- · ST_CollectionExtract(…, 3) + ST_Multi: la reparación convierte SC-07 en MultiPolygon y la
--   columna de Silver es geometry(MultiPolygon, 32617): todas se fuerzan a multi o el INSERT falla
-- · id_subcuen (recortado a 10 caracteres por el .dbf) → id_subcuenca
-- · area_km2 se calcula DESPUÉS de reproyectar: en grados el área no tiene sentido
-- · Laboratorio 2 · Paso 5, según los hallazgos de geo.py para el lote de Bronze:
--   'descartar_parte' (G05) → de la subcuenca reparada se eliminan las partes contenidas en un
--   99 % o más en OTRA subcuenca (pliegue del anillo original que invade a la vecina).
--   'excluir' (G01 sin reparación posible) → la subcuenca no entra a Silver.
--   Sin validación no hay hallazgos y la subcuenca se carga igual que en el Laboratorio 1.
WITH base AS (
    SELECT DISTINCT ON (UPPER(TRIM(id_subcuen)))
           UPPER(TRIM(id_subcuen)) AS id_subcuenca,
           TRIM(nombre)            AS nombre,
           TRIM(cod_cuenca)        AS cod_cuenca,
           _id_ejecucion,
           ST_Multi(ST_CollectionExtract(ST_Transform(ST_MakeValid(geometry), 32617), 3)) AS geom
    FROM   bronze.subcuencas
    ORDER  BY UPPER(TRIM(id_subcuen)), _hash_registro
), accion AS (
    SELECT b.id_subcuenca,
           COALESCE(bool_or(g.accion_silver = 'excluir'), FALSE)         AS excluir,
           COALESCE(bool_or(g.accion_silver = 'descartar_parte'), FALSE) AS descartar
    FROM   base b
    LEFT   JOIN quarantine.geometrias_observadas g
           ON  g._id_ejecucion = b._id_ejecucion AND g.capa = 'F5'
           AND (g.id_objeto = b.id_subcuenca OR g.id_objeto LIKE b.id_subcuenca || ' × %')
    GROUP  BY b.id_subcuenca
), partes AS (
    SELECT b.id_subcuenca, (ST_Dump(b.geom)).geom AS parte
    FROM   base b JOIN accion a USING (id_subcuenca)
    WHERE  a.descartar
), conservadas AS (
    SELECT p.id_subcuenca, ST_Multi(ST_Collect(p.parte)) AS geom
    FROM   partes p
    WHERE  NOT EXISTS (SELECT 1 FROM base o
                       WHERE o.id_subcuenca <> p.id_subcuenca
                         AND ST_Area(ST_Intersection(p.parte, o.geom)) >= 0.99 * ST_Area(p.parte))
    GROUP  BY p.id_subcuenca
), reparado AS (
    SELECT b.id_subcuenca, b.nombre, b.cod_cuenca,
           COALESCE(c.geom, b.geom)::geometry(MultiPolygon, 32617) AS geom
    FROM   base b
    JOIN   accion a USING (id_subcuenca)
    LEFT   JOIN conservadas c USING (id_subcuenca)
    WHERE  NOT a.excluir
), escritas AS (
    INSERT INTO silver.subcuencas (id_subcuenca, nombre, cod_cuenca, area_km2, geom)
    SELECT id_subcuenca, nombre, cod_cuenca, ROUND((ST_Area(geom) / 1e6)::numeric, 2), geom
    FROM   reparado
    RETURNING 1
)
SELECT COUNT(*) AS insertadas, 0 AS actualizadas,
       (SELECT COUNT(*) FROM accion WHERE excluir) AS descartadas FROM escritas;
