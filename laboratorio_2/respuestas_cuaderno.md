# Laboratorio No. 2 · Respuestas para el cuaderno de trabajo

Tablas del cuaderno (páginas 14 a 16), en el mismo orden y formato, para copiarlas directamente.
Cada valor sale de la ejecución real de `laboratorio_2.ipynb`; la columna **Respaldo** indica dónde verlo.

**Estado:** ✅ lleno con resultados reales · 📝 definido y medido, falta confirmarlo con la implementación · ⏳ pendiente (paso en que se llena)

| Sección | Página | Estado |
|---|---|---|
| 1. Matriz de reglas de calidad | 14 | ✅ |
| 2. Validaciones geoespaciales implementadas | 15 | ✅ |
| 3. Zona de cuarentena | 15 | ✅ |
| 4. Reporte de calidad de datos | 16 | ✅ |
| 5. Decisión sobre el lote | 16 | ✅ |
| 6. Reflexión y hallazgos | 16 | ✅ |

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
| 16 | `geometry` (F4) | Geoespacial · dentro de la cuenca | `ST_Within`(estación, unión de F5) | Advertencia | Se conserva marcada; su lluvia no entra a Gold; aviso al productor | 1 (EST-038; EST-040 se cuenta en la fila 15) |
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

| Validación | Cómo se verifica | Registros afectados | Acción tomada |
|---|---|---|---|
| Validez de la geometría | GeoPandas `is_valid` + `explain_validity` sobre F5 en Bronze | 1 · SC-07 (autointersección en el borde este) | `make_valid` (`ST_MakeValid` en Silver): 4 partes, 124,53 km². La parte de 3,63 km² contenida en SC-08 se descarta → 3 partes, 120,90 km². Corregida |
| CRS esperado (EPSG:32617) | `crs.to_epsg()` de F4; F5 se reproyecta de 4326 a 32617 y se verifica el CRS final | 0 (en la simulación con F4 en EPSG:4326: 1 capa) | Si F4 llega en otro CRS, se retiene la capa: `silver.estaciones` conserva su última versión buena |
| Dentro del área de la cuenca | `within(unión de las subcuencas corregidas)` | 1 · EST-038, a 19,7 km del límite | Se conserva en Silver con sus lecturas; su lluvia no entra a Gold; aviso al productor |
| Solapamientos entre subcuencas | Intersección de áreas por pares (> 1 000 m²) | 2 · SC-07 × SC-08 (3,63 km²) y SC-07 × SC-11 (5,62 km²) | SC-08: es un pliegue de SC-07 que crea la reparación; la parte se descarta (corregido). SC-11: viene del dato original; se registra para que el productor decida. Ninguna estación en la zona: sin doble conteo en Gold |
| Coordenadas nulas o en (0,0) | `isna`, `is_empty`, `x == 0 and y == 0` | 1 · EST-040 en (0, 0), a 1 067 km de la cuenca | La estación queda en Silver sin geometría; sus 1 336 lecturas siguen en Silver; fuera de Gold hasta que se corrija la coordenada |

Todos los hallazgos quedan en `quarantine.geometrias_observadas` (capa, objeto, regla, severidad, detalle, acción, si se corrigió y la geometría original en WKT).

| Respaldo | Notebook |
|---|---|
| Diagnóstico de SC-07 | Paso 5 · tabla de las 4 partes de `make_valid` |
| Tabla de validaciones | Evidencia 5.1 |
| Hallazgos registrados | Evidencia 5.2 |
| Silver después de corregir | Evidencias 5.3 y 5.4 |
| Mapa | Evidencia 5.5 · `evidencias/Mapa_Validaciones_Geo.png` |
| F4 en otro CRS | Evidencia 5.6 |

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

Lote completo de F3 (primera ejecución con validación, `RUN_L2`) y capas F4 y F5. % calidad = válidos ÷ total × 100. **Válido = cumple las reglas críticas de la dimensión**; las advertencias (entre paréntesis) se informan y no restan.

| Dimensión | Regla(s) asociada(s) | Total registros | Válidos | % calidad | Umbral | Estado |
|---|---|---|---|---|---|---|
| Completitud | R02 (O01) | 53 712 | 53 512 | 99,63 % | ≥ 98 % | 🟢 Verde |
| Unicidad | R05 | 53 712 | 53 712 | 100,00 % | 100 % | 🟢 Verde |
| Validez de rangos | R01 · R06 · R09 · R10 (R11 · O02 · O03) | 53 712 | 53 528 | 99,66 % | ≥ 99 % | 🟢 Verde |
| Validez de formato | R03 (R07 · R08 · R12) | 53 712 | 53 712 | 100,00 % | ≥ 99 % | 🟢 Verde |
| Integridad referencial | R04 (O04) | 53 712 | 53 616 | 99,82 % | 100 % | 🟡 Amarillo |
| Oportunidad (frescura) | SLA del contrato 2.2 | — | — | < 0,01 h (≈ 6 s de latencia) | < 2 h | 🟢 Verde |
| Validez geoespacial | G01 · G02 · G03 (G04 · G05) | 52 | 51 | 98,08 % | 100 % | 🟡 Amarillo |

