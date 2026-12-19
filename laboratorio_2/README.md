# Laboratorio No. 2 · Validación y calidad de datos en el pipeline · HidroDatos

**Curso 11 · Procesos ETL/ELT Avanzados y Calidad de Datos** · Sumativa 20 % · Pandera, GeoPandas y PostgreSQL/PostGIS

Reglas de calidad y validación (esquema, nulos, duplicados, rangos, integridad referencial y geometrías) **entre Bronze y Silver**, con zona de cuarentena para los registros rechazados y reporte de calidad del lote.

## Guía paso a paso

Esta sección es para quien abre el laboratorio por primera vez. El detalle técnico de cada decisión está más abajo, en **Decisiones tomadas**.

### Qué agrega este laboratorio

El Laboratorio 1 carga todo lo que llega. Este laboratorio pone un **control de calidad entre Bronze y Silver**:

| Concepto | Qué es | En este laboratorio |
|---|---|---|
| **Regla de calidad** | Una condición que el dato debe cumplir | «La lluvia no puede ser negativa», «la estación debe existir en F4» |
| **Severidad** | Qué pasa si se incumple | **Crítica**: el registro no entra a Silver. **Advertencia**: entra, pero se registra |
| **Pandera** | Librería de Python que valida un DataFrame contra un esquema de reglas | Valida las 53 962 lecturas de F3 de una vez y lista todos los incumplimientos |
| **Cuarentena** | Tabla donde quedan los registros rechazados, con la regla y el motivo | `quarantine.lecturas_rechazadas` |
| **Reporte de calidad** | Indicadores por dimensión comparados con umbrales | Decide si el lote se publica en Gold, se publica con advertencia o se retiene |

### Antes de empezar

