# Laboratorio No. 2 · Respuestas para el cuaderno de trabajo

Tablas del cuaderno (páginas 14 a 16), en el mismo orden y formato, para copiarlas directamente.
Cada valor sale de la ejecución real de `laboratorio_2.ipynb`; la columna **Respaldo** indica dónde verlo.

**Estado:** ✅ lleno con resultados reales · 📝 definido y medido, falta confirmarlo con la implementación · ⏳ pendiente (paso en que se llena)

| Sección | Página | Estado |
|---|---|---|
| 1. Matriz de reglas de calidad | 14 | ✅ (N.º fallas de F3 confirmado por Pandera; F1, F4 y F5 se confirman en los pasos 5 y 6) |
| 2. Validaciones geoespaciales implementadas | 15 | ⏳ Paso 5 |
| 3. Zona de cuarentena | 15 | ✅ |
| 4. Reporte de calidad de datos | 16 | ⏳ Paso 6 |
| 5. Decisión sobre el lote | 16 | ⏳ Paso 6 |
| 6. Reflexión y hallazgos | 16 | ⏳ Paso 6 |

---

## 1. Matriz de reglas de calidad (página 14)

> *Complete la matriz con al menos 8 reglas, de las cuales 2 deben ser geoespaciales, usando como base el contrato de datos de la Actividad 2.2.*

**21 reglas:** 12 de lecturas (F3), 5 geoespaciales (F4 y F5) y 4 de órdenes (F1). **11 críticas y 10 advertencias.** Las filas 1 y 2 son los ejemplos del cuaderno.

| # | Campo | Tipo de validación | Criterio de aceptación | Severidad | Acción si falla | N.º fallas |
|---|---|---|---|---|---|---|
| 1 | `lluvia_mm` (F3) | Rango | 0 ≤ `lluvia_mm` ≤ 200 por intervalo de 15 min | Crítica | Cuarentena | 162 |
| 2 | `geometry` (F5) | Geoespacial | Geometría válida y CRS = EPSG:32617 | Crítica | `make_valid()`; si falla, cuarentena | 1 |
| 3 | `lluvia_mm` (F3) | Completitud | No nula (campo obligatorio del contrato) | Crítica | Cuarentena | 200 |
| 4 | `estacion_id` (F3) | Formato | Cumple `^EST-\d{3}$` | Crítica | Cuarentena | 0 |
| 5 | `estacion_id` (F3) | Integridad referencial | Existe en el catálogo F4 cargado en la misma ejecución | Crítica | Cuarentena y aviso al productor | 96 |
| 6 | `(estacion_id, ts)` (F3) | Unicidad | Una sola lectura por estación e instante | Crítica | Copia exacta: se conserva una · contenido distinto: cuarentena | 250 |
| 7 | `ts` (F3) | Rango temporal | `ts` ≤ momento de la carga | Crítica | Cuarentena · no mueve la marca de agua | 12 |
| 8 | `ts` (F3) | Formato | ISO 8601; `dd/mm/aaaa h:mm` se normaliza; otro formato es crítico | Advertencia | Normalizar en Silver y registrar | 40 |
| 9 | `lluvia_mm` (F3) | Formato | Número con punto decimal | Advertencia | Normalizar la coma en Silver y registrar | 40 |
| 10 | `temp_c` (F3) | Rango | 10 ≤ `temp_c` ≤ 45 · admite nulo | Crítica | Cuarentena | 10 |
| 11 | `nivel_m` (F3) | Rango | 0 ≤ `nivel_m` ≤ 10 · admite nulo | Crítica | Cuarentena | 0 |
| 12 | `lluvia_mm` (F3) | Rango (evento extremo) | `lluvia_mm` ≤ 50 por intervalo | Advertencia | Pasa a Silver y se registra para revisión | 0 |
| 13 | `ts` (F3) | Formato (granularidad) | Minutos ∈ {00, 15, 30, 45} y segundos = 00 | Advertencia | Pasa a Silver y se registra | 0 |
| 14 | `geometry` (F4) | Geoespacial · CRS | CRS de origen = EPSG:32617 | Crítica | Detener la carga de F4 | 0 |
| 15 | `geometry` (F4) | Geoespacial · coordenadas | Punto no nulo, no vacío y distinto de (0, 0) | Crítica | Cuarentena de la estación; sus lecturas pasan con advertencia | 1 |
| 16 | `geometry` (F4) | Geoespacial · dentro de la cuenca | `ST_Within`(estación, unión de F5) | Advertencia | Se conserva marcada; su lluvia no entra a Gold; aviso al productor | 2 |
| 17 | `geometry` (F5) | Geoespacial · solapamiento | Las subcuencas no se solapan | Advertencia | Se registra el par y el área; revisión con el productor | 2 |
| 18 | `fecha_cierre` (F1) | Completitud condicional | Si `estado = CERRADA`, `fecha_cierre` no nula | Advertencia | Pasa a Silver y se registra | 1 238 |
| 19 | `fecha_cierre` (F1) | Consistencia | `fecha_cierre` ≥ `fecha_apertura` | Advertencia | Pasa a Silver; no suma horas fuera de servicio | 52 |
| 20 | `costo` (F1) | Rango | `costo` ≥ 0 | Advertencia | Pasa a Silver y se registra | 40 |
| 21 | `id_activo` (F1) | Integridad referencial | Existe en `silver.activos` (F2) | Advertencia | Pasa a Silver con `tipo_activo` nulo; aviso al productor | 93 |

