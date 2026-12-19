# Actividad 1.3 · Respuestas para el cuaderno de trabajo

Lo que va en la página 8 del cuaderno, en el mismo orden, para copiarlo directamente.
Las cifras de la tabla salen de ejecutar `actividad_1.3_jlmunoz.ipynb` sobre los datos del curso (F1 desde PostgreSQL y F2 a F5 desde `Recursos-Cuaderno-de-trabajo/01-Datasets`). La columna **Respaldo** indica en qué celda del notebook se ve cada valor.

| Sección | Página | Estado |
|---|---|---|
| 1. Perfil de las fuentes | 8 | ✅ |
| 2. Boceto del flujo: fuente → Bronze → Silver → Gold | 8 | ✅ |
| 3. Pregunta guía | 8 | ✅ |

---

## 1. Perfil de las fuentes (página 8)

| Fuente | Filas | Clave | % nulos (máx.) | Duplicados | CRS / geometrías | Patrón de carga | Destino Bronze |
|---|---|---|---|---|---|---|---|
| **F1 Órdenes** | 61 918 | `id_orden` | 12,9 % (`fecha_cierre`) | 0 | N/A | Incremental por marca de agua (`updated_at`) | `bronze.ordenes_trabajo` (append) |
| **F2 Activos** | 1 560 | `id_activo` | 0,0 % | **60** (1 500 únicos) | N/A | Completa (reemplazo semanal) | `bronze.activos_catalogo` (replace) |
| **F3 Lecturas** | 53 962 | `estacion_id` + `ts` | 0,4 % (`lluvia_mm`) | **250** | N/A | Incremental por marca de agua (`?desde=` último `ts`) | `bronze.lecturas_api` (append) |
| **F4 Estaciones** | 40 | `estacion_id` | 0,0 % | 0 | EPSG:32617 · 40 puntos válidos, pero **1 en (0,0) y 2 fuera de la cuenca** | Completa (mensual) | `bronze.estaciones` (replace) |
| **F5 Subcuencas** | 12 | `id_subcuen`* | 0,0 % | 0 | EPSG:4326 · **1 geometría inválida** (SC-07, autointersección) | Completa (anual) | `bronze.subcuencas` (replace) |

\* El shapefile recorta los nombres de columna a 10 caracteres: `id_subcuenca` llega como `id_subcuen`.

**Respaldo** (salida de la función `perfil()` y `perfil_geo()` en el notebook):

| Fuente | Celda del notebook | Salida |
|---|---|---|
| F1 | «Ordenes de Trabajo» | `filas 61918 · max_%_nulos 12.9 · duplicados_clave 0` |
| F2 | «Catalogo» | `filas 1560 · max_%_nulos 0.0 · duplicados_clave 60` |
| F3 | «Lecturas» | `filas 53962 · max_%_nulos 0.4 · duplicados_clave 250` (clave `estacion_id` + `ts`) |
| F4 | «Estaciones» | `crs EPSG:32617 · Point 40 · geometrias_invalidas 0` |
| F5 | «Subcuencas» | `crs EPSG:4326 · Polygon 12 · geometrias_invalidas 1` |

Dos ajustes al código de apoyo del cuaderno, ya aplicados en el notebook:

1. **F1 se lee desde PostgreSQL**, no desde un archivo: `pd.read_sql("SELECT * FROM mant.ordenes_trabajo", engine)`.
2. **La clave de F3 es compuesta.** Con `perfil(lecturas, ["estacion_id"])` saldrían 53 921 «duplicados» falsos, porque cada estación tiene cientos de lecturas. La clave correcta según el caso es estación + instante: `perfil(lecturas, ["estacion_id", "ts"])` → 250 duplicados reales.

El nombre de columna de F5 lo describe la nota de la tabla: el shapefile recorta `id_subcuenca` a `id_subcuen`.

### Por qué cada patrón y destino

