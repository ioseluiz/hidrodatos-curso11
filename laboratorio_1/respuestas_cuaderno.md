# Laboratorio No. 1 · Respuestas para el cuaderno de trabajo

Tablas del cuaderno (páginas 9 a 11), en el mismo orden y formato, para copiarlas directamente.
Cada valor sale de la ejecución real de `laboratorio_1.ipynb`; la columna **Respaldo** indica dónde verlo.

**Estado:** ✅ lleno con resultados reales · 📝 definido por diseño, falta verificarlo · ⏳ pendiente (paso en que se llena)

| Sección | Página | Estado |
|---|---|---|
| 1. Diagrama de flujo del pipeline del equipo | 9 | Fuentes ✅ · Bronze ✅ · Silver ✅ · Gold ✅ |
| 2. Mapeo de transformaciones por capa | 10 | Bronze ✅ · Silver ✅ · Gold ✅ |
| 3. Prueba de idempotencia | 11 | ⏳ Paso 8 |
| 4. Simulación de errores | 11 | Esperado 📝 · Observado y ajuste ⏳ Paso 7 |
| 5. Reflexión y hallazgos | 11 | ⏳ Al final |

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

**Control:** `etl_control.watermark` con 2 fuentes incrementales (`ordenes_trabajo`, `lecturas_api`), inicializada en `1900-01-01`.

| Respaldo | Notebook |
|---|---|
| Fuentes, patrones y filas | Evidencia 2 · Resumen de la extracción |
| Esquemas y marca de agua | Evidencias 1.1 a 1.3 |
| Tablas Bronze, modos y filas | Paso 3 (tabla de cargas) y Evidencia 3.1 |
| Tablas Silver y transformaciones | 4.2 (carga Bronze → Silver) y Evidencias 4.3 a 4.6 |
| Productos Gold | Paso 5 (tabla de construcción) y Evidencias 5.1 a 5.4 |

Versión gráfica: el boceto de la Actividad 1.3 (`../evidencias/Boceto_Flujo_HidroDatos.png`) se actualizará al terminar el Paso 5 con lo que realmente se implementó.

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
| 1 · Carga inicial | ⏳ | ⏳ | ⏳ | ⏳ | ⏳ |
| 2 · Repetida (misma marca de agua) | ⏳ | ⏳ | ⏳ | ⏳ | ⏳ |
| 3 · Con 10 órdenes nuevas | ⏳ | ⏳ | ⏳ | ⏳ | ⏳ |

**Valores esperados según el diseño (se confirman en el Paso 8):**
- **Ejecución 1:** la marca está en `1900-01-01`, así que lee las 61 918 órdenes. El Paso 2 ya lo verificó en la extracción.
- **Ejecución 2:** la marca ya está en `2026-11-01 01:56:07`, así que debería leer 0. El Paso 2 lo verificó con `extraer_ordenes(desde=marca_propuesta)`.
- **Ejecución 3:** el script 03 inserta 10 órdenes nuevas y cierra 25 existentes, así que debería leer 35, insertar 10 y actualizar 25.

---

## 4. Simulación de errores (página 11)

| Falla provocada | Comportamiento esperado | Comportamiento observado | Ajuste realizado |
|---|---|---|---|
| La API (F3) responde con error 500 | Reintenta 3 veces con espera; si persiste, registra el error y continúa con F1, F2, F4 y F5. *(Texto del cuaderno.)* | ⏳ Paso 7 | ⏳ Paso 7 |
| El archivo `activos_catalogo.csv` no existe | 📝 F2 falla de inmediato, sin reintentos (un archivo ausente no aparece solo). Se registra el error en `etl_control.auditoria_ejecucion`, el pipeline continúa con F1, F3, F4 y F5, y Silver conserva el catálogo de la última carga exitosa. | ⏳ Paso 7 | ⏳ Paso 7 |
| Un registro trae una fecha con formato inválido | 📝 El registro se carga tal cual en Bronze (texto). En Silver, la fecha que no encaja en ningún formato conocido queda sin convertir y el registro se aparta, sin detener el lote. Las fechas `dd/mm/aaaa` conocidas sí se convierten. | ⏳ Paso 7 | ⏳ Paso 7 |
| Se cae la conexión durante la carga a Silver | 📝 La transacción de Silver se revierte completa (no quedan cargas a medias) y **la marca de agua no se mueve**. Al reintentar, se vuelve a leer el mismo lote y el UPSERT evita duplicados. | ⏳ Paso 7 | ⏳ Paso 7 |

---

## 5. Reflexión y hallazgos (página 11)

> *¿Qué desafíos encontró al implementar la carga incremental y la idempotencia? ¿Cómo los resolvió?*

⏳ Se redacta al final. Desafíos que ya aparecieron:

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
