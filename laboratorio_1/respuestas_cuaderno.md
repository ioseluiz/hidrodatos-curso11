# Laboratorio No. 1 · Respuestas para el cuaderno de trabajo

Tablas del cuaderno (páginas 9 a 11), en el mismo orden y formato, para copiarlas directamente.
Cada valor sale de la ejecución real de `laboratorio_1.ipynb`; la columna **Respaldo** indica dónde verlo.

**Estado:** ✅ lleno con resultados reales · 📝 definido por diseño, falta verificarlo · ⏳ pendiente (paso en que se llena)

| Sección | Página | Estado |
|---|---|---|
| 1. Diagrama de flujo del pipeline del equipo | 9 | Fuentes ✅ · Bronze ✅ · Silver ✅ · Gold ✅ |
| 2. Mapeo de transformaciones por capa | 10 | Bronze ✅ · Silver ✅ · Gold ✅ |
| 3. Prueba de idempotencia | 11 | ✅ |
| 4. Simulación de errores | 11 | ✅ |
| 5. Reflexión y hallazgos | 11 | ✅ |

---

## 1. Diagrama de flujo del pipeline del equipo (página 9)

> *Complete debajo de cada bloque: objetos, transformaciones principales y patrón de carga.*

| FUENTES | BRONZE | SILVER | GOLD |
|---|---|---|---|
| **F1** `mant.ordenes_trabajo` (PostgreSQL) · incremental por `updated_at` · 61 918 órdenes en la carga inicial | `bronze.ordenes_trabajo` · append · 61 918 filas · sin transformar + 4 columnas técnicas | `silver.ordenes_trabajo` · UPSERT `id_orden` · estado 10 → 3 · 61 918 | → `gold.disponibilidad_activos_diaria` · fecha × activo · abiertas, cerradas, horas fuera de servicio · 34 231 filas = 61 918 órdenes |
| **F2** `activos_catalogo.csv` · carga completa · 1 560 filas | `bronze.activos_catalogo` · replace · 1 560 filas · conserva 45 duplicados exactos | `silver.activos` · TRUNCATE + INSERT · dedup 1 560 → 1 500 · tipo 22 → 8 | → `gold.disponibilidad_activos_diaria` · aporta `tipo_activo` y la estación del activo (`LEFT JOIN`) |
| **F3** API REST `/lecturas?desde=` · incremental, 6 páginas · 53 962 lecturas | `bronze.lecturas_api` · append · 53 962 filas · todo como TEXT (coma decimal y 2 formatos de ts) · 250 duplicados exactos | `silver.lecturas` · UPSERT `(estacion_id, ts)` · ts ISO 8601 · coma → punto · 53 712 (−250 duplicados) | → `gold.lluvia_subcuenca_diaria` · fecha × subcuenca · lluvia promedio por estación, nivel máx., n_estaciones · 168 filas |
| **F4** `estaciones.gpkg` (EPSG:32617) · carga completa · 40 puntos | `bronze.estaciones` · replace · 40 puntos · SRID original 32617 | `silver.estaciones` · TRUNCATE + INSERT · activa → BOOLEAN · EPSG:32617 | → ambos productos · unión espacial `ST_Within` estación–subcuenca (38 estaciones dentro) |
| **F5** `subcuencas.shp` (EPSG:4326) · carga completa · 12 polígonos | `bronze.subcuencas` · replace · 12 polígonos · SRID original 4326 · SC-07 inválida se conserva | `silver.subcuencas` · `ST_MakeValid` · 4326 → 32617 · MultiPolygon · `id_subcuenca` · `area_km2` | → ambos productos · `id_subcuenca` y geometría MultiPolygon 32617 en `lluvia_subcuenca_diaria` |

**Columnas técnicas en Bronze:** `_fuente` · `_fecha_ingesta` · `_id_ejecucion` · `_hash_registro` (SHA-256 del contenido)

**Estrategia de carga en Gold:** reemplazo de partición por fecha (DELETE + INSERT de los días tocados por la ejecución, en una transacción).

**Versión gráfica:** `evidencias/Diagrama_Flujo_Laboratorio_1.png` (y `.pdf` tamaño carta) resume esta tabla, el orquestador y los resultados en una página. También está al final del notebook.

**Control:** `etl_control.watermark` con 2 fuentes incrementales (`ordenes_trabajo`, `lecturas_api`), inicializada en `1900-01-01`.