- **F1, incremental:** el volumen es alto, `updated_at` existe, tiene índice en la base y es `NOT NULL`, y las órdenes cambian de estado después de creadas. Es la decisión del escenario (a) de la Actividad 1.2. Bronze en **append**, con `_id_ejecucion`, para guardar cada lote extraído.
- **F2, completa:** son 1 560 filas sin campo de control. Bronze en **replace**: cada semana llega el catálogo entero.
- **F3, incremental:** son eventos de solo inserción y la API ofrece `?desde=`. Bronze en **append** y **con todas las columnas como texto**. Si `lluvia_mm` se convierte a número al cargar Bronze, se pierden los valores con coma decimal (ver hallazgos).
- **F4 y F5, completa:** son 40 puntos y 12 polígonos que cambian una vez al mes o al año. Releerlos enteros es trivial.
- **F4 y F5 en Bronze, en su CRS original:** Bronze es "dato crudo sin transformar". La reproyección a EPSG:32617 va en **Silver**, como dice el paso 4 del Laboratorio 1. El código de apoyo del cuaderno reproyecta F5 antes de Bronze. Aquí se propone no hacerlo, para que Bronze conserve lo que entregó la fuente, y conviene decirlo si preguntan.

### Hallazgos que explican la tabla

Además de `perfil()`, se hicieron pruebas adicionales sobre los mismos datos (dominios, rangos, formatos, integridad entre fuentes y una unión espacial de prueba). No forman parte del notebook, pero los Laboratorios 1 y 2 los confirman al construir Silver y la cuarentena.


### F1 · Órdenes de trabajo

| Hallazgo | Cifra | Consecuencia en el diseño |
|---|---|---|
| `estado` escrito de **10 formas distintas** | `CERRADA`, `Cerrada`, `cerrada `, `CERRADO`, `ABIERTA`, `Abierta`, `abierta`, `EN PROCESO`, `En Proceso`, `en_proceso` | **`UPPER(TRIM(estado))` no basta**: deja 5 valores (`CERRADA`/`CERRADO` y `EN PROCESO`/`EN_PROCESO` siguen separados). Hace falta una **tabla de homologación** a 3 estados canónicos. |
| El 12,9 % de nulos en `fecha_cierre` **engaña** | 10,9 % son órdenes abiertas o en proceso (nulo legítimo); **1 238 órdenes "cerradas" no tienen fecha de cierre** | El % de nulos no distingue nulos válidos de errores. Sin fecha de cierre no se pueden calcular las *horas fuera de servicio* de Gold. |
| Cierre anterior a la apertura | 52 órdenes | Horas fuera de servicio **negativas** en Gold si no se validan. |
| Costo negativo | 40 órdenes | Regla de rango (Sesión 2). |
| Activos que **no existen** en el catálogo | 120 órdenes · `ACT-0000`, `ACT-9999`, `ACT-1501`, `act-0042` | Integridad referencial rota. Un `INNER JOIN` con activos **las haría desaparecer** de Gold sin avisar. `act-0042` es un error de mayúsculas recuperable. |

### F2 · Catálogo de activos

| Hallazgo | Cifra | Consecuencia en el diseño |
|---|---|---|
| Duplicados por `id_activo` | 60 → 1 500 activos únicos | 45 son copias exactas, pero **15 difieren en algún atributo** (`Bomba 001-0228` frente a `BOMBA 001-0228`). Y **no hay campo de fecha para decidir cuál gana**. |
| `tipo` en texto libre | **22 variantes para 8 tipos** (`Válvula`, `VALVULA`, `valvula`, `Válvula `; `Bomba`, `BOMBA `, `Bomba centrífuga`…) | Diccionario de homologación (`tipo` → `tipo_activo`). Sin él, Gold contaría "Bomba" y "BOMBA" como tipos distintos. |
| La columna se llama `tipo` y Silver espera `tipo_activo` | – | Renombre explícito en el mapeo a Silver. |
| `ubicacion_id` usa códigos de estación (`EST-0xx`) | – | Es el puente activo → estación → subcuenca que necesita `gold.disponibilidad_activos_diaria.id_subcuenca`. |