Notas:
- **Total registros:** 53 962 lecturas recibidas, menos 250 copias exactas = 53 712 lecturas distintas. Unicidad se mide después de descartar las copias, como pide el contrato; solo fallaría un conflicto de contenido (no hubo).
- **Validez de rangos:** 162 de lluvia fuera de 0–200, 12 con fecha futura y 10 con temperatura centinela (184 lecturas).
- **Integridad referencial:** las 96 lecturas de EST-099, que no está en el catálogo F4.
- **Validez geoespacial:** 40 estaciones + 12 subcuencas. SC-07 se corrige en Silver y cuenta como válida; EST-040 (coordenada en (0, 0)) no se puede corregir.
- **Oportunidad:** se mide la latencia del pipeline, porque el dataset es un histórico simulado de octubre de 2026 y la antigüedad del dato daría semanas por diseño.
- **Advertencias registradas:** 80 de F3 (40 fechas dd/mm/aaaa, 40 con coma decimal) y, en F1, 1 238 órdenes cerradas sin fecha de cierre, 52 con cierre anterior a la apertura, 40 con costo negativo y 93 de activos fuera del catálogo.
- El reporte de cada ejecución se guarda en `etl_control.reporte_calidad` (notebook, evidencias 6.1 y 6.3).

---

## 5. Decisión sobre el lote (página 16)

☐ Publicar en Gold  ☒ **Publicar con advertencia**  ☐ Retener el lote

**Justificación:** ninguna dimensión queda en rojo. Completitud, unicidad, rangos, formato y oportunidad cumplen su umbral. Dos quedan en **amarillo**, a menos de 2 puntos del 100 %:
- **Integridad referencial (99,82 %):** las 96 lecturas de EST-099, estación fuera del catálogo.
- **Validez geoespacial (98,08 %):** EST-040 con coordenada (0, 0).

Las dos fallas están aisladas: las 96 lecturas están en cuarentena y EST-040 queda sin geometría, así que ninguna entra a los indicadores Gold. El lote se publica **marcado con advertencia** (`etl_control.decision_lote`) y se avisa al productor. Cuando el catálogo incluya EST-099 y EST-040 tenga su coordenada, las lecturas se reprocesan desde cuarentena y el reporte puede quedar todo en verde.

La decisión la toma el pipeline (tarea `reporte_calidad`, entre Silver y Gold). Con un rojo no construye Gold y no mueve la marca de agua. Se comprobó con dos casos:
- un lote con 6 % de lluvia nula (completitud 93,95 %);
- F4 entregada en EPSG:4326 (validez geoespacial 23 %).

En ambos el lote se retuvo y Gold quedó idéntico (evidencias 6.4, 6.5 y 5.6).

---

## 6. Reflexión y hallazgos (página 16)

**¿Qué errores de calidad aparecieron con mayor frecuencia?**

| # | Error | Fuente · regla | Registros | Patrón |
|---|---|---|---|---|
| 1 | Orden CERRADA sin fecha de cierre | F1 · O01 | 1 238 | En los tres tipos de mantenimiento (preventivo, correctivo, inspección) |
| 2 | Lluvia nula | F3 · R02 | 200 | Huecos sueltos en 39 estaciones: fallas de transmisión, no una estación caída |
| 3 | Lluvia fuera de rango | F3 · R01 | 162 | 150 negativas (−0,5 a −5,0: calibración o resta de acumulados) y 12 centinelas (350, 999) |
| 4 | Estación fuera del catálogo | F3 · R04 | 96 | Todas de EST-099 en un solo día (24-oct) |
| 5 | Activo fuera del catálogo | F1 · O04 | 93 | Órdenes de activos que no están en F2 |
| 6 | Formato de fecha y coma decimal | F3 · R07, R08 | 40 + 40 | `dd/mm/aaaa` y `0,8`; se normalizan en Silver |
| 7 | Fecha futura | F3 · R06 | 12 | Lecturas de 2027: relojes adelantados |
| 8 | Temperatura centinela | F3 · R09 | 10 | −20, 85 y 99,9 en 9 estaciones |
| 9 | Geometrías | F4 · G03, G04 · F5 · G01, G05 | 5 | Autointersección de SC-07 (invade SC-08 y SC-11), EST-040 en (0, 0), EST-038 fuera de la cuenca |

En F3, el problema dominante son los **valores imposibles o ausentes en la medición misma** (nulos, negativos, centinelas): 372 de las 480 lecturas en cuarentena.

**¿Qué mejora propondría al productor del dato para evitarlos en origen?**
1. **Validar en el registrador o en la API antes de publicar**, con el contrato de la Actividad 2.2. La lluvia debe estar entre 0 y 200, y un dato faltante debe enviarse como **nulo, nunca como centinela** (999, −20, 85, 99,9). Un centinela parece un dato real; un nulo honesto se detecta.
2. **Calibrar y mantener los pluviómetros** que reportan lluvia negativa. La cuarentena da la lista por estación para priorizar.
3. **Dar de alta la estación en el catálogo F4 antes de que transmita** (EST-099), con un flujo que lo obligue.
4. **Sincronizar el reloj de los registradores por NTP**, para que no haya lecturas con fecha futura.
5. **Usar un único formato de salida en la API:** ISO 8601 y punto decimal.
6. **Revisar F4 y F5 antes de exportar:**
   - validar la topología (`ST_IsValid`, sin solapamientos entre subcuencas);
   - rechazar puntos en (0, 0);
   - fijar EPSG:32617 en el contrato de exportación;
   - resolver con hidrología a qué subcuenca pertenecen los 5,62 km² que comparten SC-07 y SC-11.
7. **En el sistema de mantenimiento (F1):** hacer obligatoria la fecha de cierre al pasar una orden a CERRADA, y no aceptar costos negativos ni activos fuera del catálogo F2.

La cuarentena (`quarantine.lecturas_rechazadas`) y el registro geoespacial (`quarantine.geometrias_observadas`) le dan al productor la lista exacta de lo que debe corregir, con la regla incumplida y el valor original. Cuando corrija, el reproceso del Paso 4 recupera esos registros sin cargar el lote otra vez.