| Respaldo | Notebook |
|---|---|
| Fuentes, patrones y filas | Evidencia 2 · Resumen de la extracción |
| Esquemas y marca de agua | Evidencias 1.1 a 1.3 |
| Tablas Bronze, modos y filas | Paso 3 (tabla de cargas) y Evidencia 3.1 |
| Tablas Silver y transformaciones | 4.2 (carga Bronze → Silver) y Evidencias 4.3 a 4.6 |
| Productos Gold | Paso 5 (tabla de construcción) y Evidencias 5.1 a 5.4 |
| Idempotencia y manejo de errores | Evidencias 6.1 a 6.7, 7.0 a 7.5 y 8.1 a 8.5 |

Versión gráfica: el boceto de la Actividad 1.3 (`../actividad_1.3/evidencias/Boceto_Flujo_HidroDatos.png`) se actualizará al terminar el Paso 5 con lo que realmente se implementó.

---

## 2. Mapeo de transformaciones por capa (página 10)

| Objeto destino | Capa | Fuente(s) | Transformación aplicada | Clave / estrategia de carga |
|---|---|---|---|---|
| *silver.ordenes_trabajo* | *Silver* | *bronze.ordenes_trabajo* | *UPPER(TRIM(estado)); fecha_cierre nula si estado ≠ CERRADA* | *id_orden · UPSERT* |
| bronze.ordenes_trabajo | Bronze | mant.ordenes_trabajo (F1) | Ninguna: dato crudo + `_fuente`, `_fecha_ingesta`, `_id_ejecucion`, `_hash_registro` | Incremental `updated_at > marca` · append por lote (`_id_ejecucion`); un reintento con el mismo `run_id` reemplaza su lote |
| bronze.activos_catalogo | Bronze | activos_catalogo.csv (F2) | Ninguna: todo como texto + columnas técnicas | Completa · replace en una transacción |
| bronze.lecturas_api | Bronze | API `/lecturas?desde=` (F3) | Ninguna: todo como TEXT (conserva `"0,8"` y `dd/mm/aaaa`) + columnas técnicas | Incremental `?desde=marca` · append por lote; un reintento con el mismo `run_id` reemplaza su lote |
| bronze.estaciones | Bronze | estaciones.gpkg (F4) | Ninguna: CRS original EPSG:32617 + columnas técnicas | Completa · replace |
| bronze.subcuencas | Bronze | subcuencas.shp (F5) | Ninguna: CRS original EPSG:4326 + columnas técnicas | Completa · replace |
| silver.ordenes_trabajo | Silver | bronze.ordenes_trabajo | Estado homologado con `etl_control.homologacion` (10 variantes → ABIERTA / EN PROCESO / CERRADA; `UPPER(TRIM)` dejaba 5); `UPPER(TRIM(id_activo))`; `fecha_cierre` nula si no está CERRADA | `id_orden` · UPSERT (`DISTINCT ON` por `updated_at` desc; solo actualiza si no es más viejo) |
| silver.activos | Silver | bronze.activos_catalogo | Dedup 1 560 → 1 500 (prefiere el nombre que no está todo en mayúsculas; el hash desempata); `tipo` → `tipo_activo` homologado (22 → 8); `fecha_instalacion` → DATE | `id_activo` · TRUNCATE + INSERT |
| silver.lecturas | Silver | bronze.lecturas_api | `ts` en 2 formatos → TIMESTAMP ISO 8601; coma decimal → punto; conversión segura (regex); dedup de 250 copias | `(estacion_id, ts)` · UPSERT |
| silver.estaciones | Silver | bronze.estaciones | `activa` 0/1 → BOOLEAN; geometría a EPSG:32617 | `estacion_id` · TRUNCATE + INSERT |
| silver.subcuencas | Silver | bronze.subcuencas | `ST_MakeValid` (SC-07) + `ST_Transform` 4326 → 32617 + `ST_Multi`; `id_subcuen` → `id_subcuenca`; `area_km2` en metros | `id_subcuenca` · TRUNCATE + INSERT |
| gold.disponibilidad_activos_diaria | Gold | silver.ordenes_trabajo, silver.activos, silver.estaciones, silver.subcuencas | Agregado por fecha de apertura y activo: abiertas, cerradas, horas fuera de servicio (correctivas cerradas con cierre > apertura); `id_subcuenca` por activo → estación → `ST_Within`; `LEFT JOIN` conserva las 93 órdenes huérfanas | `(fecha, id_activo)` · reemplazo de partición por fecha |
| gold.lluvia_subcuenca_diaria | Gold | silver.lecturas, silver.estaciones, silver.subcuencas | Unión espacial `ST_Within`; lluvia acumulada = total del día / estaciones que reportaron; `MAX(nivel_m)`; `COUNT(DISTINCT estacion_id)`; solo días ya transcurridos | `(fecha, id_subcuenca)` · reemplazo de partición por fecha |