### F3 · Lecturas hidrometeorológicas

| Hallazgo | Cifra | Consecuencia en el diseño |
|---|---|---|
| `lluvia_mm` llega como **texto** | 40 valores con coma decimal (`0,0`, `0,8`, `1,5`) | Un `astype(float)` falla o, con `errors="coerce"`, **los convierte en nulos sin avisar**. Bronze debe guardarlos como texto y Silver debe normalizar la coma. |
| `ts` con **dos formatos** | 53 922 en ISO (`2026-10-18 06:00:00`) y 40 como `19/10/2026 0:45` | Hay que parsear con formato explícito. Con `dayfirst` mal configurado, `01/10` se convierte en enero. |
| Duplicados exactos (estación, ts) | 250 | Un UPSERT con `ON CONFLICT` **falla** si la misma clave viene dos veces en el mismo lote (*"command cannot affect row a second time"*). Hay que deduplicar antes de escribir en Silver. |
| Lluvia negativa | 150 (mín. −5 mm) | Físicamente imposible → cuarentena. |
| Picos imposibles | 12 lecturas > 50 mm en 15 min (máx. **999**, código centinela) | Un solo 999 infla la lluvia acumulada de toda una subcuenca. |
| Temperatura imposible | 10 (−20 °C, 85 °C, 99,9 °C) | Valores centinela → cuarentena. |
| **Fechas futuras** | 12 lecturas de enero de 2027 | Si entran, **mueven la marca de agua al futuro** y desde entonces `?desde=` no traería ninguna lectura nueva. |
| Estación huérfana | `EST-099`: 96 lecturas de una estación que no existe en F4 | No se puede ubicar en ninguna subcuenca. |
| Huecos | 156 lecturas faltantes (53 604 de 53 760 esperadas, 18 al 31 de octubre) | `n_estaciones` en Gold debe reflejar cuántas estaciones reportaron realmente. |

### F4 · Estaciones

| Hallazgo | Cifra | Consecuencia en el diseño |
|---|---|---|
| `is_valid` dice que todo está bien | 40/40 geometrías válidas | **Una geometría válida no es una geometría correcta**: la validez topológica no detecta ubicaciones erróneas. |
| Estación en **(0,0)** | `EST-040` | Coordenada nula convertida en cero. |
| Estaciones **fuera de la cuenca** | `EST-038` y `EST-040` | La unión espacial las deja sin subcuenca. Su lluvia **se pierde** en Gold. |
| `activa` como 0/1 | 1 inactiva (`EST-030`) | Convertir a `BOOLEAN` en Silver y decidir si la estación inactiva cuenta en Gold. |

### F5 · Subcuencas

| Hallazgo | Cifra | Consecuencia en el diseño |
|---|---|---|
| CRS distinto a F4 | EPSG:4326 (grados) frente a EPSG:32617 (metros) | **Prueba hecha: la unión espacial sin reproyectar devuelve 0 coincidencias.** Tras reproyectar y reparar, las 38 estaciones dentro de la cuenca caen en exactamente una subcuenca (3 o 4 por subcuenca). |
| Geometría inválida | `SC-07` (autointersección) | `make_valid()` la repara, pero **la convierte en MultiPolygon**. Como `silver.subcuencas.geom` es `geometry(MultiPolygon, 32617)`, hay que forzar **todas** las geometrías a multi (`ST_Multi`) o la inserción falla. |
| `area_km2` no viene en la fuente | – | Se calcula en Silver, después de reproyectar: en grados el área no tiene sentido. Da entre 117 y 145 km² por subcuenca. |
| Nombre de clave recortado | `id_subcuen` | Renombrar a `id_subcuenca` en Silver. |

---

## 2. Boceto del flujo: fuente → Bronze → Silver → Gold (página 8)

