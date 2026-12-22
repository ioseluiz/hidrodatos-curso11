# Bitácora técnica · Pipeline HidroDatos

> Registro de ejecuciones, incidentes, cambios y decisiones de las sesiones 1 a 3 (tabla de la página 22 del cuaderno). Las fechas son las del trabajo en el repositorio (diciembre de 2026). Tipos: **Ejecución · Incidente · Cambio · Decisión**.

| Fecha | Sesión | Tipo | Descripción | Acción · responsable |
|---|---|---|---|---|
| 12/12 | 1 | Ejecución | Perfilado de las cinco fuentes (Actividad 1.3): volumen, nulos, duplicados, rangos y CRS. | Hallazgos documentados en `actividad_1.3/` · J. L. Muñoz |
| 12/12 | 1 | Decisión | F4 llega en EPSG:32617 y F5 en EPSG:4326: se homologa todo a EPSG:32617 en Silver. | Transformación en `sql/04e_silver_subcuencas.sql` (F5); `sql/04d_silver_estaciones.sql` la garantiza en F4 · J. L. Muñoz |
| 15/12 | 1 | Decisión | F2 se carga completa (reemplazo) en cada ejecución: no tiene marca de tiempo de cambio. | `bronze.cargar_bronze` en modo reemplazo para F2, F4 y F5 · J. L. Muñoz |
| 15/12 | 1 | Decisión | F1 y F3 se cargan por marca de agua (`updated_at` y `ts`) con UPSERT en Silver, para que repetir una ejecución no duplique datos. | `etl_control.watermark` y `ON CONFLICT` en Silver · J. L. Muñoz |
| 15/12 | 1 | Cambio | El pipeline se reestructura en el paquete `hidrodatos` (un módulo por responsabilidad). | Laboratorio 1 · J. L. Muñoz |
| 16/12 | 1 | Ejecución | Prueba de idempotencia: el script 03 inserta 10 órdenes y cierra 25; la segunda ejecución lee solo esas 35 y las huellas MD5 de Silver no cambian al repetirla. | Laboratorio 1, Paso 8 · J. L. Muñoz |
| 16/12 | 1 | Incidente | El script 03 deja la fuente F1 modificada y el 04 no la restaura: cada ejecución completa del notebook sumaba 10 órdenes. | `entorno.restaurar_fuente_f1()` recarga F1 como la entrega el curso · J. L. Muñoz |
| 16/12 | 2 | Decisión | Matriz de reglas con severidad: las críticas mandan a cuarentena, las advertencias solo se registran. | `hidrodatos/reglas.py` · J. L. Muñoz |
| 16/12 | 2 | Cambio | Validación de F3 con Pandera y zona de cuarentena por `_hash_registro` (un registro rechazado no bloquea su versión corregida). | `calidad.py`, `cuarentena.py`, `sql/06` · J. L. Muñoz |
| 16/12 | 2 | Incidente | Validaciones geoespaciales: SC-07 con autointersección (invade SC-08 y SC-11), EST-040 en (0, 0) y EST-038 fuera de la cuenca. | SC-07 se corrige en Silver (`ST_MakeValid`); el resto queda en `quarantine.geometrias_observadas` con aviso al productor · J. L. Muñoz |
| 17/12 | 2 | Decisión | Reporte de calidad por dimensión con semáforo y decisión sobre el lote (publicar, publicar con advertencia o retener). Un lote en rojo no llega a Gold. | `hidrodatos/reporte.py`, `sql/08` · J. L. Muñoz |
| 18/12 | 2 | Cambio | Base de datos en PostgreSQL 17 local (puerto 5434, usuario `hidro` con contraseña obligatoria) en lugar de Docker. | README, Pasos 1 a 5 · J. L. Muñoz |
| 18/12 | 2 | Cambio | Proyecto QGIS con los mapas de las capas F4, F5 y los hallazgos geoespaciales. | `qgis/` · J. L. Muñoz |
| 19/12 | 3 | Decisión | Actividad 3.1: el pipeline se descompone en 10 tareas, con reintentos y tiempo máximo por tarea; espera exponencial solo para la API. | `actividad_3.1/` (fuera de Git) · J. L. Muñoz |
| 19/12 | 3 | Incidente | En Airflow 3, `retry_exponential_backoff=True` equivale a multiplicador 1 (sin espera exponencial); el código de apoyo del curso es de Airflow 2. | Se usa `retry_exponential_backoff=2.0` · J. L. Muñoz |
| 19/12 | 3 | Decisión | Airflow 3.4 (SQLAlchemy 2.0) y el proyecto (SQLAlchemy 2.1) no comparten entorno: cada tarea ejecuta `python -m hidrodatos.tareas` con el venv del proyecto. Código de salida 3 = error de datos, sin reintentos. | `dags/hidrodatos_diario.py`, `hidrodatos/tareas.py` · J. L. Muñoz |
| 19/12 | 3 | Cambio | Auditoría por intento (columna `intento`), tablas `alertas`, `metricas_ejecucion` y `linaje`, y vista `registro_ejecuciones`. | `sql/09_observabilidad.sql` · J. L. Muñoz |
| 19/12 | 3 | Cambio | Nueva tarea `monitorear` (all_done) con cinco métricas y umbrales; SLA de frescura con `DeadlineAlert` (fecha lógica + 1 h). | `hidrodatos/observabilidad.py` · J. L. Muñoz |
| 19/12 | 3 | Incidente | Una ejecución con la API caída quedaba en `success` porque Airflow decide el estado por la última tarea (`monitorear`, que terminó bien). | `monitorear` falla a propósito si hubo fallas definitivas (sin repetir la alerta) · J. L. Muñoz |
| 19/12 | 3 | Ejecución | Simulación de cuatro fallas (API caída, esquema de F2 cambiado, 30 % de lecturas negativas, SLA vencido): las cuatro se detectan, alertan y recuperan. | `laboratorio_3.ipynb`, Paso 6 · J. L. Muñoz |
| 19/12 | 3 | Decisión | Las esperas entre reintentos se pueden escalar con la Variable `hidrodatos_escala_reintentos` (solo para demostraciones; en operación vale 1). | `dags/hidrodatos_diario.py` · J. L. Muñoz |
