# Laboratorio No. 3 · Respuestas del cuaderno de trabajo

Tablas de las páginas 18 a 22 del cuaderno, resueltas con los resultados de `laboratorio_3.ipynb` (ejecutado el 19/12/2026 contra Airflow 3.4.1 local). Las cifras salen de `etl_control.auditoria_ejecucion`, `etl_control.registro_ejecuciones`, `etl_control.metricas_ejecucion`, `etl_control.alertas` y `etl_control.linaje`.

| Sección del cuaderno | Página | Estado |
|---|---|---|
| 1. Pasos del laboratorio y ajustes respecto al DAG de referencia | 18 | ✅ |
| 2. Código del DAG, estructura de auditoría y registro de ejecuciones | 19 | ✅ |
| 3. Métricas de observabilidad y alertas | 20 | ✅ |
| 4. Simulación de fallas | 20 | ✅ |
| 5. Linaje operativo de `gold.lluvia_subcuenca_diaria` | 20 | ✅ |
| 6. Runbook del pipeline | 21 | ✅ (resumen; completo en `runbook.md`) |
| 7. Reflexión y hallazgos | 21 | ✅ |
| 8. Bitácora técnica | 22 | ✅ (en `bitacora_tecnica.md`) |

---

## 1. Pasos del laboratorio (página 18)

| Paso | Qué pide el cuaderno | Dónde está resuelto |
|---|---|---|
| 1 | Convertir las funciones de los labs 1 y 2 en tareas del DAG de la Actividad 3.1 | `hidrodatos/tareas.py`: una función por tarea, que reutiliza `extraccion`, `bronze`, `calidad`, `cuarentena`, `geo`, `silver`, `reporte` y `gold` |
| 2 | Programación diaria, dependencias, reintentos con espera exponencial y alerta ante fallas | `dags/hidrodatos_diario.py`: `0 5 * * *` (Panamá), tabla `DISENO`, `retry_exponential_backoff=2.0` en la API, `on_failure_callback=alerta_falla`, `DeadlineAlert` para el SLA |
| 3 | Auditoría de cada tarea en `etl_control.auditoria_ejecucion` | Una fila por **intento** (columna nueva `intento`), con el `run_id` de Airflow |
| 4 | Linaje de la fuente a un indicador Gold | `etl_control.linaje` (cada tarea registra entrada → salida → filas) y la sección 5 |
| 5 | Métricas con umbrales y alertas | Tarea `monitorear` + `hidrodatos/observabilidad.py`; sección 3 |
| 6 | Simular cuatro fallas | Notebook, Paso 6; sección 4 |
| 7 | Runbook y bitácora | `runbook.md` y `bitacora_tecnica.md` |

### Ajustes del equipo respecto al DAG de referencia

El DAG de referencia del cuaderno tiene 7 tareas en cadena (`extraer_ordenes`, `extraer_api`, `extraer_geo` → `validar_calidad` → `cargar_silver` → `construir_gold` → `reporte_calidad`), 3 reintentos con espera exponencial para todas y detiene todo si una tarea falla. Los ajustes:

1. **Una extracción por fuente, en paralelo:** se agrega `extraer_activos` (F2), que el DAG de referencia no tiene. Las cuatro escriben en tablas Bronze distintas, así que no dependen entre sí.
2. **Validación por fuente:** `validar_calidad` valida solo F3 (lo que hace el Laboratorio 2) y se agrega `validar_geo` para F4 y F5. Cada validación depende solo de su extracción, no de todas.
3. **Continuación controlada en Silver:** `cargar_silver` usa `trigger_rule="all_done"` y omite las tablas cuya fuente falló. Una API caída no impide publicar órdenes y activos (el cuaderno pide que «las tareas posteriores no se ejecuten»; se mantiene para la fuente caída, no para las demás).
4. **Reporte antes de Gold:** en el código del Laboratorio 2 el reporte **decide** si Gold se publica, así que va antes de `construir_gold`. Si decide «Retener el lote», falla y Gold no se toca.
5. **`actualizar_marcas` explícita:** la marca de agua solo avanza al final y solo para las fuentes que llegaron bien. Si algo falla antes, la próxima ejecución vuelve a leer el mismo periodo.
6. **`monitorear` al final (nueva):** corre siempre (`all_done`), calcula las métricas y emite las alertas por umbral.
7. **Reintentos por tarea, no iguales para todas:** 4 con espera exponencial (×2, tope 10 min) solo en la API; de 1 a 3 con espera constante en el resto. Un error de datos (esquema cambiado, lote retenido) **no** se reintenta.
8. **Tiempo máximo por tarea** (de 2 a 20 min) y `dagrun_timeout` de 2 h; `max_active_runs=1`.
9. **Airflow 3 en lugar de 2.x:** `retry_exponential_backoff=True` ya no activa la espera exponencial (vale multiplicador 1); se usa `2.0`. Los SLA de Airflow 2 se reemplazan por `DeadlineAlert`.

