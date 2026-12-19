# Laboratorio No. 1 · Pipeline ETL/ELT multifuente · HidroDatos

**Curso 11 · Procesos ETL/ELT Avanzados y Calidad de Datos** · Sumativa 20 % · Python, SQL y PostgreSQL/PostGIS

Pipeline que extrae datos de cinco fuentes del caso HidroDatos y los carga en **Bronze → Silver → Gold**, con carga incremental, idempotencia y manejo de errores.

## Guía paso a paso

Esta sección es para quien abre el laboratorio por primera vez. El detalle técnico de cada decisión está más abajo, en **Decisiones tomadas**.

### Qué es cada capa

| Capa | Qué guarda | Ejemplo en este laboratorio |
|---|---|---|
| **Bronze** | El dato tal como llega de la fuente, más columnas técnicas (`_fuente`, `_fecha_ingesta`, `_id_ejecucion`, `_hash_registro`) | `bronze.lecturas_api`: todo como texto, con comas decimales y duplicados |
| **Silver** | El dato limpio: tipos correctos, nombres y estados homologados, sin duplicados y en EPSG:32617 | `silver.activos`: 1 500 activos (de 1 560 filas) con 8 tipos (de 22 variantes) |
| **Gold** | Productos listos para consumir, agregados por día | `gold.lluvia_subcuenca_diaria`: lluvia por subcuenca y día, con unión espacial |
| **etl_control** | La marca de agua de cada fuente incremental y la auditoría de cada ejecución | `etl_control.watermark`: última fecha cargada de F1 y F3 |

### Antes de empezar