1. Haga una sola vez la **Puesta en marcha** del [README principal](../README.md#puesta-en-marcha-común-a-todas-las-actividades).
2. Conviene haber hecho el [Laboratorio 1](../laboratorio_1/README.md): este laboratorio parte de su pipeline.

### Paso 1 · Encender lo que necesita el notebook

1. PostgreSQL: `pg_isready -h localhost`.
2. La API simulada de F3 en una terminal aparte, desde la raíz del repositorio (si ya la tiene encendida del Laboratorio 1, sirve la misma):
   ```bash
   venv/bin/python Recursos-Cuaderno-de-trabajo/01-Datasets/F3_lecturas_api/api_lecturas_mock.py --puerto 8000
   ```

### Paso 2 · Abrir el notebook

1. VS Code: **File → Open Folder** → la raíz del repositorio (`curso_11`).
2. Abra `laboratorio_2/laboratorio_2.ipynb` y elija el kernel **Python (venv curso_11 HidroDatos)**.

### Paso 3 · Ejecutar el notebook paso a paso

La primera vez, ejecute un paso a la vez y lea los textos entre celdas. Después puede usar **Run All** (unos 25 segundos).

| Paso del notebook | Qué hace | Qué debe ver |
|---|---|---|
| 0 · Punto de partida | Reinicia todo y ejecuta el pipeline del Laboratorio 1 **sin** calidad | Evidencia 0.1: lo que llega a Gold cuando nadie valida (días con más de 350 mm por lecturas imposibles de 999, 512 y 350 mm en 15 minutos) |
| 1 · Matriz de reglas | Define 21 reglas (12 de F3, 5 geoespaciales y 4 de F1) y mide cuántos registros incumple cada una | Evidencia 1.1: la línea base, medida en SQL |
| 2 · Severidad | Clasifica cada regla en crítica o advertencia | 11 críticas y 10 advertencias |
| 3 · Pandera | Valida el lote real de F3 en modo *lazy* (revisa todas las reglas antes de responder) | Evidencia 3.1: 250 copias exactas descartadas, 480 a cuarentena y 53 232 a Silver. Evidencia 3.2: coincide con la línea base |
| 4 · Cuarentena | Ejecuta el pipeline con validación, guarda los rechazados y prueba el reproceso | Evidencias 4.2 a 4.5: registros en cuarentena por regla y su efecto en Gold. Evidencia 4.8: 10 temperaturas corregidas vuelven a Silver |
| 5 · Geoespacial | Valida F4 y F5: geometría válida, CRS, estaciones dentro de la cuenca y solapamientos | Evidencias 5.1 a 5.5: SC-07 reparada, EST-040 sin geometría, EST-038 y el solapamiento SC-07 × SC-11 registrados |
| 6 · Reporte | Calcula 7 indicadores, los compara con los umbrales y decide | Evidencia 6.2: 5 en verde, 2 en amarillo → **publicar con advertencia**. Evidencia 6.4: un lote malo se retiene |

### Paso 4 · Revisar la cuarentena en la base (opcional)

```bash
psql -h localhost -U hidro -d hidrodatos
```

```sql
SELECT * FROM quarantine.resumen_rechazos;                    -- rechazos por regla
SELECT * FROM quarantine.geometrias_observadas;               -- hallazgos geoespaciales
\q
```

### Paso 5 · Ver la parte geoespacial en QGIS (opcional)

1. Abra `qgis/hidrodatos.qgs` como explica la sección **QGIS desde cero** del [README principal](../README.md#4-qgis-desde-cero).
2. Grupo **Lab 2 · Hallazgos geoespaciales G01–G05**: SC-07 corregida, la parte descartada dentro de SC-08, el solapamiento con SC-11 y EST-038 fuera de la cuenca.
3. Grupo **Lab 2 · Lluvia en Gold**: lluvia total por subcuenca después de la cuarentena.

Los mapas aparecen en el notebook después de las Evidencias 4.5 y 5.5. Para regenerarlos, ejecute el notebook y después `qgis/generar_mapas.py`.

### Paso 6 · Llenar el cuaderno

Abra [`respuestas_cuaderno.md`](respuestas_cuaderno.md) y copie las 6 secciones en las páginas 14 a 16: matriz de reglas, validaciones geoespaciales, cuarentena, reporte de calidad, decisión sobre el lote y reflexión.

### Si algo falla

| Síntoma | Solución |
|---|---|
| `La API no respondió después de 3 intentos` | La API de F3 no está encendida en el puerto 8000 (Paso 1). |
| `ModuleNotFoundError: pandera` | El kernel no es el del venv, o falta `pip install -r requirements.txt`. |
| Los mapas de QGIS muestran otra cosa | Se generaron con otro estado de la base: ejecute este notebook y después `qgis/generar_mapas.py`. |
| Las cifras no coinciden con esta guía | Vuelva a ejecutar todo con **Run All**: el Paso 0 reinicia el entorno. |

---

## Estructura

```
laboratorio_2/
├── README.md               # Este archivo: guía y lista de evidencias
├── respuestas_cuaderno.md  # Tablas del cuaderno (págs. 14 a 16) llenas con resultados reales
├── laboratorio_2.ipynb     # Ejecución paso a paso con resultados (evidencia)
├── hidrodatos/             # Paquete del pipeline: el del Laboratorio 1 + la capa de calidad
│   ├── (config, db, control, entorno, extraccion, bronze, silver, gold, verificacion, pipeline)
│   │                       # Laboratorio 1
│   ├── reglas.py           # Pasos 1 y 2: matriz de reglas, severidad y línea base
│   ├── calidad.py          # Paso 3: validación de F3 con Pandera (esquema crítico y de advertencias)
│   ├── cuarentena.py       # Paso 4: cuarentena, registro de advertencias y reproceso
│   ├── geo.py              # Paso 5: validaciones geoespaciales de F4 y F5 (GeoPandas) y mapa
│   └── reporte.py          # Paso 6: reporte de calidad por dimensión, semáforo y decisión sobre el lote
│                           # Pasos 4 a 6 también amplían pipeline.py, silver.py y entorno.py (ver abajo)
├── sql/                    # Scripts del Laboratorio 1 +
│   ├── 04c_silver_lecturas.sql   # Paso 4: excluye lo que la validación rechazó
│   ├── 04d, 04e_silver_*.sql     # Paso 5: aplican las correcciones geoespaciales registradas
│   ├── 06_cuarentena.sql         # Paso 4: zona de cuarentena y registro de advertencias
│   ├── 07_validaciones_geo.sql   # Paso 5: registro de hallazgos geoespaciales
│   └── 08_reporte_calidad.sql    # Paso 6: reporte por dimensión y decisión de cada ejecución
└── evidencias/
    ├── qgis/                     # Mapas exportados desde QGIS
    ├── Mapa_Validaciones_Geo.png # Paso 5: mapa de los hallazgos (también en el notebook)
    └── Mapa_Validaciones_Geo.svg # Fuente vectorial del mapa
```

### Por qué una copia del paquete del Laboratorio 1

`laboratorio_1/` queda **congelado** como evidencia entregada: su notebook y sus cifras no deben cambiar. Este laboratorio parte de una copia exacta del paquete y de los scripts SQL, y le agrega la capa de calidad. Los módulos del Laboratorio 1 solo se tocan donde la calidad tiene que entrar al flujo (Paso 4), y con `validar=False` el pipeline se comporta exactamente como en el Laboratorio 1. El Laboratorio 3 partirá a su vez de esta versión, y su DAG importará el pipeline ya validado.

Al copiarlo se verificó que el pipeline del Laboratorio 1 da los mismos resultados desde esta carpeta: 53 962 lecturas en Bronze, 53 712 en Silver y 168 filas de lluvia en Gold.

## Requisitos

Los mismos del Laboratorio 1:

1. PostgreSQL local con PostGIS encendido y la base `hidrodatos` creada con `psql` (scripts 01 y 02 del curso; ver el README de la raíz).
2. `.env` en la raíz del repositorio (copiado de `.env.ejemplo`).
3. Venv con `requirements.txt` instalado (incluye `pandera` y `geopandas`) y el kernel **"Python (venv curso_11 HidroDatos)"** seleccionado.
4. La API simulada de F3:
   ```bash
   python Recursos-Cuaderno-de-trabajo/01-Datasets/F3_lecturas_api/api_lecturas_mock.py
   ```

## Avance por paso

| Paso | Descripción (cuaderno) | Artefactos | Estado |
|---|---|---|---|
| 0 | Reiniciar el entorno y cargar el punto de partida (pipeline del Laboratorio 1, sin calidad) | `pipeline.ejecutar_pipeline(validar=False)` | ✅ |
| 1 | Matriz con al menos 8 reglas, 2 geoespaciales, a partir del contrato de la Actividad 2.2 | `reglas.REGLAS`, `reglas.matriz()`, `reglas.medir_linea_base()` | ✅ |
| 2 | Severidad: crítica (cuarentena) o advertencia (pasa a Silver y se registra) | `reglas.impacto_criticas()` | ✅ |
| 3 | Implementar las reglas con Pandera en modo *lazy* | `calidad.validar_lecturas()`, `calidad.contrastar_linea_base()` | ✅ |
| 4 | Tabla `quarantine.lecturas_rechazadas` (registro original, regla, motivo, `_id_ejecucion`, fecha) | `sql/06_cuarentena.sql`, `cuarentena.py`, tarea `validar_calidad` en `pipeline.py`, exclusión en `sql/04c`, `pipeline.reprocesar_cuarentena()` | ✅ |
| 5 | Validar las geometrías de F4 y F5 y corregir las que sea posible | `geo.py`, tarea `validar_geo`, `sql/07_validaciones_geo.sql`, correcciones en `sql/04d` y `04e` | ✅ |
| 6 | Indicadores por dimensión, comparación con umbrales y decisión sobre Gold | `reporte.py`, tarea `reporte_calidad` entre Silver y Gold, `sql/08_reporte_calidad.sql` | ✅ |

## Evidencias que pide el cuaderno

- [x] Matriz de reglas (`respuestas_cuaderno.md`, sección 1 · notebook, Paso 1)
- [x] Código de validación: Pandera (`hidrodatos/calidad.py`, notebook Paso 3) · validación geoespacial (`hidrodatos/geo.py`, notebook Paso 5)
- [x] Tabla de cuarentena con registros (notebook, evidencias 4.1 a 4.3 y 4.8)
- [x] Validaciones geoespaciales (`respuestas_cuaderno.md`, sección 2 · notebook, evidencias 5.1 a 5.6 · `evidencias/Mapa_Validaciones_Geo.png`)
- [x] Reporte de calidad con la decisión sobre el lote (`respuestas_cuaderno.md`, secciones 4 a 6 · notebook, evidencias 6.1 a 6.6)

## Cómo ejecutarlo

Con la base y la API de F3 encendidas (ver Requisitos), abra `laboratorio_2.ipynb` y use **Run All** (unos 25 segundos). El notebook es **reproducible**: el Paso 0 reinicia Bronze, Silver, Gold, la cuarentena y el registro de calidad, así que cada ejecución da los mismos resultados.

## Decisiones tomadas

### Paso 0 · Punto de partida

- **El notebook ejecuta primero el pipeline del Laboratorio 1, sin calidad.** Las reglas necesitan un lote real en Bronze y los catálogos `silver.estaciones` y `silver.activos` para la integridad referencial.
- **Es también el "antes" del laboratorio.** La evidencia 0.1 muestra subcuencas con 353 a 380 mm de lluvia en un día, todas por lecturas de 999 mm. En el Paso 6 se compara Gold con y sin calidad sobre los mismos datos.

### Paso 1 · Matriz de reglas

| Bloque | Reglas | Críticas | Advertencias | Con fallas en el lote |
|---|---|---|---|---|
| F3 · Lecturas | 12 | 8 | 4 | 8 |
| F4 y F5 · Geoespaciales | 5 | 3 | 2 | 4 |
| F1 · Órdenes | 4 | 0 | 4 | 4 |
| **Total** | **21** | **11** | **10** | **16** |

- **La matriz es código, no texto** (`hidrodatos/reglas.py`). Cada regla es un registro con campo, tipo, criterio, severidad, acción, dimensión del reporte y una consulta de línea base. El esquema Pandera, la cuarentena y el reporte se construirán desde esa misma lista. Así la matriz entregada y el código no pueden contradecirse.
- **Los criterios son los del contrato de la Actividad 2.2.** Por ejemplo: lluvia de 0 a 200 mm (crítica) y advertencia sobre 50; temperatura de 10 a 45 °C; nivel de 0 a 10 m; `nivel_m` y `temp_c` admiten nulos. El código base del curso usa 0–15 m para el nivel; el contrato lo acotó a 10 m porque el dato real va de 1,44 a 4,30 m.
- **Las 5 validaciones geoespaciales de la tabla del cuaderno son reglas de la matriz** (G01–G05), no solo las 2 mínimas.
- **Se incluyen las reglas de F1** que el Laboratorio 1 midió en su evidencia 4.7 y dejó explícitamente para este laboratorio.
- **Línea base antes de implementar.** Cada regla cuenta sus fallas con SQL sobre Bronze (para F3, con la misma tipificación que `sql/04c`). En el Paso 3, Pandera debe reportar exactamente las mismas cifras: dos implementaciones independientes que se controlan entre sí.
- **Reglas sin fallas (R03, R10, R11, R12, G02) se conservan.** Son parte del contrato y protegen de lotes futuros.

**Hallazgos nuevos respecto a la Actividad 1.3:**

| Hallazgo | Detalle |
|---|---|
| EST-040 está en (0, 0) | La Actividad 1.3 la clasificó "fuera de la cuenca". En realidad su coordenada se perdió: está a 1 067 km. Es un error de dato, no de ubicación (regla G03). |
| SC-07 se solapa con SC-08 y SC-11 | 3,6 km² y 5,6 km² después de `make_valid`. Ninguna estación cae en esas zonas, así que hoy no hay doble conteo en Gold (regla G05). |
| EST-099 aporta un día completo | 96 lecturas = 24 h × 4: es una estación que transmite, no un error de digitación (regla R04). |
| Los duplicados de F3 son copias exactas | 250 claves repetidas, 0 con contenido distinto: ninguna va a cuarentena (regla R05). |

### Paso 2 · Severidad

- **Criterio:** crítica si el valor es imposible o no atribuible **y** publicarlo distorsiona un indicador Gold. Advertencia si se corrige de forma determinista (formatos), si es extremo pero posible, o si el registro sigue siendo útil para otros consumidores.
- **Unicidad (R05) es crítica, pero la copia exacta no se rechaza:** se conserva una. Solo un conflicto de contenido iría a cuarentena.
- **Formatos (R07, R08) son advertencias:** son 80 lecturas correctas en un formato incorrecto que Silver ya normaliza desde el Laboratorio 1.
- **EST-040 (G03):** va a cuarentena la estación, no sus lecturas, que son físicamente válidas. Quedan fuera de Gold hasta que se corrija la coordenada.
- **Impacto medido:** 480 de 53 712 lecturas distintas irían a cuarentena. Quedan válidas el 99,11 %, sobre el criterio de aceptación de ≥ 98 %. Hipótesis para el Paso 6: el lote se publica en Gold sin esas 480 lecturas.

### Paso 3 · Validación con Pandera

| Etapa | Lecturas |
|---|---|
| Lote en Bronze | 53 962 |
| Copias exactas descartadas (R05) | 250 |
| Rechazadas por reglas críticas | 480 (R01 162 · R02 200 · R04 96 · R06 12 · R09 10) |
| **Válidas para Silver** | **53 232** |
| Advertencias registradas (pasan a Silver) | 80 (R07 40 · R08 40) |

- **Dos esquemas Pandera, ambos `lazy=True`:** uno crítico (lo que falla irá a cuarentena) y uno de advertencias que se aplica solo a los registros que pasaron (registra, no rechaza). Es la severidad del Paso 2 hecha código.
- **Construidos desde la matriz:** cada check lleva el id de su regla y cada falla de Pandera se traduce a ese id por columna y posición (`check_number`), porque Pandera no informa el nombre del check. Los nulos (`not_nullable`) y la unicidad (`multiple_fields_uniqueness`) tienen su propia correspondencia. El motivo combina el valor encontrado y el criterio de la matriz.
- **Copias exactas antes del esquema:** se descartan por `_hash_registro`. La unicidad de Pandera (`unique=["estacion_id","ts"]`) marca **todas** las copias, incluida la primera; tras descartar las exactas, lo que queda repetido es un conflicto de contenido y las dos versiones van a cuarentena.
- **Catálogo de estaciones de Bronze, no de Silver:** la validación corre antes de Silver, y en la primera carga `silver.estaciones` está vacía. Se ajustó la línea base de R04 para medir contra la misma tabla.
- **Estructura antes que registros:** si falta una columna del contrato (o Pandera informa una falla sin índice, como un tipo incorrecto), se lanza `ValueError` y se retiene el lote completo.
- **Fechas en `datetime64[ns]`:** pandas 3 crea `datetime64[us]` y el esquema del código base fallaba por tipo de dato.

**Verificaciones:**

| Prueba | Resultado |
|---|---|
| Pandera contra la línea base SQL del Paso 1 | 12 de 12 reglas coinciden (evidencia 3.2) |
| Muestra de la Actividad 2.1 | Filas 3, 4, 5, 6 y 8 rechazadas; fila 2 descartada; fila 7 normalizada con R07 y R08: las respuestas de la actividad (evidencia 3.4) |
| Modo *lazy* | La fila 8 de la muestra se rechaza con **las dos** reglas, `R01, R09` |
| Conflicto de unicidad fabricado | Las dos versiones de la clave van a cuarentena con R05 (evidencia 3.5) |
| Columna renombrada (`lluvia_mm` → `lluvia`) | Lote retenido con `ValueError` (evidencia 3.5) |
| Tipificación de Python contra `silver.lecturas` (SQL) | 53 232 de 53 232 encontradas, 0 valores distintos (evidencia 3.6) |

**Error encontrado gracias al contraste con la línea base:** la primera versión usaba un solo mapa `(columna, n.º de check) → regla` para los dos esquemas. En `lluvia_mm` el check 0 es R01 en el crítico y R11 en el de advertencias, y el segundo sobrescribía al primero: Pandera reportaba 0 fallas de R01 y 162 de R11 (lo mismo con R06 y R12 en `ts`). Las cifras por regla no coincidían con la línea base. Ahora cada esquema tiene su propio mapa.

### Paso 4 · Zona de cuarentena

| Destino de las 53 962 lecturas del lote | Lecturas |
|---|---|
| Copias exactas descartadas (R05) | 250 |
| `quarantine.lecturas_rechazadas` | 480 |
| `silver.lecturas` | 53 232 |
| **Total (cuadra con Bronze)** | **53 962** |

- **La tabla del curso se completa, no se reemplaza.** El script 01 del curso ya crea `quarantine.lecturas_rechazadas` con las columnas que pide el cuaderno. `sql/06_cuarentena.sql` es idempotente (`IF NOT EXISTS`, `ADD COLUMN IF NOT EXISTS`) y le agrega `_hash_registro`, `estacion_id`, `ts`, `ultima_ejecucion`, `veces_recibido`, `fecha_reproceso` y `reprocesado_en`. También crea `etl_control.advertencias_calidad` y amplía la vista `resumen_rechazos` con pendientes y reprocesados. Se ejecuta dentro de `entorno.preparar_base()`, porque Silver la consulta siempre.
- **Pandera decide, Silver obedece.** Silver sigue escrito en SQL (ELT). `sql/04c` excluye los registros de Bronze que rechazó la validación de **su misma ejecución** (`ultima_ejecucion = run_id`). Si la validación no corre (`validar=False`), ningún registro tiene esa marca y Silver se comporta como en el Laboratorio 1.
- **Nueva tarea `validar_calidad`** entre Bronze y Silver, con su fila de auditoría (leídas, válidas y rechazadas). Si el lote no cumple la estructura del contrato, se retiene completo: `silver.lecturas` se omite (`silver.cargar_silver(omitir=…)`) y la marca de F3 no se mueve. Las demás fuentes siguen.
- **El registro original se guarda en JSONB tal como llegó a Bronze** (texto, con nulos reales), para poder reprocesarlo.

**Idempotencia:**

| Caso | Comportamiento |
|---|---|
| Reintento con el mismo `run_id` | Se deshace lo que ese `run_id` escribió en cuarentena y advertencias y se vuelve a escribir. Cuarentena, advertencias y Silver quedan idénticos (evidencia 4.7). |
| Un registro rechazado vuelve a llegar | Índice único parcial sobre `_hash_registro` de los pendientes: no se duplica, se actualiza `ultima_ejecucion` y suma `veces_recibido`. Las 12 lecturas de 2027 quedan con `veces_recibido = 2` tras la segunda ejecución. |

**Reproceso (`pipeline.reprocesar_cuarentena`):**
- Los registros corregidos entran como un **lote nuevo de F3** y recorren el pipeline completo (Bronze → validación → Silver → Gold). Nunca se insertan directamente en Silver, así que una corrección mal hecha también se valida. La marca de agua no se mueve.
- Los originales se marcan como reprocesados **solo si la ejecución termina bien**, y solo los que no fueron rechazados de nuevo sin cambios. Quedan en la tabla con fecha y ejecución del reproceso: trazabilidad completa.
- **Caso real:** las 10 temperaturas centinela (R09) se corrigen a `null`, como manda el contrato de la Actividad 2.2 cuando el sensor no mide. Las 10 lecturas pasan a Silver con su lluvia y Gold recalcula solo los 8 días afectados.
- **Caso de control:** las 12 lecturas de 2027 se reprocesan sin corrección, vuelven a rechazarse y **siguen pendientes**.

**Errores de diseño corregidos durante el paso:**

| Primera versión | Problema | Ajuste |
|---|---|---|
| El reproceso marcaba los originales como reprocesados antes de ejecutar el pipeline | Si el pipeline fallaba, los registros salían de cuarentena sin llegar a Silver | Se marcan después, y solo si la ejecución terminó bien |
| Silver excluía todo hash pendiente en cuarentena | Un registro que vuelve sin cambios pero ya cumple (p. ej. su estación se catalogó) quedaba excluido para siempre. Y un reproceso que lo rechazaba de nuevo lo marcaba como reprocesado y se perdía | `ultima_ejecucion`: Silver excluye solo lo que rechazó su ejecución, y el reproceso no marca lo que se volvió a rechazar sin cambios |

**Efecto en Gold:** cambian 92 de las 168 filas de `gold.lluvia_subcuenca_diaria` (la cifra que el Laboratorio 1 anticipó en su Paso 5). La lluvia diaria máxima baja de 380,1 a 87,2 mm; por ejemplo, SC-10 el 2026-10-29 pasa de 380,1 a 49,0 mm (evidencia 4.5).

### Paso 5 · Validaciones geoespaciales

| Validación | Hallazgos | Corregidos en Silver | Acción |
|---|---|---|---|
| Validez de la geometría (G01) | 1 · SC-07, autointersección | 1 | `make_valid` (4 partes, 124,53 km²) |
| CRS esperado (G02) | 0 (1 en la simulación) | — | Retener F4; `silver.estaciones` conserva su última versión |
| Dentro de la cuenca (G04) | 1 · EST-038, a 19,7 km | 0 | Se registra; su lluvia no entra a Gold |
| Solapamientos (G05) | 2 · SC-07 × SC-08 (3,63 km²), SC-07 × SC-11 (5,62 km²) | 1 | Parte invasora descartada; el de SC-11 se registra para el productor |
| Coordenadas nulas o en (0,0) (G03) | 1 · EST-040 | 0 | Estación sin geometría en Silver; sus lecturas siguen |

- **GeoPandas decide, Silver obedece.** `geo.py` valida las capas tal como están en Bronze y registra cada hallazgo en `quarantine.geometrias_observadas` con la acción que Silver debe aplicar (`geom_nula`, `descartar_parte`, `excluir`). `sql/04d` y `04e` buscan los hallazgos **del lote de Bronze que cargan** (no de la ejecución actual): un reproceso de F3 que no recarga F4 ni F5 sigue aplicando sus correcciones. Sin validación no hay hallazgos y Silver queda como en el Laboratorio 1.
- **Diagnóstico de SC-07 antes de corregir.** `make_valid` la parte en 4 piezas. Una de 3,633 km² cae **al 100 % dentro de SC-08**: es un pliegue del anillo original que invade a la vecina, y es exactamente el solapamiento SC-07 × SC-08 de la línea base. El solapamiento con SC-11 (5,62 km²) está en la parte principal: viene del dato original.
- **Criterio de corrección objetivo:** se descarta una parte de una reparación si está contenida en un 99 % o más en otra subcuenca, porque esa área ya tiene dueña. El solapamiento del dato original no se corrige: decidir qué subcuenca es dueña del área es una decisión hidrológica del productor. Ninguna estación cae en esa zona, así que no hay doble conteo en Gold.
- **Resultado en Silver:** SC-07 pasa de 4 partes y 124,53 km² a 3 partes y 120,90 km². Las 12 subcuencas son válidas y están en EPSG:32617. Queda un solo solapamiento, el del dato original.
- **EST-040 se conserva sin geometría, no se borra.** Sus 1 336 lecturas son válidas y siguen en Silver; solo su ubicación es desconocida. Si se borrara, sus lecturas quedarían huérfanas en Silver.
- **G04 encuentra 1 estación, no 2 como la línea base:** EST-040 no está fuera de la cuenca, perdió su coordenada, y eso lo detecta G03. Se evalúa G03 antes que G04.
- **Cada capa se valida por su cuenta.** La primera versión se detenía al retener F4 por CRS, y entonces F5 se recargaba en Silver sin sus correcciones (SC-07 volvía a 4 partes). Ahora retener una capa no impide validar la otra.
- **Mapa como evidencia** (`geo.mapa_svg()`): SVG generado desde las mismas geometrías, sin agregar `matplotlib` a las dependencias. Dos paneles (cuenca completa y acercamiento a SC-07), con la paleta validada de tres colores, rótulos directos y leyenda.

### Paso 6 · Reporte de calidad y decisión sobre el lote

| Dimensión | Total | Válidos | % calidad | Umbral | Estado |
|---|---|---|---|---|---|
| Completitud | 53 712 | 53 512 | 99,63 % | ≥ 98 % | 🟢 verde |
| Unicidad | 53 712 | 53 712 | 100 % | 100 % | 🟢 verde |
| Validez de rangos | 53 712 | 53 528 | 99,66 % | ≥ 99 % | 🟢 verde |
| Validez de formato | 53 712 | 53 712 | 100 % | ≥ 99 % | 🟢 verde |
| Integridad referencial | 53 712 | 53 616 | 99,82 % | 100 % | 🟡 amarillo |
| Oportunidad (frescura) | — | — | < 0,01 h | < 2 h | 🟢 verde |
| Validez geoespacial | 52 | 51 | 98,08 % | 100 % | 🟡 amarillo |

**Decisión: publicar con advertencia.**

- **El reporte es una tarea del pipeline, entre Silver y Gold** (`reporte_calidad`), no un cálculo posterior. Así la decisión manda: con **Retener el lote**, Gold no se construye y conserva su última versión, y la marca de agua no avanza. Si el propio reporte falla, el lote tampoco se publica, porque sin reporte no se puede certificar. Cada ejecución deja su reporte en `etl_control.reporte_calidad` y su decisión en `etl_control.decision_lote`.
- **Válido = cumple las reglas críticas de la dimensión.** Las advertencias se informan aparte y no restan, como en la severidad del Paso 2 y el contrato de la Actividad 2.2.
- **El total son las lecturas distintas del lote, sin las re-recibidas.** Las copias exactas no son registros nuevos. Las 12 lecturas de 2027 ya están pendientes en cuarentena y llegan en cada ejecución: si se contaran otra vez, toda ejecución incremental saldría en rojo por un problema ya registrado. Sin registros nuevos, la dimensión queda en "sin datos" y no decide.
- **Oportunidad se mide como latencia del pipeline**, no como antigüedad del dato. El dataset es un histórico de octubre de 2026: la antigüedad daría semanas y retendría todo lote por cómo está hecho el dataset. El detalle del reporte informa la última lectura de Silver. En producción se usaría la antigüedad contra el SLA.
- **Una capa geoespacial retenida cuenta entera como inválida.** La primera versión no registraba la retención de F4 como hallazgo: la capa geoespacial salía en verde y el lote se **publicaba** con F4 en el CRS equivocado. Ahora la retención queda como un hallazgo G02 de la capa completa, validez geoespacial cae a 23 % y el lote se retiene.
- **Comprobación independiente:** el total y los válidos de completitud e integridad se recalculan con SQL sobre el texto de Bronze y coinciden con el reporte (evidencia 6.3).
- **Prueba de retención:** un lote de 1 000 lecturas con 60 sin lluvia da completitud 93,95 % (rojo). El lote se retiene, Gold queda idéntico (misma huella md5), la marca de agua no se mueve y las 60 lecturas quedan en cuarentena (evidencia 6.4).
- **El Paso 2 anticipaba "publicar"**, porque el 99,11 % de lecturas válidas supera el ≥ 98 % del contrato. El reporte por dimensión es más exigente: integridad y geoespacial piden 100 %, y un problema concentrado (EST-099, EST-040) basta para ponerlas en amarillo.