![DAG hidrodatos_diario](evidencias/dag_hidrodatos_diario.png)

---

## 2. Código del DAG y auditoría (página 19)

El código de apoyo del cuaderno es de Airflow 2.x e importa todo desde `etl_hidrodatos`. El DAG entregado (`dags/hidrodatos_diario.py`) es para Airflow 3 y cada tarea ejecuta su función con el Python del proyecto (Airflow y el proyecto usan versiones distintas de SQLAlchemy). Las equivalencias:

| Código de apoyo (Airflow 2) | DAG entregado (Airflow 3) |
|---|---|
| `from airflow import DAG` | `from airflow.sdk import DAG` |
| `from airflow.operators.python import PythonOperator` | `from airflow.providers.standard.operators.python import PythonOperator` |
| `"retries": 3, "retry_delay": 5 min, "retry_exponential_backoff": True` | Por tarea, desde `DISENO`; la API con `retry_exponential_backoff=2.0` y `max_retry_delay=10 min` |
| `"on_failure_callback": alerta_falla` (imprime) | `alerta_falla` registra la alerta en tabla, archivo y, si se configura, Teams |
| `start_date=datetime(2026, 11, 1)` | `pendulum.datetime(2026, 11, 1, tz="America/Panama")` |
| — | `max_active_runs=1`, `dagrun_timeout=2 h`, `deadline=DeadlineAlert(...)` |

### Estructura de la tabla de auditoría

| Campo | Tipo | Ejemplo (ejecución incremental) |
|---|---|---|
| run_id · dag_id · task_id | texto | manual__2026-12-19T15:29:19.525800+00:00 · hidrodatos_diario · cargar_silver |
| inicio · fin | timestamp | 2026-12-19 10:29:26 · 10:29:26 |
| filas_leidas · filas_escritas · filas_rechazadas | entero | 1 659 · 1 587 · 0 |
| estado · mensaje_error | texto | success · — |
| **intento** *(nuevo)* | entero | 1 (en la falla 1, `extraer_lecturas` tiene las filas 1 a 5, cada una con su error) |

### Registro de ejecuciones

Vista `etl_control.registro_ejecuciones` (una fila por ejecución del DAG). *Leídas* = filas de las extracciones; *Escritas* = filas insertadas o actualizadas en Silver; *Rechazadas* = lecturas de F3 enviadas a cuarentena. Las seis filas del cuaderno son las seis ejecuciones de la tabla siguiente sin recuperaciones; las recuperaciones se listan después.

| Ejecución | Fecha / hora inicio | Duración | Leídas | Escritas | Rechazadas | Estado |
|---|---|---|---|---|---|---|
| 1 · Carga inicial | 19/12/2026 10:28:56 | 13,9 s | 117 492 | 116 702 | 480 | success |
| 2 · Incremental (script 03) | 19/12/2026 10:29:21 | 11,0 s | 1 659 | 1 587 | 12 | success |
| 3 · Falla 1, API caída | 19/12/2026 10:29:39 | 184,8 s | 1 612 | 1 552 | — | failed (`extraer_lecturas`, 5 intentos) |
| 4 · Falla 2, esquema de F2 cambiado | 19/12/2026 10:33:11 | 10,5 s | 64 | 52 | 12 | failed (`extraer_activos`, 1 intento) |
| 5 · Falla 3, 30 % de negativas | 19/12/2026 10:33:46 | 8,9 s | 5 483 | 1 552 | 1 167 | failed (`reporte_calidad`: lote retenido) |
| 6 · Falla 4, SLA vencido | 19/12/2026 10:34:35 | 10,7 s | 1 624 | 1 552 | 12 | success (datos correctos, pero tarde) |

Recuperaciones (ejecución normal después de cada falla): 10:32:53 · 10,5 s · success; 10:33:28 · 11,3 s · success; 10:34:12 · 10,5 s · 5 483 leídas, 39 rechazadas · success; 10:34:57 · 9,9 s · success.

