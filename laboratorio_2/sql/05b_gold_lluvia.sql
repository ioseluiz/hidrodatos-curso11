-- =====================================================================
-- Paso 5 · gold.lluvia_subcuenca_diaria  (reemplazo de partición por fecha)
-- Una fila por (fecha, subcuenca): lluvia acumulada, nivel máximo, número de
-- estaciones que reportaron y la geometría de la subcuenca.
--
-- · UNIÓN ESPACIAL: cada estación se asigna a su subcuenca con ST_Within
--   (ambas capas en EPSG:32617 desde Silver).
-- · lluvia_acumulada_mm = lluvia total del día / estaciones que reportaron, es
--   decir, el PROMEDIO de lo que llovió en las estaciones de la subcuenca
--   (definición del código base). Sumar sin dividir haría que una subcuenca con
--   4 estaciones "lloviera" el doble que una con 2.
-- · Gold publica solo días ya transcurridos: un día futuro no puede tener lluvia
--   acumulada. Las 12 lecturas de 2027 siguen en Silver para el Laboratorio 2.
-- · Las estaciones fuera de la cuenca (EST-038, EST-040) y la inexistente
--   (EST-099) no encuentran subcuenca y no entran al cálculo.
-- (Sin punto y coma en los comentarios: el script se divide por sentencias.)
-- =====================================================================
CREATE TEMP TABLE _fechas_lluvia ON COMMIT DROP AS
SELECT DISTINCT ts::date AS fecha
FROM   silver.lecturas
WHERE  ((CAST(:desde AS date) IS NULL AND _id_ejecucion = :run_id)
    OR  (ts::date BETWEEN CAST(:desde AS date) AND CAST(:hasta AS date)))
  AND  ts::date <= CURRENT_DATE;

DELETE FROM gold.lluvia_subcuenca_diaria
WHERE  fecha IN (SELECT fecha FROM _fechas_lluvia);

INSERT INTO gold.lluvia_subcuenca_diaria
       (fecha, id_subcuenca, nombre, lluvia_acumulada_mm, nivel_max_m, n_estaciones, geom, _id_ejecucion)
SELECT d.fecha, d.id_subcuenca, s.nombre, d.lluvia_acumulada_mm, d.nivel_max_m, d.n_estaciones, s.geom, :run_id
FROM (
    SELECT l.ts::date                                                       AS fecha,
           sc.id_subcuenca,
           ROUND(SUM(l.lluvia_mm) / NULLIF(COUNT(DISTINCT l.estacion_id), 0), 1) AS lluvia_acumulada_mm,
           MAX(l.nivel_m)                                                   AS nivel_max_m,
           COUNT(DISTINCT l.estacion_id)                                    AS n_estaciones
    FROM   silver.lecturas l
    JOIN   silver.estaciones e  ON e.estacion_id = l.estacion_id
    JOIN   silver.subcuencas sc ON ST_Within(e.geom, sc.geom)
    WHERE  l.ts::date IN (SELECT fecha FROM _fechas_lluvia)
    GROUP  BY l.ts::date, sc.id_subcuenca
) d
JOIN silver.subcuencas s USING (id_subcuenca);