**Equivalencia con los identificadores del código** (`hidrodatos/reglas.py`): filas 1–13 → R01, G01, R02, R03, R04, R05, R06, R07, R08, R09, R10, R11, R12 · filas 14–17 → G02, G03, G04, G05 · filas 18–21 → O01, O02, O03, O04.

**Impacto de las críticas en F3:** 480 de 53 712 lecturas distintas irían a cuarentena (162 + 200 + 96 + 12 + 10, sin registros con dos fallas a la vez). Quedan válidas el **99,11 %**, por encima del criterio de aceptación del contrato (≥ 98 %).

| Respaldo | Notebook |
|---|---|
| Matriz | Paso 1 · `reglas.matriz()` |
| N.º fallas | Evidencia 1.1 · línea base sobre Bronze · Evidencia 3.2 · Pandera da las mismas cifras en las 12 reglas de F3 |
| Severidad e impacto | Paso 2 · Evidencia 2.1 |

---

## 2. Validaciones geoespaciales implementadas (página 15)

⏳ Se llena en el Paso 5. Hallazgos de la línea base, para orientar la implementación:

| Validación | Cómo se verifica | Registros afectados | Acción tomada |
|---|---|---|---|
| Validez de la geometría | ⏳ | 1 (SC-07, autointersección) | ⏳ |
| CRS esperado (EPSG:32617) | ⏳ | 0 | ⏳ |
| Dentro del área de la cuenca | ⏳ | 2 (EST-038 a 19,7 km; EST-040) | ⏳ |
| Solapamientos entre subcuencas | ⏳ | 2 pares (SC-07 × SC-08: 3,6 km²; SC-07 × SC-11: 5,6 km²) | ⏳ |
| Coordenadas nulas o en (0,0) | ⏳ | 1 (EST-040 en (0, 0)) | ⏳ |

---

## 3. Zona de cuarentena (página 15)

> *Registros rechazados: ___ · Causas principales: ___ · ¿Cómo se reprocesan una vez corregidos? ___*

**Registros rechazados:** 480 (de 53 962 lecturas del lote; además se descartaron 250 copias exactas, que no son rechazos).

**Causas principales:** lluvia nula (200) · lluvia fuera de rango (162: 150 negativas y 12 picos de 350, 512 y 999 mm) · estación inexistente EST-099 (96) · fecha futura (12) · temperatura centinela −20, 85 y 99,9 °C (10).

**¿Cómo se reprocesan una vez corregidos?** El registro corregido vuelve a entrar al pipeline como un lote nuevo de F3 (`pipeline.reprocesar_cuarentena`): pasa por la misma validación y, si cumple, llega a Silver y Gold, que recalcula solo los días afectados. El original queda en la tabla marcado como reprocesado, con la fecha y la ejecución del reproceso. Si vuelve a fallar, sigue pendiente. Ejemplo ejecutado: las 10 temperaturas centinela se corrigieron a `null` (el contrato dice que, si el sensor no mide, se envía `null`) y salieron de cuarentena; las 12 lecturas de 2027 no tienen corrección posible y siguen pendientes.

**Tabla `quarantine.lecturas_rechazadas`:** registro original (JSONB), regla, motivo, `_id_ejecucion` y fecha, como pide el cuaderno, más `_hash_registro`, `estacion_id`, `ts`, `ultima_ejecucion`, `veces_recibido`, `fecha_reproceso` y `reprocesado_en`.

| Respaldo | Notebook |
|---|---|
| Estructura de la tabla | Evidencia 4.1 |
| Registros en cuarentena (un ejemplo por regla) | Evidencia 4.2 |
| Resumen por regla | Evidencia 4.3 |
| Conciliación Bronze = descartadas + cuarentena + Silver | Evidencia 4.4 |
| Idempotencia (segunda ejecución y reintento) | Evidencia 4.7 |
| Reproceso | Evidencia 4.8 |

---

## 4. Reporte de calidad de datos (página 16)

⏳ Se llena en el Paso 6.

| Dimensión | Regla(s) asociada(s) | Total registros | Válidos | % calidad | Umbral | Estado |
|---|---|---|---|---|---|---|
| Completitud | | | | | ≥ 98 % | |
| Unicidad | | | | | 100 % | |
| Validez de rangos | | | | | ≥ 99 % | |
| Validez de formato | | | | | ≥ 99 % | |
| Integridad referencial | | | | | 100 % | |
| Oportunidad (frescura) | | | | | < 2 h | |
| Validez geoespacial | | | | | 100 % | |

---

## 5. Decisión sobre el lote (página 16)

⏳ Se llena en el Paso 6.

---

## 6. Reflexión y hallazgos (página 16)

⏳ Se llena en el Paso 6.