Notas:
- **Carga inicial:** 61 918 órdenes + 53 962 lecturas + 1 560 activos + 52 objetos geoespaciales = 117 492. 480 lecturas van a cuarentena por las reglas críticas del Laboratorio 2.
- **Incremental:** `extraer_ordenes` lee solo las 35 órdenes que cambió el script 03 (10 nuevas + 25 cerradas). Las 12 lecturas de F3 son las 12 con fecha de 2027 que la API devuelve siempre y que la validación rechaza (ya estaban pendientes en cuarentena).
- **Duración de la falla 1:** 3 minutos con las esperas al 5 % (escala de demostración). Con los tiempos reales, el peor caso es de unos 82 minutos; por eso `dagrun_timeout` es de 2 h.

---

## 3. Métricas de observabilidad y alertas (página 20)

Las calcula la tarea `monitorear` en cada ejecución y las guarda en `etl_control.metricas_ejecucion`. Cada métrica en advertencia o crítica genera una fila en `etl_control.alertas`.

| Métrica | Cómo se mide | Umbral / SLA | Alerta: canal y destinatario |
|---|---|---|---|
| Frescura | Hora en que `construir_gold` terminó bien frente a la fecha lógica + 1 h. Además, la `DeadlineAlert` del DAG la vigila desde el planificador | Datos del día en Gold **antes de las 06:00** (ejecución de las 05:00 + 1 h). Después del límite, o Gold sin actualizar en la ejecución = crítica | Tabla `etl_control.alertas` + `alertas.log` + Teams (`ALERTA_WEBHOOK_URL`) al responsable del pipeline (`ALERTA_DESTINATARIO`). Aviso inmediato al vencer el plazo, aunque la ejecución siga corriendo |
| Volumen | Filas leídas por cada extracción frente a la mediana de las 5 ejecuciones exitosas anteriores | Cargas completas (F2, F4+F5): 0 filas = crítica; ±20 % = advertencia. Incrementales (F1, F3): ±50 % **y** ≥ 100 filas de diferencia = advertencia (con ≥ 3 ejecuciones previas) | Mismo canal; advertencia al operador de turno |
| Duración | Minutos desde la primera tarea hasta `monitorear` | > 30 min advertencia · > 60 min crítica (hoy tarda 10–15 s; el peor caso de reintentos es ~82 min) | Mismo canal; la crítica al responsable, porque pone en riesgo el SLA |
| Tasa de rechazo | Lecturas de F3 enviadas **por primera vez** a cuarentena ÷ (válidas + rechazos nuevos). Los re-recibidos que ya estaban pendientes no cuentan | > 2 % advertencia (contrato de datos: 98 % de validez) · > 5 % crítica | Mismo canal; responsable del pipeline y productor de F3 |
| Errores de tarea | Intentos fallidos de la ejecución y tareas que fallaron definitivamente | Algún reintento = advertencia · alguna falla definitiva = crítica | La falla definitiva avisa en el acto con `on_failure_callback` (alerta `falla_tarea`); la métrica no la repite. Los reintentos que se recuperaron avisan como advertencia |

Estado de cada métrica en las 10 ejecuciones del notebook (`ok`, `advertencia`, `critica`, `sin_dato`):

| Ejecución | Frescura | Volumen | Duración | Tasa de rechazo | Errores de tarea |
|---|---|---|---|---|---|
| 1 · Carga inicial | ok | ok | ok | ok | ok |
| 2 · Incremental | ok | ok | ok | ok | ok |
| Falla 1 · API caída | ok | F3 sin dato | ok | sin dato | **crítica** |
| Recuperación 1 | ok | ok | ok | ok | ok |
| Falla 2 · esquema CSV | ok | F2 sin dato | ok | ok | **crítica** |
| Recuperación 2 | ok | ok | ok | ok | ok |
| Falla 3 · negativas | **crítica** | F3 advertencia | ok | **crítica** | **crítica** |
| Recuperación 3 | ok | F3 advertencia | ok | ok | ok |
| Falla 4 · SLA | **crítica** | ok | ok | ok | ok |
| Recuperación 4 | ok | ok | ok | ok | ok |

La advertencia de volumen de F3 en la falla 3 y en su recuperación es correcta: se retrocedió la marca un día, así que se leyeron 3 871 lecturas frente a una mediana de 12.