La versión gráfica está en `evidencias/Boceto_Flujo_HidroDatos.png`, al final del notebook. El mapa de QGIS de la celda «Vista en QGIS» (`evidencias/qgis/act13_crs_original.png`) muestra por qué F4 y F5 necesitan reproyectarse antes de unirse.

**Versión para dibujar en el recuadro del cuaderno:**

```
 FUENTES                 BRONZE (crudo + columnas técnicas)      SILVER (limpio · validado · EPSG:32617)          GOLD (consumo)
 ────────────────        ─────────────────────────────────       ─────────────────────────────────────────       ──────────────────────────────
 F1 PostgreSQL     ─incr─▶ bronze.ordenes_trabajo (append)   ──▶ silver.ordenes_trabajo                    ─┐
 mant.ordenes_trabajo      updated_at > marca de agua            estado homologado (10 → 3)                   │
                                                                 DISTINCT ON id_orden · UPSERT                 ├─▶ gold.disponibilidad_
 F2 CSV            ─comp─▶ bronze.activos_catalogo (replace) ──▶ silver.activos                                │   activos_diaria
 activos_catalogo          snapshot semanal                      dedup id_activo (1 560 → 1 500)              ─┤   (fecha, activo, abiertas,
                                                                 tipo → tipo_activo (22 → 8)                   │    cerradas, horas fuera
                                                                                                               │    de servicio, subcuenca)
 F4 GeoPackage     ─comp─▶ bronze.estaciones (replace)      ──▶ silver.estaciones                           ──┤
 EPSG:32617                CRS original                          fuera de cuenca / (0,0) → cuarentena         │
                                                                 activa → BOOLEAN                              │
                                                                         │ unión espacial (ST_Within)          │
 F5 Shapefile      ─comp─▶ bronze.subcuencas (replace)      ──▶ silver.subcuencas  ◀────────┘                ──┤
 EPSG:4326                 CRS original                          to_crs(32617) · make_valid · ST_Multi         ├─▶ gold.lluvia_
                                                                 id_subcuen → id_subcuenca · area_km2          │   subcuenca_diaria
                                                                                                               │   (lluvia acumulada,
 F3 API REST       ─incr─▶ bronze.lecturas_api (append)     ──▶ silver.lecturas                             ──┘    nivel máx., n_estaciones,
 ?desde=último ts          todo como TEXTO                       coma decimal → punto · ts 2 formatos → ISO          geometría)
                                                                 dedup (estacion_id, ts) · UPSERT
                                                                 negativos / 999 / futuras / EST-099
                                                                       └──────▶ quarantine.lecturas_rechazadas

 Columnas técnicas en Bronze: _fuente · _fecha_ingesta · _id_ejecucion · _hash_registro
 Control: etl_control.watermark (ordenes_trabajo, lecturas_api) se actualiza solo si la carga termina con éxito
```

**Versión en diagrama** (GitHub la dibuja automáticamente):

```mermaid
flowchart LR
  subgraph FUENTES
    F1[F1 PostgreSQL<br/>mant.ordenes_trabajo]
    F2[F2 CSV<br/>activos_catalogo]
    F3[F3 API REST<br/>?desde=]
    F4[F4 GeoPackage<br/>EPSG:32617]
    F5[F5 Shapefile<br/>EPSG:4326]
  end
  subgraph BRONZE[BRONZE · crudo + columnas técnicas]
    B1[bronze.ordenes_trabajo<br/>append]
    B2[bronze.activos_catalogo<br/>replace]
    B3[bronze.lecturas_api<br/>append · texto]
    B4[bronze.estaciones<br/>replace]
    B5[bronze.subcuencas<br/>replace]
  end
  subgraph SILVER[SILVER · limpio · EPSG:32617]
    S1[silver.ordenes_trabajo<br/>estados 10→3 · UPSERT]
    S2[silver.activos<br/>dedup 1560→1500 · tipos 22→8]
    S3[silver.lecturas<br/>coma decimal · ts ISO · dedup]
    S4[silver.estaciones<br/>fuera de cuenca → cuarentena]
    S5[silver.subcuencas<br/>to_crs · make_valid · ST_Multi]
    Q[quarantine.lecturas_rechazadas]
  end
  subgraph GOLD
    G1[gold.disponibilidad_activos_diaria]
    G2[gold.lluvia_subcuenca_diaria]
  end
  F1 -- incremental updated_at --> B1 --> S1
  F2 -- completa --> B2 --> S2
  F3 -- incremental ?desde= --> B3 --> S3
  F4 -- completa --> B4 --> S4
  F5 -- completa --> B5 --> S5
  S3 -. rechazados .-> Q
  S1 --> G1
  S2 --> G1
  S4 -- unión espacial --> G1
  S3 --> G2
  S4 -- ST_Within --> G2
  S5 --> G2
```