*(La primera fila es el ejemplo del cuaderno. El cuaderno tiene 5 líneas. Sugerencia para copiar: una de Bronze (`bronze.lecturas_api`), tres de Silver (`silver.ordenes_trabajo`, `silver.activos`, `silver.subcuencas`) y una de Gold (`gold.lluvia_subcuenca_diaria`). Hallazgo ya conocido por el perfilado: `UPPER(TRIM(estado))` no basta, porque deja `CERRADA`/`CERRADO` y `EN PROCESO`/`EN_PROCESO` separados.)*

---

## 3. Prueba de idempotencia (página 11)

> *Ejecute el pipeline tres veces: normal, repetida con la misma marca de agua y después de insertar 10 órdenes nuevas en F1. Registre los conteos de silver.ordenes_trabajo.*

| Ejecución | Registros leídos | Insertados | Actualizados | Total en destino | ¿Duplicados? |
|---|---|---|---|---|---|
| 1 · Carga inicial | 61 918 | 61 918 | 0 | 61 918 | No |
| 2 · Repetida (misma marca de agua) | 0 | 0 | 0 | 61 918 | No |
| 3 · Con 10 órdenes nuevas | 35 | 10 | 25 | 61 928 | No |

**Respaldo:** Evidencias 8.1 a 8.5 del notebook. Las tres ejecuciones son seguidas, sin reiniciar entre ellas.

- **Ejecución 1:** la marca estaba en `1900-01-01` y se leyeron las 61 918 órdenes. Al terminar todo bien, la marca de F1 pasó a `2026-11-01 01:56:07`.
- **Ejecución 2:** con la marca ya movida, F1 leyó 0 órdenes. Silver no insertó ni actualizó nada, y las **7 huellas MD5** de Silver y Gold quedaron idénticas. Gold recalculó 0 días.
- **Ejecución 3:** el script 03 del curso insertó 10 órdenes y cerró 25. El pipeline leyó exactamente esas 35, insertó 10 y actualizó 25: 61 928 = 61 918 + 10. Gold recalculó solo 2 días (1 de octubre y 1 de noviembre) y su total de órdenes concilia con Silver.
- **¿Duplicados?** 0 por clave primaria en las 7 tablas Silver y Gold después de cada ejecución. Bronze tiene 61 953 filas en 2 lotes, que es la historia esperada: las 25 órdenes cerradas aparecen en su versión abierta y en su versión cerrada.

---

## 4. Simulación de errores (página 11)