---

## 4. Simulación de fallas (página 20)

Las fallas se provocan con `airflow dags trigger hidrodatos_diario --conf '{"simular": "..."}'` (o el botón *Trigger DAG w/ config*), sin modificar los datos ni los scripts del curso. *Tiempo de recuperación* = desde la primera alerta hasta que la siguiente ejecución normal terminó bien. En el laboratorio la recuperación se lanza enseguida; en operación, depende de cuándo se resuelve la causa (que vuelva la API, que llegue el archivo correcto).

| Falla simulada | Cómo se provoca | Comportamiento esperado | ¿Se detectó? ¿Cómo? | Tiempo de recuperación |
|---|---|---|---|---|
| 1. API no disponible | `{"simular": "api_caida"}`: `extraer_lecturas` llama a `http://localhost:8999`, donde no hay nada escuchando | 4 reintentos con espera exponencial (5 intentos; cada uno prueba 3 veces la petición) y falla definitiva con alerta. `validar_calidad` queda `upstream_failed`; F1, F2, F4 y F5 sí llegan a Gold. La marca de F3 no se mueve | **Sí.** 5 filas `failed` en la auditoría con «La API no respondió después de 3 intentos (ConnectionError)»; alerta `falla_tarea` crítica a las 10:32:34 por `on_failure_callback`; métrica `errores_tarea` crítica; la ejecución queda `failed` | 0,5 min (la ejecución siguiente leyó desde la misma marca y trajo las lecturas pendientes). Detección: 3 min con esperas de demostración; con tiempos reales, hasta ~82 min |
| 2. Cambio de esquema en el CSV (columna renombrada) | `{"simular": "esquema_csv"}`: `extraer_activos` lee `activos_catalogo_v2_esquema_cambiado.csv` del curso (`id_activo` → `codigo_activo`, `tipo` → `tipo_activo`) | La tarea compara las columnas con el contrato de F2 **antes** de Bronze; falla en el primer intento, **sin reintentos** (error de datos), y alerta. Bronze y Silver conservan el catálogo anterior; las demás fuentes siguen | **Sí.** `ErrorDeDatos: Cambio de esquema en F2 … faltan las columnas ['id_activo', 'tipo']` en el intento 1; alerta `falla_tarea` a las 10:33:11; `bronze.activos_catalogo` sigue con 1 560 filas | 0,5 min (ejecución con el archivo del contrato) |
| 3. Lote con 30 % de lecturas negativas | Segunda copia de la API del curso en modo `negativos` (puerto 8001) y `{"simular": "lecturas_negativas"}`; antes se retrocede un día la marca de F3 para que el lote tenga datos | `validar_calidad` manda las negativas a cuarentena; `reporte_calidad` ve la validez de rangos en rojo y **retiene el lote** (sin reintentos); Gold y las marcas no se tocan; `monitorear` alerta por la tasa de rechazo | **Sí.** 1 167 rechazadas de 3 871; reporte «Retener el lote: Rojo en Validez de rangos 70,55 % (umbral ≥ 99 %)» y alerta `falla_tarea` a las 10:33:56; alerta `umbral` `tasa_rechazo` crítica (29,69 %); Gold idéntico antes y después (168 filas, 5 449,2 mm) | 0,4 min (la API normal reenvió ese día: 39 rechazos, lote publicado y marca de F3 de vuelta en 2026-10-31 23:45) |
| 4. Ejecución que supera el SLA de frescura | Ejecución con fecha lógica 3 h atrás (07:34), como si el planificador hubiera estado caído a la hora programada; su límite (08:34) ya pasó | La `DeadlineAlert` la evalúa el planificador y avisa al vencer el plazo, aunque la ejecución siga corriendo. Al final, `monitorear` marca la frescura en crítica sin repetir la alerta. Los datos llegan completos, pero tarde | **Sí.** Alerta `sla_frescura` a las 10:34:35, dos segundos después de lanzar la ejecución («la ejecución no terminó antes del límite del SLA (2026-12-19 08:34)»); métrica `frescura` crítica con 120 min de retraso | 0,5 min (la siguiente ejecución a tiempo dejó Gold con 60 min de margen; en operación, la de las 05:00 del día siguiente) |

---

## 5. Linaje operativo de gold.lluvia_subcuenca_diaria (página 20)