1. Haga una sola vez la **Puesta en marcha** del [README principal](../README.md#puesta-en-marcha-común-a-todas-las-actividades) (PostgreSQL, base `hidrodatos`, venv y `.env`).
2. Conviene haber hecho la [Actividad 1.3](../actividad_1.3/README.md): explica de dónde salen las decisiones de carga.

### Paso 1 · Encender lo que necesita el notebook

1. PostgreSQL: `pg_isready -h localhost` debe responder `accepting connections`.
2. La API simulada de F3, en una **terminal aparte**, desde la raíz del repositorio. Déjela abierta mientras trabaja:
   ```bash
   venv/bin/python Recursos-Cuaderno-de-trabajo/01-Datasets/F3_lecturas_api/api_lecturas_mock.py --puerto 8000
   ```
   Compruebe que responde abriendo `http://localhost:8000/lecturas?pagina=1&limite=1` en el navegador.

### Paso 2 · Abrir el notebook

1. VS Code: **File → Open Folder** → la raíz del repositorio (`curso_11`).
2. Abra `laboratorio_1/laboratorio_1.ipynb` y elija el kernel **Python (venv curso_11 HidroDatos)**.
3. Ejecute la primera celda. Debe mostrar la configuración (`host`, `puerto`, `base: hidrodatos`, `usuario: hidro`, `datos_dir_existe: True`). Si algo no coincide, revise el `.env`.

### Paso 3 · Ejecutar el notebook paso a paso

La primera vez, ejecute un paso del cuaderno a la vez y lea los textos entre celdas: explican qué hace cada una. Después puede usar **Run All** (unos 2 minutos).

| Paso del notebook | Qué hace | Qué debe ver |
|---|---|---|
| 0 · Reiniciar el entorno | Restaura F1 y vacía Bronze, Silver y Gold para que el notebook dé siempre lo mismo | `Fuente F1 restaurada: 61918 órdenes` |
| 1 · Preparar la base | Crea los esquemas y la tabla de marcas de agua | Evidencia 1.4: F1 con 61 918 órdenes y las capas vacías |
| 2 · Extraer | Lee las 5 fuentes: F1 desde PostgreSQL, F2 del CSV, F3 desde la API página por página, F4 y F5 con GeoPandas | Evidencia 2: 61 918 · 1 560 · 53 962 · 40 · 12 filas. La marca de agua **no** se mueve todavía |
| 3 · Cargar en Bronze | Guarda cada fuente sin transformar, con las columnas técnicas | Evidencias 3.1 a 3.5: las tablas `bronze.*` con los mismos conteos |
| 4 · Transformar a Silver | Ejecuta los scripts `sql/04a…04e` dentro de PostgreSQL: homologa, deduplica, convierte tipos y reproyecta | Evidencias 4.3 a 4.6: estados 10 → 3, activos 1 560 → 1 500, 53 712 lecturas, todo en EPSG:32617 |
| 5 · Construir Gold | Ejecuta `sql/05a` y `05b`: disponibilidad de activos y lluvia por subcuenca (unión espacial) | Evidencias 5.1 a 5.4: 34 231 y 168 filas |
| 6 · Idempotencia | Repite cargas y compara huellas MD5 antes y después | Evidencias 6.1 a 6.5: huellas iguales y 0 duplicados |
| 7 · Manejar errores | Provoca 4 fallas (API con error 500, CSV inexistente, fecha inválida y caída de la conexión) | Evidencias 7.1 a 7.5: el pipeline registra cada falla y sigue con las demás fuentes |
| 8 · Marca de agua | Ejecuta el pipeline 3 veces: carga inicial, repetida y con 10 órdenes nuevas en F1 | Evidencia 8.5: 61 918 → 0 → 35 registros leídos y ningún duplicado |

### Paso 4 · Revisar los resultados en la base (opcional)

Con el notebook ya ejecutado, puede consultar las tablas desde una terminal:

```bash
psql -h localhost -U hidro -d hidrodatos
```

```sql
SELECT COUNT(*) FROM silver.activos;                         -- 1500
SELECT * FROM gold.lluvia_subcuenca_diaria LIMIT 5;          -- lluvia por subcuenca y día
SELECT * FROM etl_control.watermark;                         -- marcas de agua de F1 y F3
\q
```

### Paso 5 · Ver la parte geoespacial en QGIS (opcional)

1. Abra `qgis/hidrodatos.qgs` como explica la sección **QGIS desde cero** del [README principal](../README.md#4-qgis-desde-cero).
2. Active el grupo **Lab 1 · SC-07 de Bronze a Silver**: la subcuenca SC-07 llega con una autointersección y Silver la repara con `ST_MakeValid`.
3. Active el grupo **Lab 1 · Unión espacial ST_Within**: 38 estaciones caen dentro de una subcuenca y EST-038 queda fuera.

Los mapas de la Evidencia 4.6b del notebook salen de esos grupos. Para regenerarlos, ejecute el notebook y después `qgis/generar_mapas.py`.

### Paso 6 · Llenar el cuaderno

Abra [`respuestas_cuaderno.md`](respuestas_cuaderno.md) y copie las 5 secciones en las páginas 9 a 11. Cada valor indica en qué evidencia del notebook se comprueba.

### Si algo falla

| Síntoma | Solución |
|---|---|
| `La API no respondió después de 3 intentos` | La API de F3 no está encendida en el puerto 8000 (Paso 1). |
| `ModuleNotFoundError: No module named 'hidrodatos'` | Abra el notebook desde VS Code con la raíz del repositorio como carpeta. |
| `password authentication failed` | Usuario o contraseña de `PG_URL` incorrectos en `.env`. |
| Las cifras no coinciden con esta guía | Vuelva a ejecutar todo con **Run All**: el Paso 0 reinicia el entorno. |

---

## Estructura

```
laboratorio_1/
├── README.md               # Este archivo: guía y lista de evidencias
├── respuestas_cuaderno.md  # Tablas del cuaderno (págs. 9 a 11) llenas con resultados reales
├── laboratorio_1.ipynb     # Ejecución paso a paso con resultados (evidencia)
├── hidrodatos/             # Paquete del pipeline (lo importará el DAG del Laboratorio 3)
│   ├── __init__.py         # Mapa del paquete y ejemplo de uso
│   ├── config.py           # Rutas, variables del .env y constantes
│   ├── db.py               # Conexión, consulta() y ejecución de scripts SQL
│   ├── control.py          # run_id, marca de agua y auditoría de tareas
│   ├── entorno.py          # Pasos 0, 1 y 8: reiniciar, preparar la base y simular o restaurar F1
│   ├── extraccion.py       # Paso 2: una función por fuente y cliente HTTP con reintentos
│   ├── bronze.py           # Paso 3: columnas técnicas, hash y carga en Bronze
│   ├── silver.py           # Paso 4: homologación y Bronze → Silver
│   ├── gold.py             # Paso 5: productos Gold
│   ├── verificacion.py     # Paso 6 y 8: huellas MD5 y duplicados por clave
│   └── pipeline.py         # Paso 7: orquestación con manejo de errores por fuente
├── sql/
│   ├── 01_preparar_base.sql        # Paso 1
│   ├── 02_homologacion.sql         # Paso 4: reglas de estado y tipo de activo
│   ├── 04a…04e_silver_*.sql        # Paso 4: un script por tabla Silver
│   └── 05a, 05b_gold_*.sql         # Paso 5: productos Gold
└── evidencias/
    ├── Diagrama_Flujo_Laboratorio_1.png   # Diagrama del pipeline implementado (al final del notebook)
    ├── diagrama_flujo_laboratorio_1.html  # Fuente editable del diagrama (SVG)
    └── qgis/                              # Mapas exportados desde QGIS
```

El paquete `hidrodatos/` se construye sobre el código base del curso (`Recursos-Cuaderno-de-trabajo/04 Código Base/etl_hidrodatos.py`), completando sus bloques `TODO`. Se separa del notebook porque en el Laboratorio 3 un DAG de Airflow importará estas mismas funciones.

## Requisitos

1. PostgreSQL local con PostGIS encendido y la base `hidrodatos` creada con `psql` (scripts 01 y 02 del curso; ver el README de la raíz).
2. `.env` en la raíz del repositorio (copiado de `.env.ejemplo`).
3. Venv con `requirements.txt` instalado y el kernel **"Python (venv curso_11 HidroDatos)"** seleccionado.
4. A partir del Paso 2, la API simulada de F3:
   ```bash
   python Recursos-Cuaderno-de-trabajo/01-Datasets/F3_lecturas_api/api_lecturas_mock.py
   ```

## Avance por paso

| Paso | Descripción (cuaderno) | Artefactos | Estado |
|---|---|---|---|
| 0 | Reiniciar el entorno de práctica (no está en el cuaderno: hace reproducible el notebook) | `entorno.reiniciar_entorno()` (script 04 del curso) | ✅ |
| 1 | Prepare la base: esquemas `bronze`, `silver`, `gold`, `etl_control` y `etl_control.watermark` | `sql/01_preparar_base.sql`, `entorno.preparar_base()` | ✅ |
| 2 | Extraiga: F2 completa; F1 incremental por `updated_at`; F3 incremental con `?desde=`; F4 y F5 con GeoPandas | `extraccion.py`: `extraer_activos()`, `extraer_ordenes()`, `extraer_lecturas()`, `extraer_geo()` | ✅ |
| 3 | Cargue en Bronze sin transformar, con `_fuente`, `_fecha_ingesta`, `_id_ejecucion`, `_hash_registro` | `bronze.py`: `agregar_columnas_tecnicas()`, `cargar_bronze()`, `hash_registro()` | ✅ |
| 4 | Transforme a Silver: tipos, nombres y estados estandarizados, ISO 8601, deduplicación, EPSG:32617 | `silver.cargar_silver()`, `sql/02_homologacion.sql`, `sql/04a…04e_silver_*.sql` | ✅ |
| 5 | Construya Gold: `disponibilidad_activos_diaria` y `lluvia_subcuenca_diaria` (unión espacial) | `gold.construir_gold()`, `sql/05a_gold_disponibilidad.sql`, `sql/05b_gold_lluvia.sql` | ✅ |
| 6 | Asegure la idempotencia con UPSERT o reemplazo de partición por fecha | `verificacion.py`; mejoras en `bronze.py`, `sql/04b` y `sql/04c` | ✅ |
| 7 | Maneje errores: try/except por fuente, reintento con espera para la API, registro y continuación | `pipeline.py`, auditoría en `control.py`, `pg_input_is_valid` en `sql/04a` y `04c` | ✅ |
| 8 | Actualice la marca de agua solo con éxito y ejecute dos veces sin duplicar | Paso 4 de `pipeline.py`; `entorno.simular_cambios_incrementales()` y `restaurar_fuente_f1()` | ✅ |

## Evidencias que pide el cuaderno

- [x] Código en Git (paquete `hidrodatos/`, scripts `sql/` y notebook)
- [x] Diagrama de flujo del pipeline del equipo (fuentes → Bronze → Silver → Gold): tabla de 4 columnas en `respuestas_cuaderno.md` · imagen `evidencias/Diagrama_Flujo_Laboratorio_1.png`, también incrustada al final del notebook
- [x] Mapeo de transformaciones por capa (`respuestas_cuaderno.md`, sección 2)
- [x] Tabla de idempotencia: 3 ejecuciones (inicial, repetida y con 10 órdenes nuevas) · Evidencia 8.5
- [x] Simulación de errores: API con error 500, archivo inexistente, fecha inválida y caída de conexión en Silver · Evidencias 7.1 a 7.5
- [x] Capturas de las tablas Bronze, Silver y Gold (Evidencias 3.x, 4.x y 5.x del notebook)
- [x] Reflexión: desafíos de la carga incremental y la idempotencia (`respuestas_cuaderno.md`, sección 5)

## Decisiones tomadas

### Paso 1 · Preparar la base

- **Script propio e idempotente** (`IF NOT EXISTS` / `ON CONFLICT DO NOTHING`) en lugar del script 01 del curso, que hace `DROP SCHEMA … CASCADE`. Se puede ejecutar en cualquier momento sin perder datos. El notebook lo ejecuta dos veces a propósito para demostrarlo.
- **Marca de agua solo para F1 y F3**, las fuentes incrementales. F2, F4 y F5 son cargas completas.
- **Valor inicial `1900-01-01`**: significa "nunca cargado", así que la primera ejecución trae todo el histórico.
- **Configuración desde `.env`** sin valores por defecto para `PG_URL`: si falta, el pipeline falla en lugar de conectarse con credenciales escritas en el código.

### Paso 2 · Extraer

| Fuente | Patrón | Filas (carga inicial) | Marca propuesta |
|---|---|---|---|
| F1 Órdenes | Incremental: `updated_at > marca` | 61 918 | `2026-11-01 01:56:07` |
| F2 Activos | Completa | 1 560 | – |
| F3 Lecturas | Incremental: `?desde=marca`, 6 páginas de 10 000 | 53 962 | `2026-10-31 23:45:00` |
| F4 Estaciones | Completa (GeoPandas, EPSG:32617) | 40 | – |
| F5 Subcuencas | Completa (GeoPandas, EPSG:4326) | 12 | – |

- **Las funciones solo extraen.** No transforman, no cargan y no mueven la marca de agua: devuelven el dato y una *marca propuesta* que se aplica en el Paso 8, solo si toda la carga termina bien. Así cada responsabilidad se prueba por separado.
- **F2 y F3 se extraen como texto.** F2 con `dtype=str`; F3 convierte cada valor a texto, pero conserva los nulos como nulos (el código base usaba `.astype(str)`, que convertía `None` en el texto `"None"`). Bronze debe guardar `"0,8"` y `19/10/2026 0:45` exactamente como llegaron.
- **TODO del código base resuelto (marca de F3):** la marca propuesta es el **máximo `ts` válido y no futuro**. El máximo a secas sería `2027-01-29`, y desde ahí `?desde=` no traería ninguna lectura real.
- **Consecuencia esperada:** las 12 lecturas de 2027 vuelven a llegar en cada ejecución, porque su `ts` siempre supera la marca. Se controlan con el UPSERT (Paso 6) y la cuarentena (Laboratorio 2).
- **F4 y F5 en su CRS original.** Reproyectar es una transformación y va en Silver (Paso 4).
- **Pruebas del filtro incremental:** desde la marca propuesta, F1 devuelve 0 filas y F3 devuelve solo las 12 futuras.

### Paso 0 · Reiniciar el entorno (agregado)

- No está en el cuaderno, pero es necesario desde el Paso 3. F1 y F3 se cargan en modo *append* y la marca de agua no se mueve hasta el Paso 8, así que sin reinicio cada **Run All** acumularía en Bronze otra copia de las 61 918 órdenes.
- Usa el script 04 del curso: borra Bronze, vacía Silver, Gold, cuarentena y auditoría, y devuelve las marcas a `1900-01-01`. No toca la fuente `mant.ordenes_trabajo`.
- Resultado: el notebook siempre parte del mismo estado y produce los mismos números. También es el punto de partida que necesita la prueba de idempotencia del Paso 8.
- El script contiene `format('%I.%I', …)`, y psycopg2 interpretaba el `%` como marcador de parámetro. `db.ejecutar_sql()` usa ahora el cursor directo del driver sin parámetros.

### Paso 3 · Cargar en Bronze

| Tabla | Modo | Filas | Hashes distintos | Duplicados exactos conservados |
|---|---|---|---|---|
| `bronze.ordenes_trabajo` | append | 61 918 | 61 918 | 0 |
| `bronze.activos_catalogo` | replace | 1 560 | 1 515 | 45 |
| `bronze.lecturas_api` | append | 53 962 | 53 712 | 250 |
| `bronze.estaciones` | replace | 40 | 40 | 0 |
| `bronze.subcuencas` | replace | 12 | 12 | 0 |

- **El modo sigue al patrón de extracción:** lo incremental se acumula (append), porque cada lote es una parte de la historia; lo completo se reemplaza (replace), porque cada lote ya es la historia entera.
- **Bronze no limpia:** los 45 duplicados de F2 y los 250 de F3 se conservan. F3 queda todo en `TEXT` (con `"0,8"`, `19/10/2026 0:45` y nulos reales). F4 y F5 conservan su SRID original (32617 y 4326), y SC-07 sigue inválida.
- **`_hash_registro` con SHA-256 del contenido** (solo columnas de negocio; la geometría como WKB). Es determinista: la misma fila da el mismo hash en cualquier ejecución. El código base usaba `hash_pandas_object`, que depende del tipo de dato de pandas. Los hashes distintos ya revelan los duplicados exactos que Silver debe eliminar.
- **`_id_ejecucion` es el vínculo con Silver:** Silver procesará solo el lote de la ejecución actual. Por eso el *append* en Bronze no rompe la idempotencia: esta se garantiza en Silver.
- **Cada carga va en una transacción:** en modo *replace*, si falla a mitad, el `DROP` se revierte y la tabla anterior queda intacta. Recargar F2 deja 1 560 filas, no 3 120.
- **La marca de agua sigue en `1900-01-01`:** se mueve en el Paso 8.

### Paso 4 · Transformar a Silver

| Tabla Silver | Estrategia | Bronze → Silver | Transformación clave |
|---|---|---|---|
| `silver.activos` | TRUNCATE + INSERT | 1 560 → 1 500 | Dedup con regla determinista; `tipo` 22 → 8 |
| `silver.ordenes_trabajo` | UPSERT `id_orden` | 61 918 → 61 918 | Estado 10 → 3; `id_activo` en mayúsculas |
| `silver.lecturas` | UPSERT `(estacion_id, ts)` | 53 962 → 53 712 | 2 formatos de `ts` → TIMESTAMP; coma decimal; −250 duplicados |
| `silver.estaciones` | TRUNCATE + INSERT | 40 → 40 | `activa` → BOOLEAN; EPSG:32617 |
| `silver.subcuencas` | TRUNCATE + INSERT | 12 → 12 | `ST_MakeValid` + 4326 → 32617 + `ST_Multi`; `area_km2` |

- **SQL dentro de PostgreSQL (ELT):** el dato ya está en Bronze y el motor de la base transforma. Un script por tabla en `sql/`, legible y auditable.
- **Homologación en una tabla** (`etl_control.homologacion`) y no en un `CASE` dentro del código. El ejemplo del cuaderno, `UPPER(TRIM(estado))`, deja 5 valores (`CERRADO` y `EN_PROCESO` quedan aparte); la tabla los lleva a 3. La función `etl_control.normalizar()` quita tildes, espacios y `_` antes de buscar.
- **Regla de desempate de activos:** las 15 versiones distintas solo difieren en el nombre, escrito todo en mayúsculas y con espacios. Se conserva la versión que no está toda en mayúsculas y el hash desempata las copias exactas. Es determinista y no se pierde información: los demás atributos son idénticos.
- **"Bomba centrífuga" se agrupa en "Bomba":** el catálogo canónico tiene 8 tipos, y es un subtipo. Si el negocio necesitara el subtipo, iría en otra columna.
- **UPSERT seguro:** `DISTINCT ON` antes de `ON CONFLICT` (si una clave viene dos veces en el lote, PostgreSQL aborta); el `UPDATE` solo aplica si lo que llega no es más viejo (`s.updated_at <= EXCLUDED.updated_at`); `RETURNING (xmax = 0)` distingue insertadas de actualizadas, dato que necesita la tabla de idempotencia.
- **Conversiones seguras:** fechas y números se convierten solo si cumplen el patrón (regex). Lo que no encaja queda NULL o se descarta y se cuenta, sin abortar el lote. Resultado: 0 lecturas descartadas, porque los dos formatos de fecha se reconocen.
- **SC-07:** `ST_MakeValid` la convierte en un MultiPolygon de 4 partes. Por eso todas se fuerzan a MultiPolygon, que es el tipo de la columna. `area_km2` (117 a 145 km²) se calcula después de reproyectar, en metros.
- **Una sola transacción para todo Silver:** si algo falla, no quedan tablas a medio actualizar. Es la base del caso "se cae la conexión durante la carga a Silver" (Paso 7).
- **Efecto colateral positivo:** al pasar `id_activo` a mayúsculas, las 27 órdenes de `act-0042` encontraron su activo y las huérfanas bajaron de 120 a 93.
- **Alcance:** el Paso 4 estandariza la estructura. Las reglas de validez de negocio (150 lluvias negativas, 12 picos, 12 fechas futuras, EST-099, 1 238 cerradas sin fecha, 52 cierres antes de la apertura, 40 costos negativos, 93 órdenes huérfanas, 2 estaciones fuera de la cuenca) son el Laboratorio 2. Quedan medidas en la evidencia 4.7.

### Paso 5 · Construir Gold

| Producto | Grano | Filas | Conciliación |
|---|---|---|---|
| `gold.disponibilidad_activos_diaria` | fecha × activo | 34 231 (31 días) | Suma 61 918 órdenes = Silver |
| `gold.lluvia_subcuenca_diaria` | fecha × subcuenca | 168 (12 subcuencas × 14 días) | 38 estaciones con subcuenca, 3 o 4 por subcuenca |

- **Reemplazo de partición por fecha:** se recalculan solo los días que tocó la ejecución actual (órdenes y lecturas de Silver con su `_id_ejecucion`), borrándolos e insertándolos en una transacción. Acepta también un rango `desde`/`hasta` para reprocesos. Si una orden cambia de estado, se recalcula su día completo.
- **`id_subcuenca` (TODO del código base):** por la cadena activo → `ubicacion_id` (estación) → subcuenca, con `ST_Within`.
- **`LEFT JOIN` con activos:** con el `JOIN` del código base, Gold contaría 61 825 órdenes en lugar de 61 918. Se perderían en silencio las 93 de activos inexistentes. Ahora quedan con `tipo_activo` nulo y se pueden explicar.
- **1 780 filas sin subcuenca, explicadas:** 1 728 son de activos ubicados en EST-038 y EST-040 (fuera de la cuenca) y 52 de activos inexistentes.
- **Horas fuera de servicio:** solo órdenes correctivas cerradas con cierre posterior a la apertura (las 52 con cierre antes de la apertura no suman horas negativas). Preventivo e inspección son planificados.
- **`lluvia_acumulada_mm` = promedio por estación:** sumar sin dividir haría que una subcuenca con 4 estaciones "lloviera" el doble que una con 2.
- **Gold solo publica días ya transcurridos:** las 12 lecturas de 2027 se quedan en Silver.
- **Gold hereda los errores de calidad:** 92 de 168 filas de lluvia (54,8 %) están afectadas por lecturas imposibles (999, 512, negativas). Por ejemplo, SC-09 el 2026-10-28 marca 366 mm cuando sin el 999 serían 33 mm. Es la justificación cuantitativa del Laboratorio 2: con cuarentena, Gold se recalcula con el mismo `construir_gold()`.

### Estructura del código: de un módulo a un paquete

Hasta el Paso 5, todo el pipeline estaba en un solo archivo, `etl_hidrodatos.py`, de unas 350 líneas. Antes del Paso 6 se separó en el paquete `hidrodatos/`, con un módulo por responsabilidad.

- **Por qué:** en los pasos 6 a 8 y en los laboratorios 2 y 3 se agregan idempotencia, auditoría de errores, cuarentena y un DAG de Airflow. En un solo archivo, esas piezas quedarían mezcladas con la extracción y las capas.
- **Criterio de separación:** las capas de la arquitectura medallón (`bronze`, `silver`, `gold`) más las piezas transversales (`config`, `db`, `control`, `entorno`, `extraccion`). Cada tarea del DAG del Laboratorio 3 corresponderá a un módulo.
- **Dependencias en una sola dirección:** `config` → `db` → `control` → `extraccion`, `bronze`, `silver`, `gold`. Ningún módulo de capa importa a otro, así que cada uno se puede probar por separado.
- **Lo que no cambió:** las funciones, los scripts SQL y los resultados. Se reejecutó el notebook completo y las 54 celdas de código dieron exactamente los mismos resultados (salvo `run_id` y horas).
- **Lectura del notebook:** cada llamada indica de qué capa viene; por ejemplo, `silver.cargar_silver(run_id)` en lugar de `etl.cargar_silver(run_id)`.

### Paso 6 · Asegurar la idempotencia

| Objeto | Estrategia |
|---|---|
| Bronze completas (F2, F4, F5) | `replace` en una transacción |
| Bronze incrementales (F1, F3) | `append` + reemplazo del lote por `_id_ejecucion` |
| `silver.ordenes_trabajo`, `silver.lecturas` | UPSERT por clave natural, solo si el contenido cambió |
| `silver.activos`, `estaciones`, `subcuencas` | `TRUNCATE + INSERT` en una transacción |
| Gold | Reemplazo de partición por fecha |

- **Prueba con huellas MD5** (`verificacion.huella()`): MD5 del contenido de cada tabla Silver y Gold, solo columnas de negocio y filas ordenadas. Contar filas no basta, porque no detecta valores cambiados. Las 7 huellas quedan idénticas en tres escenarios: reejecución con el mismo lote, reproceso de un día de Gold y ejecución nueva que repite todo F1 y F3.
- **Mejora 1 · Reintentos en Bronze:** un reintento con el mismo `run_id` duplicaba el lote. Ahora se borra y se vuelve a insertar en la misma transacción. Un `run_id` nuevo sí acumula, porque Bronze es historia.
- **Mejora 2 · UPSERT sin reescrituras:** `IS DISTINCT FROM` (que compara bien los `NULL`) evita reescribir filas idénticas. Reejecutar da **0 insertadas y 0 actualizadas**, que es la prueba visible de idempotencia. Además, Gold no recalcula días sin cambios y no se generan versiones muertas de filas en PostgreSQL.
- **Clave primaria leída del catálogo** (`verificacion.duplicados_por_clave()`): 0 duplicados en las 7 tablas. Un `INSERT` sin `ON CONFLICT` es rechazado con `UniqueViolation`: la base es la última barrera.
- **Limitación conocida:** Gold recalcula los días según el `_id_ejecucion` de las filas de Silver que cambiaron. Si solo cambia una tabla de referencia (por ejemplo, el tipo de un activo en F2), hay que reprocesar con `construir_gold(run_id, desde, hasta)`.
- **Idempotencia no es incrementalidad:** una ejecución nueva sin mover la marca deja Silver y Gold idénticos, pero acumula un segundo lote en Bronze (123 836 órdenes). Esto lo resuelve el Paso 8.

### Paso 7 · Manejar errores

**Orquestador `pipeline.ejecutar_pipeline()`:**
- Extrae y carga cada fuente en su propio `try/except`. Si una falla, se registra el error y se continúa con las demás.
- Silver se ejecuta en una transacción. Si falla, se revierte completa y Gold se omite.
- La marca de agua se mueve solo si extracción, Silver y Gold terminan bien.
- Cada tarea deja una fila en `etl_control.auditoria_ejecucion` (`success`, `failed` o `skipped`). La auditoría se escribe en su propia transacción: el registro del error sobrevive al rollback de la tarea. Cada tarea será una tarea del DAG en el Laboratorio 3.

**Fallas provocadas sin tocar los datos reales:** el parámetro `extractores` reemplaza la extracción de una fuente.
- La API con error 500 es una segunda instancia de la API simulada del curso (`--modo error500`, puerto 8001), que el notebook levanta y apaga.
- El CSV inexistente es otra ruta.
- Las fechas inválidas se agregan a la extracción real.
- La caída de conexión es real: `pg_terminate_backend()`. Un `LOCK` sobre `silver.lecturas` asegura que el corte ocurra después de escribir activos y órdenes. La sesión se detecta con `pg_locks`, porque `pg_stat_activity` recorta las consultas a 1 024 caracteres.

**Ajustes realizados gracias a las pruebas:**

| Problema encontrado | Ajuste |
|---|---|
| Una fecha como `2026-10-32` pasaba la regex y el `::timestamp` abortaba **todo Silver** (0 filas) | `pg_input_is_valid()` antes de convertir (lecturas y activos) |
| Un lote incremental vacío hacía fallar `hash_registro()` | Devuelve una serie vacía |
| Un reintento sin filas borraba el lote de Bronze sin reponerlo | Un lote vacío nunca borra uno existente |
| Duraciones de +5 h en la auditoría: hora local contra `now()` en UTC (también en el código base) | Inicio y fin del mismo reloj |
| El error de archivo inexistente mostraba la ruta personal (repositorio público) | Rutas relativas al repositorio |
| Conexiones muertas en el pool después de un corte | `pool_pre_ping=True` |
| Una fuente que nunca llegó a Bronze abortaba todo Silver | Su tabla Silver se omite y se informa |
| Evidencia 4.7 con filas en distinto orden en cada ejecución (`UNION ALL` sin `ORDER BY`) | `ORDER BY` explícito |

### Paso 8 · Actualizar la marca de agua y ejecutar dos veces

| Ejecución | Registros leídos | Insertados | Actualizados | Total en destino | ¿Duplicados? |
|---|---|---|---|---|---|
| 1 · Carga inicial | 61 918 | 61 918 | 0 | 61 918 | No |
| 2 · Repetida (misma marca de agua) | 0 | 0 | 0 | 61 918 | No |
| 3 · Con 10 órdenes nuevas (script 03) | 35 | 10 | 25 | 61 928 | No |

- **La marca se mueve solo con éxito de punta a punta** (extracción, Silver y Gold). Así un fallo se recupera volviendo a leer el mismo rango, sin perder filas. El Paso 7 lo comprobó en sentido negativo con la API caída y la conexión cortada.
- **Ejecución 2:** las 7 huellas MD5 de Silver y Gold quedan idénticas, Silver reporta 0 insertadas y 0 actualizadas, y Gold no recalcula ningún día. F3 vuelve a traer las 12 lecturas futuras, que el UPSERT absorbe sin cambios; las resuelve la cuarentena del Laboratorio 2.
- **Ejecución 3:** Gold recalcula solo 2 de 32 días: el 1 de noviembre (órdenes nuevas) y el 1 de octubre (apertura de las 25 cerradas). La conciliación fuente = Silver = Gold da 61 928.
- **Restaurar la fuente:** el script 03 modifica `mant.ordenes_trabajo` y el 04 no la restaura. `restaurar_fuente_f1()` la recarga desde el CSV del script 02 con `COPY … FROM STDIN`, porque `\copy` es un comando de `psql`. Se ejecuta en el Paso 0 y al cierre del Paso 8, de modo que el notebook es reproducible aunque una ejecución se interrumpa.
- **Observación:** el script 03 pone `updated_at = now()` con el reloj de PostgreSQL, que está en UTC, mientras que los datos originales de octubre no tienen zona horaria. Como la comparación `updated_at > marca` ocurre siempre dentro de la base, el incremental funciona. Unificar la zona horaria de la fuente sería una mejora para producción.