| Falla provocada | Comportamiento esperado | Comportamiento observado | Ajuste realizado |
|---|---|---|---|
| La API (F3) responde con error 500 | Reintenta 3 veces con espera; si persiste, registra el error y continúa con F1, F2, F4 y F5. *(Texto del cuaderno.)* | 3 intentos en unos 15 s (esperas de 5 y 10 s); `extraer_F3_lecturas` queda `failed` en `etl_control.auditoria_ejecucion` con el mensaje *"La API no respondió después de 3 intentos (HTTP 500)"*. F1, F2, F4 y F5 llegan a Silver y Gold (61 918 órdenes, 34 231 filas de disponibilidad). La marca de F3 se queda en `1900-01-01` y la de F1 avanza. | Orquestador `pipeline.ejecutar_pipeline()` con `try/except` por fuente; auditoría en transacción propia (sobrevive al fallo); la marca se mueve solo si extracción, Silver y Gold terminan bien. |
| El archivo `activos_catalogo.csv` no existe | F2 falla de inmediato, sin reintentos (un archivo ausente no aparece solo). Se registra el error, el pipeline continúa con F1, F3, F4 y F5, y Silver conserva el catálogo de la última carga exitosa. | `FileNotFoundError` en 0,0 s, sin reintentos; `extraer_F2_activos` queda `failed` y las demás tareas terminan bien. `silver.activos` conserva sus 1 500 activos con **huella MD5 idéntica**: el `replace` de Bronze no se ejecutó. | El mensaje de error mostraba la ruta personal del equipo (el repositorio es público): ahora es relativa al repositorio. Silver omite una tabla si su fuente nunca llegó a Bronze, en lugar de abortar las demás. |
| Un registro trae una fecha con formato inválido | El registro se carga tal cual en Bronze (texto). En Silver, la fecha que no encaja en ningún formato conocido queda sin convertir y el registro se aparta, sin detener el lote. | **Antes del ajuste:** `2026-10-32T08:00:00` y `31/02/2026 10:00` **pasan la regex** de formato, pero el `::timestamp` las rechaza (*date/time field value out of range*) y **toda la transacción de Silver se revertía**: 0 órdenes y 0 lecturas. **Después:** las 3 filas llegan a Bronze como texto y Silver las descarta (`filas_rechazadas = 3`); se cargan 61 918 órdenes y 53 712 lecturas. | Formato con regex y **valor** con `pg_input_is_valid(…, 'timestamp')` antes de convertir. Mismo ajuste en `fecha_instalacion` de activos (`'date'`). |
| Se cae la conexión durante la carga a Silver | La transacción de Silver se revierte completa (no quedan cargas a medias) y **la marca de agua no se mueve**. Al reintentar, se vuelve a leer el mismo lote y el UPSERT evita duplicados. | Corte real con `pg_terminate_backend()` mientras Silver escribía `silver.lecturas`: `OperationalError: server closed the connection unexpectedly`. Silver queda **vacío**: activos y órdenes ya escritos en la misma transacción también se revierten. Gold `skipped`, marcas en `1900-01-01`, Bronze intacto. El reintento con el mismo `run_id` termina bien, con **1 solo lote** en Bronze (61 918). | `pool_pre_ping=True` en el motor, para no reutilizar conexiones muertas. Bronze reemplaza el lote del mismo `run_id` (Paso 6) y un lote vacío nunca borra uno existente. |

---

## 5. Reflexión y hallazgos (página 11)

> *¿Qué desafíos encontró al implementar la carga incremental y la idempotencia? ¿Cómo los resolvió?*

**Respuesta para el cuaderno:**

El mayor desafío fue que la carga incremental y la idempotencia dependen una de la otra. La marca de agua de F1 y F3 se mueve solo cuando extracción, Silver y Gold terminan bien. Si se moviera antes y fallara Silver, esas filas se perderían. Moverla al final obliga a que repetir sea seguro, y eso lo garantizan el UPSERT por clave natural (actualiza solo si el dato cambió), el reemplazo del lote por `_id_ejecucion` en Bronze y el reemplazo de partición por fecha en Gold. Para F3, la marca usa el `ts` máximo válido y no futuro, porque las lecturas de 2027 la habrían congelado. La idempotencia se comprobó con huellas MD5 y no solo contando filas. Las fallas provocadas revelaron errores que los datos normales no mostraban: una fecha imposible revertía todo Silver, un lote vacío rompía el hash y un reintento vacío borraba Bronze. Se corrigieron con `pg_input_is_valid` y con controles de lote vacío. Resultado: 61 918 → 0 → 35 registros leídos, con 0 duplicados.

**Detalle de los desafíos, por paso:**

- **Paso 8 · El script 03 modifica la fuente y el reinicio del curso no la restaura.** Cada ejecución del notebook habría sumado 10 órdenes más. Se agregó `restaurar_fuente_f1()`, que recarga la fuente desde el CSV del script 02, al inicio (Paso 0) y al final del Paso 8.