| FUENTE | BRONZE | SILVER | GOLD |
|---|---|---|---|
| F3 · API `/lecturas` (JSON paginado) — tarea `extraer_lecturas` | `bronze.lecturas_api` — `validar_calidad` envía los rechazos a `quarantine.lecturas_rechazadas` | `silver.lecturas` — `cargar_silver` excluye lo que está en cuarentena y hace UPSERT | `gold.lluvia_subcuenca_diaria` — `construir_gold` suma la lluvia diaria de las estaciones de cada subcuenca |
| F4 · `estaciones.gpkg` (EPSG:32617) — tarea `extraer_geo` | `bronze.estaciones` — `validar_geo` registra hallazgos en `quarantine.geometrias_observadas` | `silver.estaciones` (en EPSG:32617, su sistema original) | Une cada estación con su subcuenca con `ST_Within` |
| F5 · `subcuencas.shp` (EPSG:4326) — tarea `extraer_geo` | `bronze.subcuencas` | `silver.subcuencas` (reproyectada a EPSG:32617; SC-07 corregida con `ST_MakeValid`) | Agrupa por subcuenca y día |

![Linaje de gold.lluvia_subcuenca_diaria](evidencias/linaje_lluvia_subcuenca.png)

El mismo linaje se reconstruye desde `etl_control.linaje` con una consulta recursiva que parte del producto Gold (notebook, Paso 4):

| Nivel | Tarea | Entrada | Salida |
|---|---|---|---|
| 1 | construir_gold | silver.lecturas, silver.estaciones, silver.subcuencas | gold.lluvia_subcuenca_diaria |
| 2 | cargar_silver | bronze.lecturas_api / bronze.estaciones / bronze.subcuencas | silver.lecturas / silver.estaciones / silver.subcuencas |
| 3 | extraer_lecturas | F3 · API http://localhost:8000/lecturas | bronze.lecturas_api |
| 3 | extraer_geo | F4 · estaciones.gpkg (GeoPackage · EPSG:32617) / F5 · subcuencas.shp (shapefile · EPSG:4326) | bronze.estaciones / bronze.subcuencas |

---

## 6. Runbook del pipeline (página 21)

Resumen para la tabla del cuaderno; el manual completo está en [`runbook.md`](runbook.md).

| Sección | Contenido del equipo |
|---|---|
| Propósito y productos que genera | Integra F1 a F5 en Bronze → Silver → Gold con validación de calidad y cuarentena. Productos: `gold.disponibilidad_activos_diaria`, `gold.lluvia_subcuenca_diaria` y el reporte de calidad del lote (`etl_control.reporte_calidad`, `etl_control.decision_lote`). Usuarios: Mantenimiento, Hidrología y el equipo de datos |
| Programación y dependencias | DAG `hidrodatos_diario`, diario 05:00 Panamá, `catchup=False`, una ejecución a la vez. 4 extracciones en paralelo → validaciones → Silver → reporte → Gold → marcas → monitorear. Depende de PostgreSQL `hidrodatos`, la API de F3 (puerto 8000), la carpeta de archivos F2/F4/F5 y el venv del proyecto. SLA: Gold antes de las 06:00 |
| Cómo ejecutar manualmente o reprocesar una fecha | Manual: `airflow dags trigger hidrodatos_diario` · Reprocesar una fecha: si cambió el origen, retroceder la marca en `etl_control.watermark` a justo antes de la fecha y lanzar una ejecución; si solo hay que recalcular Gold, `gold.construir_gold(run_id, desde=fecha, hasta=fecha)` · `airflow backfill` no sirve: el pipeline lee por marca de agua, no por fecha lógica · Reintentar una tarea: `airflow tasks clear hidrodatos_diario -t extraer_lecturas -s 2026-11-20 -e 2026-11-20 -d -y` |
| Fallas frecuentes y cómo resolverlas | API caída: comprobar `/salud` y relanzar cuando vuelva (la marca no se movió). Esquema de F2 cambiado: no reintentar; pedir el archivo del contrato o actualizar el contrato. Lote retenido por tasa de rechazo: revisar `quarantine.resumen_rechazos` y avisar al productor. Gold sin datos del día: revisar si el planificador estuvo apagado o qué tarea falló |
| Dónde consultar logs, auditoría y reporte de calidad | Logs: interfaz de Airflow → ejecución → tarea → *Logs*. Auditoría: `etl_control.auditoria_ejecucion` y `etl_control.registro_ejecuciones`. Métricas y alertas: `etl_control.metricas_ejecucion`, `etl_control.alertas`, `laboratorio_3/alertas.log`. Linaje: `etl_control.linaje`. Reporte: `etl_control.reporte_calidad` y `etl_control.decision_lote` |
| Contactos y escalamiento | Nivel 1: operador de turno (destinatario de las alertas), ante la falla de una tarea. Nivel 2: responsable del pipeline, si Gold no estará antes de las 06:00. Productores: telemetría (F3) y Mantenimiento (F2), ante cambios de esquema o datos anómalos |