**Cómo se arma cada producto Gold**

- `gold.disponibilidad_activos_diaria` = `silver.ordenes_trabajo` ⨝ `silver.activos` (por `id_activo`) ⨝ estación (`ubicacion_id = estacion_id`) ⨝ subcuenca (unión espacial). Se agrega por fecha y activo: órdenes abiertas y cerradas, y horas fuera de servicio (`fecha_cierre − fecha_apertura`).
- `gold.lluvia_subcuenca_diaria` = `silver.lecturas` ⨝ `silver.estaciones` ⨝ `silver.subcuencas` (`ST_Within`). Se agrega por fecha y subcuenca: `SUM(lluvia_mm)`, `MAX(nivel_m)`, `COUNT(DISTINCT estacion_id)` y la geometría de la subcuenca.
- **Idempotencia en Gold:** reemplazo de la partición por fecha (`DELETE` del día + `INSERT`, en una transacción), porque la clave es `(fecha, id_…)`.

---

## 3. Pregunta guía (página 8)

> **¿Qué hallazgo del perfilado le obliga a cambiar el diseño que imaginó antes de ver los datos?**

### Respuesta para el cuaderno

> El diseño previo (Actividad 1.2) suponía que las claves eran únicas y que una transformación simple bastaba: "F2 completa, reemplazar todo es simple e idempotente", UPSERT directo por clave en F3 y `UPPER(TRIM(estado))` en F1. El perfilado mostró que **las claves vienen duplicadas y los valores no son homogéneos**:
> - F2 tiene 60 `id_activo` repetidos, 15 con atributos distintos y sin fecha para decidir cuál vale.
> - F3 trae 250 lecturas duplicadas, que hacen fallar el `ON CONFLICT`.
> - `estado` tiene 10 variantes que `UPPER(TRIM)` deja en 5.
>
> Por eso el diseño cambia: se agrega un **paso explícito de deduplicación con regla de desempate** antes de cargar Silver, **tablas de homologación** (estado, tipo de activo) y una **zona de cuarentena**. En lo geoespacial, la unión espacial F4–F5 sin reproyectar dio **0 coincidencias**, la reparación de SC-07 produce un MultiPolygon y dos estaciones caen fuera de la cuenca. Reproyectar, reparar y validar la ubicación pasan a ser obligatorios en Silver.

### Para defenderla

1. **El cambio más importante es la deduplicación, porque rompe la idempotencia que se quería garantizar.**
   - En F2, "reemplazar todo" sigue siendo idempotente, pero **idempotentemente incorrecto**: se cargarían 1 560 filas donde hay 1 500 activos, o fallaría la clave primaria de `silver.activos`.
   - Para los 15 duplicados con diferencias hay que **definir una regla de desempate determinista** (por ejemplo, la versión con texto mejor normalizado, o la última del archivo) y documentarla. Si la regla no es determinista, dos ejecuciones podrían quedarse con versiones distintas, y eso ya no es idempotente.
   - En F3, el `INSERT … ON CONFLICT DO UPDATE` de PostgreSQL **aborta todo el lote** si la misma clave aparece dos veces en él. El código de apoyo del cuaderno usa `DISTINCT ON` justo por esto.