- **Paso 7 · Una sola fecha imposible detenía todo Silver.** `2026-10-32` pasaba la validación de formato y el `::timestamp` abortaba la transacción completa. Validar el formato no basta: hay que validar el valor (`pg_input_is_valid`). Probar con fallas provocadas encontró un error que los datos reales no tenían.
- **Paso 7 · Casos borde de la carga incremental.** El lote vacío (F1 sin órdenes nuevas) hacía fallar el hash. Un reintento vacío borraba la historia de Bronze. Ambos aparecieron solo al ejecutar el pipeline varias veces seguidas.
- **Paso 7 · La marca de agua como punto de no retorno.** Se mueve solo si extracción, Silver y Gold terminan bien. Con la conexión cortada, la marca quedó en `1900-01-01` y el reintento recuperó todo sin pérdidas ni duplicados.
- **Paso 6 · Demostrar la idempotencia, no solo afirmarla.** Contar filas no basta: dos tablas con el mismo número de filas pueden tener valores distintos. Se calculó una **huella MD5** del contenido de cada tabla Silver y Gold. Después de reejecutar con el mismo lote, de reprocesar un día de Gold y de una ejecución nueva que repitió las 61 918 órdenes, las 7 huellas quedaron idénticas.
- **Paso 6 · Reintentos de Airflow en Bronze.** Con *append*, reintentar F1 o F3 con el mismo `run_id` duplicaba el lote (123 836 órdenes). Ahora se borra el lote de ese `run_id` antes de insertarlo, en la misma transacción. Un `run_id` nuevo sí acumula, porque Bronze es historia.
- **Paso 6 · UPSERT que reescribía filas idénticas.** Reejecutar contaba 61 918 órdenes "actualizadas" sin cambios reales. Con `IS DISTINCT FROM` solo se actualiza lo que cambió: reejecutar da **0 insertadas y 0 actualizadas**, y `_id_ejecucion` conserva la corrida que realmente modificó la fila.
- **Paso 6 · Idempotencia no es lo mismo que incrementalidad.** Una ejecución nueva sin mover la marca de agua deja Silver y Gold intactos, pero duplica Bronze (2 lotes) y repite toda la extracción. La idempotencia protege la exactitud; evitar volver a traer los datos es trabajo de la marca de agua (Paso 8).

- **Paso 2 · Marca de agua de F3 con fechas futuras.** Usar el `ts` máximo llevaría la marca a `2027-01-29` y la carga incremental dejaría de traer datos reales. Se resolvió proponiendo el **máximo `ts` válido y no futuro** (`2026-10-31 23:45`). Efecto secundario: las 12 lecturas futuras vuelven a llegar en cada ejecución, y lo controlan el UPSERT y la cuarentena.
- **Paso 2 · Nulos convertidos en texto.** El código base hacía `.astype(str)`, que convierte los nulos en `"None"`. Se corrigió para que Bronze reciba nulos reales.
- **Paso 5 · Que Gold no pierda datos en silencio.** El `JOIN` del código base descartaba las 93 órdenes de activos inexistentes (Gold habría contado 61 825 de 61 918 órdenes). Se cambió por `LEFT JOIN` y se agregó una conciliación Silver ↔ Gold.
- **Paso 5 · Idempotencia de Gold con reemplazo de partición.** Gold se recalcula por días: se borran e insertan solo los días que tocó la ejecución, en una transacción. Ejecutarlo dos veces deja el mismo total.
- **Paso 4 · El UPSERT falla con claves repetidas en el mismo lote.** `INSERT … ON CONFLICT DO UPDATE` aborta si la misma clave viene dos veces (*cannot affect row a second time*), y F3 trae 250 duplicados. Se resolvió con `DISTINCT ON` antes del UPSERT. También se agregó la condición `s.updated_at <= EXCLUDED.updated_at`, para que un reproceso de un lote viejo no sobrescriba datos más recientes.
- **Paso 4 · Deduplicar sin campo de fecha.** F2 no tiene `updated_at` para decidir qué versión de un activo gana. Se definió una regla determinista (nombre bien escrito primero, el hash desempata) para que dos ejecuciones elijan siempre la misma versión. Una regla no determinista rompería la idempotencia.
- **Paso 3 · Append en Bronze sin romper la idempotencia.** F1 y F3 acumulan lotes en Bronze, y cada ejecución repetida agregaría filas. Se resolvió con `_id_ejecucion`: Silver procesa solo el lote de la ejecución actual y la idempotencia se garantiza ahí con UPSERT. Para el notebook se agregó un Paso 0 que reinicia el entorno, de modo que cada ejecución completa parte del mismo estado.
- **Paso 3 · Hash determinista.** El hash del código base dependía del tipo de dato de pandas. Se cambió por SHA-256 del contenido, que da el mismo valor para la misma fila en cualquier ejecución y delata los duplicados exactos (45 en F2, 250 en F3).
- **Paso 2 · Separar extracción y marca de agua.** La extracción solo *propone* la nueva marca; se aplica en el Paso 8 si todo termina bien. Si se moviera al extraer y luego fallara Silver, esas filas se perderían.