---

## 7. Reflexión y hallazgos (página 21)

**¿Qué ventajas encontró al orquestar el pipeline con un DAG?**

- **Cada tarea falla y se reintenta sola.** En el Laboratorio 2, si la API fallaba, el orquestador registraba el error y seguía, pero no había forma de volver a intentar solo esa parte. Con el DAG, `extraer_lecturas` se reintentó cuatro veces con esperas crecientes mientras las demás fuentes ya habían terminado.
- **El grafo hace explícito lo que antes estaba implícito en el orden del código.** Al escribir las dependencias se vio que las cuatro extracciones no dependen entre sí (ahora corren en paralelo) y que cada validación solo depende de su fuente. También obligó a decidir qué pasa con lo que viene después de una falla: `all_done` en Silver permite publicar las fuentes que llegaron bien.
- **Distinguir errores transitorios de errores de datos ahorra tiempo y ruido.** Reintentar un CSV con otro esquema da siempre el mismo error; marcarlo como error de datos (falla sin reintentos) avisa en el primer intento en lugar de después de varios minutos.
- **La programación, el historial y los logs vienen incluidos.** La ejecución diaria a las 05:00, el historial de cada intento y la salida de cada tarea están en la interfaz sin escribir código para ello, y `catchup=False` con `max_active_runs=1` evita ejecuciones atrasadas o simultáneas que leerían la misma marca de agua.
- **El monitoreo puede ser parte del propio DAG.** La tarea `monitorear` corre siempre, también cuando algo falló, que es justo cuando más interesa medir.

**¿Qué aspecto del monitoreo considera más crítico para su organización y por qué?**

La **frescura**, vigilada desde fuera de la ejecución. Los usuarios de Gold (Hidrología, para operar los embalses, y Mantenimiento) toman decisiones a primera hora con los datos del día: un dato tarde se usa como si fuera de hoy, y eso es peor que un error visible. Además, es la única métrica que no puede depender de que el pipeline termine: si el planificador está caído o una tarea se cuelga, una métrica calculada al final nunca llega a emitirse. Por eso el SLA quedó en la `DeadlineAlert`, que la evalúa el planificador y avisó en la falla 4 dos segundos después de lanzar la ejecución tardía.

Le sigue de cerca la **tasa de rechazo**: en la falla 3, el pipeline técnicamente funcionó (todas las extracciones terminaron bien), pero el 30 % de las lecturas era imposible. Sin esa métrica y sin el umbral del reporte, Gold habría publicado lluvias negativas sin que ninguna tarea fallara.

**Hallazgos del laboratorio:**

1. En Airflow 3, `retry_exponential_backoff=True` no activa la espera exponencial (el código de apoyo del cuaderno es de Airflow 2): hay que usar un multiplicador, `2.0`.
2. Airflow decide el estado de la ejecución por sus últimas tareas: con una tarea final `all_done`, una ejecución con una fuente caída quedaba en `success`. Se resolvió haciendo que `monitorear` falle a propósito cuando hubo fallas definitivas.
3. Las *Deadline Alerts* de Airflow 3 no se crean en ejecuciones manuales sin fecha lógica; la métrica de frescura de `monitorear` cubre ese caso usando la hora en que se pidió la ejecución.
4. Las métricas de volumen necesitan un piso absoluto en fuentes incrementales: un día sin cambios en F1 (0 órdenes frente a una mediana de 35) es normal, y alertarlo genera ruido.
5. Retroceder la marca de agua es la forma segura de reprocesar: tras la falla 3, la ejecución normal volvió a pedir el mismo día y la marca regresó sola a su valor.

---

## 8. Bitácora técnica (página 22)

Está en [`bitacora_tecnica.md`](bitacora_tecnica.md): 21 entradas de las sesiones 1 a 3 (ejecuciones, incidentes, cambios y decisiones).
