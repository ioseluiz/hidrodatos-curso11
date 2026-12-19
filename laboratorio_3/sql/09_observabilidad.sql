-- =====================================================================
-- Laboratorio No. 3 · Observabilidad: intento de cada tarea, alertas,
-- métricas por ejecución y linaje operativo. Idempotente.
-- =====================================================================

-- 1) Auditoría: número de intento (Airflow reintenta la misma tarea con el mismo run_id)
ALTER TABLE etl_control.auditoria_ejecucion ADD COLUMN IF NOT EXISTS intento INTEGER;

-- 2) Alertas emitidas (falla definitiva de una tarea, umbral superado o SLA vencido)
CREATE TABLE IF NOT EXISTS etl_control.alertas (
    id            BIGSERIAL PRIMARY KEY,
    fecha         TIMESTAMP   NOT NULL DEFAULT now(),
    dag_id        TEXT        NOT NULL,
    run_id        TEXT,
    task_id       TEXT,
    tipo          TEXT        NOT NULL,   -- falla_tarea · umbral · sla_frescura
    metrica       TEXT,                   -- volumen · frescura · duracion · tasa_rechazo · errores_tarea
    severidad     TEXT        NOT NULL,   -- critica · advertencia
    mensaje       TEXT        NOT NULL,
    canal         TEXT        NOT NULL,   -- tabla · teams
    destinatario  TEXT        NOT NULL,
    enviada       BOOLEAN     NOT NULL DEFAULT FALSE   -- TRUE si salió por el canal externo (Teams)
);
CREATE INDEX IF NOT EXISTS alertas_run_idx ON etl_control.alertas (run_id);

-- 3) Métricas de observabilidad por ejecución (una fila por métrica)
CREATE TABLE IF NOT EXISTS etl_control.metricas_ejecucion (
    id          BIGSERIAL PRIMARY KEY,
    run_id      TEXT        NOT NULL,
    metrica     TEXT        NOT NULL,     -- volumen · frescura · duracion · tasa_rechazo · errores_tarea
    detalle     TEXT,                     -- p. ej. la fuente en volumen
    valor       NUMERIC,
    unidad      TEXT,
    umbral      TEXT,
    estado      TEXT        NOT NULL,     -- ok · advertencia · critica · sin_dato
    calculada   TIMESTAMP   NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS metricas_run_idx ON etl_control.metricas_ejecucion (run_id);

-- 4) Linaje operativo: qué leyó y qué escribió cada tarea en cada ejecución
CREATE TABLE IF NOT EXISTS etl_control.linaje (
    id        BIGSERIAL PRIMARY KEY,
    run_id    TEXT  NOT NULL,
    task_id   TEXT  NOT NULL,
    entrada   TEXT  NOT NULL,
    salida    TEXT  NOT NULL,
    filas     INTEGER,
    registrado TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS linaje_run_idx ON etl_control.linaje (run_id);

-- 5) Vista: una fila por ejecución del DAG (tabla «Registro de ejecuciones» del cuaderno)
--    Estado: success solo si la última fila (el último intento) de cada tarea es success y las marcas
--    de agua se movieron; si alguna tarea falló definitivamente, failed, aunque las demás fuentes
--    hayan llegado a Gold (continuación controlada).
DROP VIEW IF EXISTS etl_control.registro_ejecuciones;
CREATE VIEW etl_control.registro_ejecuciones AS
WITH aud AS (
    SELECT * FROM etl_control.auditoria_ejecucion
    WHERE dag_id = 'hidrodatos_diario'
      AND run_id ~ '^[a-z_]+__\d{4}-\d{2}-\d{2}T'     -- solo ejecuciones de Airflow (no las manual__AAAAMMDDT… de los labs 1 y 2)
), ultimo AS (                                            -- el último intento de cada tarea
    SELECT DISTINCT ON (run_id, task_id) run_id, task_id, estado
    FROM aud ORDER BY run_id, task_id, inicio DESC, id DESC
)
SELECT a.run_id,
       MIN(a.inicio)                                                        AS inicio,
       ROUND(EXTRACT(EPOCH FROM MAX(a.fin) - MIN(a.inicio))::numeric, 1)    AS duracion_s,
       SUM(a.filas_leidas)     FILTER (WHERE a.task_id LIKE 'extraer_%' AND a.estado = 'success')    AS leidas,
       SUM(a.filas_escritas)   FILTER (WHERE a.task_id = 'cargar_silver' AND a.estado = 'success')   AS escritas_silver,
       SUM(a.filas_rechazadas) FILTER (WHERE a.task_id = 'validar_calidad' AND a.estado = 'success') AS rechazadas,
       COUNT(*) FILTER (WHERE a.estado = 'failed')                          AS intentos_fallidos,
       (SELECT string_agg(u.task_id, ', ' ORDER BY u.task_id) FROM ultimo u
         WHERE u.run_id = a.run_id AND u.estado = 'failed')                 AS tareas_fallidas,
       CASE WHEN EXISTS (SELECT 1 FROM ultimo u WHERE u.run_id = a.run_id AND u.estado = 'failed') THEN 'failed'
            WHEN bool_or(a.task_id = 'actualizar_marcas' AND a.estado = 'success') THEN 'success'
            ELSE 'failed' END                                               AS estado
FROM aud a
GROUP BY a.run_id;