2. **Un "0 % de nulos" o un "0 geometrías inválidas" no significa dato correcto.**
   - F4 pasa todas las pruebas de `perfil()` y de `is_valid`, y aun así tiene una estación en (0,0) y dos fuera de la cuenca.
   - En F1 ocurre lo contrario: 12,9 % de nulos parece grave, pero la mayoría son legítimos (órdenes abiertas). El error real son las 1 238 cerradas sin fecha.
   - Conclusión: el perfil básico **es necesario pero no suficiente**. Hacen falta reglas de negocio, que son el contenido de la Sesión 2.
3. **Hay errores silenciosos que el diseño ingenuo no detectaría:**
   - `pd.to_numeric(errors="coerce")` convierte "0,8 mm" en nulo sin avisar.
   - Un `INNER JOIN` elimina las 120 órdenes con activos inexistentes y la lluvia de las estaciones fuera de la cuenca.
   - Lecturas de 2027 moverían la marca de agua al futuro y **la carga incremental dejaría de traer datos para siempre**.

   En todos los casos el pipeline "funciona" sin errores y entrega Gold incorrecto. Por eso se agregan cuarentena y conteos de control.
4. **Bronze también cambia.** Se pensaba cargar F3 con tipos numéricos, pero la coma decimal obliga a guardar texto en Bronze para no perder evidencia. Es la justificación práctica del enfoque ELT de la Actividad 1.2: con el crudo intacto, cuando se corrija la regla de parseo se reprocesa desde Bronze sin volver a llamar a la API.

---

## Insumo para el Laboratorio 1 (mapeo de transformaciones)

No va en el cuaderno de esta actividad: es el punto de partida de la tabla de la página 10 (Laboratorio 1).

| Objeto destino | Capa | Fuente(s) | Transformación aplicada | Clave / estrategia de carga |
|---|---|---|---|---|
| `silver.ordenes_trabajo` | Silver | `bronze.ordenes_trabajo` | Homologar `estado` (10 → ABIERTA / EN PROCESO / CERRADA); `fecha_cierre` nula si no está cerrada; marcar cierre < apertura | `id_orden` · UPSERT con `DISTINCT ON` |
| `silver.activos` | Silver | `bronze.activos_catalogo` | Dedup por `id_activo` con regla determinista; `tipo` → `tipo_activo` homologado (22 → 8); `fecha_instalacion` → DATE | `id_activo` · TRUNCATE + INSERT |
| `silver.lecturas` | Silver | `bronze.lecturas_api` | Coma → punto; `ts` en 2 formatos → TIMESTAMP ISO 8601; dedup; rangos (lluvia ≥ 0 y ≤ 50, temp −5 a 45); `ts` ≤ ahora; estación existente | `(estacion_id, ts)` · UPSERT; rechazados a cuarentena |
| `silver.estaciones` | Silver | `bronze.estaciones` | Validar dentro de la cuenca y ≠ (0,0); `activa` → BOOLEAN | `estacion_id` · TRUNCATE + INSERT |
| `silver.subcuencas` | Silver | `bronze.subcuencas` | `to_crs(32617)`; `make_valid`; `ST_Multi`; `id_subcuen` → `id_subcuenca`; `area_km2` calculada | `id_subcuenca` · TRUNCATE + INSERT |
| `gold.lluvia_subcuenca_diaria` | Gold | `silver.lecturas`, `silver.estaciones`, `silver.subcuencas` | `ST_Within` estación–subcuenca; `SUM` lluvia, `MAX` nivel, `COUNT DISTINCT` estaciones | `(fecha, id_subcuenca)` · reemplazo de partición por fecha |
| `gold.disponibilidad_activos_diaria` | Gold | `silver.ordenes_trabajo`, `silver.activos`, estaciones y subcuencas | Órdenes abiertas y cerradas, horas fuera de servicio por activo y día; `LEFT JOIN` para no perder órdenes huérfanas | `(fecha, id_activo)` · reemplazo de partición por fecha |
