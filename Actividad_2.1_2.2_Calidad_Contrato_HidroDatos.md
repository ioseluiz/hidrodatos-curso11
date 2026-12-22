# Actividades 2.1 y 2.2 · Calidad de datos y contrato de la fuente F3
Curso 11 · Procesos ETL/ELT Avanzados y Calidad de Datos · Sesión 2
Caso integrador: HidroDatos · Formativas

| Actividad | Modalidad | Tiempo | Insumo |
|---|---|---|---|
| 2.1 · Caza de errores en un lote de lecturas | Parejas | 35 min | `Recursos-Cuaderno-de-trabajo/01-Datasets/F3_lecturas_api/muestra_actividad_2_1.csv` |
| 2.2 · Contrato de datos de la fuente F3 | Equipos · revisión entre pares | 35 min | Hoja `2.2 Contrato` de `Plantillas_HidroDatos_Curso11.xlsx` y `contrato_datos_lecturas.yaml` |

> Las dimensiones de calidad usan los mismos nombres que el **reporte de calidad del Laboratorio No. 2** (completitud, unicidad, validez de rangos, validez de formato, integridad referencial, oportunidad y validez geoespacial). Así, cada error de la 2.1 se convierte en una regla del contrato (2.2) y la regla se convierte en un indicador del reporte (Lab. 2).

---

# Actividad 2.1 · Caza de errores en un lote de lecturas

## 1. Lote analizado

| # | estacion_id | ts | lluvia_mm | nivel_m | temp_c |
|---|---|---|---|---|---|
| 1 | EST-014 | 2026-10-03 08:00 | 12.4 | 3.21 | 27.5 |
| 2 | EST-014 | 2026-10-03 08:00 | 12.4 | 3.21 | 27.5 |
| 3 | EST-022 | 2026-10-03 08:15 | **-4.0** | 2.95 | 26.9 |
| 4 | EST-031 | 2026-10-03 08:15 | ***(vacío)*** | 1.88 | 28.1 |
| 5 | **EST-099** | 2026-10-03 08:30 | 0.0 | 2.10 | 27.0 |
| 6 | EST-007 | **2027-01-15 09:00** | 3.2 | 2.40 | 26.4 |
| 7 | EST-018 | **03/10/2026 8:45** | **7,5** | 2.77 | 27.3 |
| 8 | EST-025 | 2026-10-03 08:45 | **512.0** | 2.60 | **85.0** |

Nota del cuaderno: la estación EST-099 no existe en el catálogo F4.

## 2. Tabla del cuaderno (para copiar)

| # | Problema detectado | Dimensión de calidad | Regla de validación propuesta |
|---|---|---|---|
| 1 | Ninguno (registro de referencia) | — | — |
| 2 | **Duplicado exacto** del registro 1: misma `estacion_id` y mismo `ts`, con los mismos valores. | **Unicidad** | Clave única `(estacion_id, ts)`. Si los valores son idénticos, se conserva una copia y se descarta la otra (no es un rechazo). Si los valores difieren, es un conflicto y ambas copias van a cuarentena. |
| 3 | **Lluvia negativa** (`-4.0` mm). La lluvia no puede ser negativa: es una falla del sensor o un error de transmisión. | **Validez de rangos** | `0 ≤ lluvia_mm ≤ 200` (mm por intervalo de 15 min). **Crítica**: el registro va a cuarentena. |
| 4 | **`lluvia_mm` vacío** en un campo obligatorio. El registro no sirve para la lluvia acumulada de la subcuenca. | **Completitud** | `lluvia_mm IS NOT NULL`. **Crítica**: va a cuarentena. Indicador del lote: completitud ≥ 98 %. |
| 5 | **Estación inexistente**: `EST-099` cumple el patrón `EST-###` pero no está en el catálogo F4. En Gold la lluvia quedaría sin subcuenca o se perdería en el `JOIN`. | **Integridad referencial** | `estacion_id` debe existir en `silver.estaciones` (F4). **Crítica**: va a cuarentena y se avisa al productor, porque puede ser una estación nueva aún no catalogada. |
| 6 | **Fecha futura**: `2027-01-15 09:00` en un lote del 3 de octubre de 2026. Una lectura no puede ser posterior al momento de la carga. | **Validez de rangos** (temporal) | `ts ≤ now()` y `ts` dentro de la ventana del lote (en este caso, `2026-10-03`). **Crítica**: va a cuarentena. Si se carga, mueve la marca de agua al año 2027 y la siguiente extracción incremental (`?desde=`) **omite todas las lecturas reales**. |
| 7 | **Dos errores de formato**: (a) `ts` en formato `dd/mm/aaaa h:mm` en lugar de ISO 8601; (b) `lluvia_mm` con **coma decimal** (`7,5`). Los datos son correctos, pero el formato no lo es. | **Validez de formato** | `ts` cumple `^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2})?$` y `lluvia_mm` cumple `^\d+(\.\d+)?$`. **Advertencia**: el error se puede corregir. En Silver se normaliza (`03/10/2026 8:45` → `2026-10-03 08:45`; `7,5` → `7.5`), el registro pasa y la corrección queda registrada. |
| 8 | **Dos valores fuera de rango** en el mismo registro: `lluvia_mm = 512` mm en 15 min (físicamente imposible) y `temp_c = 85` °C. Que fallen dos sensores a la vez apunta a una falla de la estación o del datalogger. | **Validez de rangos** | `0 ≤ lluvia_mm ≤ 200` y `10 ≤ temp_c ≤ 45`. **Crítica**: va a cuarentena. Con validación *lazy* se reportan **las dos** reglas incumplidas, no solo la primera. |

## 3. Por qué cada decisión

- **Registro 2: descartar, no rechazar.** Es la misma medición enviada dos veces, típico de un reintento de la API. No hay información que perder, así que se deduplica (`DISTINCT ON (estacion_id, ts)` en Silver o `unique=["estacion_id","ts"]` en Pandera). En el perfil completo de F3 hay **250** duplicados de este tipo.
- **Registro 6: el error más peligroso del lote.** Además de ser un dato inválido, contamina el **control de carga**: la marca de agua se calcula como `MAX(ts)`, y una sola fecha futura congela la carga incremental hasta 2027. Por eso la regla `ts ≤ now()` debe aplicarse **antes** de actualizar la marca de agua. En F3 completo hay **12** lecturas con fecha futura.
- **Registro 7: advertencia, no crítica.** El formato `03/10/2026` podría leerse como 3 de octubre o 10 de marzo. Se interpreta como `dd/mm/aaaa` por dos razones: el lote es del 3 de octubre y el resto de F3 usa ese orden (`19/10/2026 0:45` solo es válido como día/mes). Es una regla de **normalización** con trazabilidad: se corrige y se registra. Si `lluvia_mm` se convirtiera con `astype(float)` o `errors="coerce"`, el `7,5` se volvería nulo **sin avisar** (hay 40 casos en F3).
- **Registro 8: la lluvia de 512 mm se nota; la temperatura de 85 °C también importa.** La lluvia alteraría el `SUM` de la subcuenca en Gold. La temperatura sola no cambia Gold, pero confirma que **toda la lectura** está corrupta. Por eso va a cuarentena el registro completo, no solo el campo.
- **Registro 5: integridad referencial antes de Gold.** `gold.lluvia_subcuenca_diaria` asigna cada estación a una subcuenca con `ST_Within`. Si EST-099 llega a Silver, un `INNER JOIN` la elimina en silencio y un `LEFT JOIN` produce lluvia sin subcuenca. Ninguno de los dos casos debe ocurrir sin quedar registrado.

## 4. Resultado del lote

| Resultado | Registros | Cantidad |
|---|---|---|
| Pasa a Silver sin observaciones | 1 | 1 |
| Pasa a Silver con advertencia (normalizado) | 7 | 1 |
| Descartado por duplicado exacto | 2 | 1 |
| A cuarentena (regla crítica) | 3, 4, 5, 6, 8 | 5 |

**Válidos: 2 de 8 = 25 %.** El umbral es ≥ 98 %, así que el lote **se retiene**: no se publica en Gold y se notifica al productor. La muestra se construyó a propósito con un error por fila; en el lote diario real de F3 (≈ 3 850 lecturas) la proporción de errores es menor al 1 %.

## 5. Las reglas expresadas en código (base para el Laboratorio 2)

```python
import pandas as pd
import pandera as pa
from pandera import Column, Check

esquema_lecturas = pa.DataFrameSchema({
    "estacion_id": Column(str, [Check.str_matches(r"^EST-\d{3}$"),
                                Check.isin(estaciones_f4)]),          # reg. 5
    "ts":          Column("datetime64[ns]", [
                       Check.le(pd.Timestamp.now()),                    # reg. 6
                       Check(lambda s: s.dt.minute.isin([0, 15, 30, 45]),
                             error="ts no es múltiplo de 15 min")]),
    "lluvia_mm":   Column(float, Check.in_range(0, 200), nullable=False),  # reg. 3, 4, 8
    "nivel_m":     Column(float, Check.in_range(0, 10),  nullable=True),
    "temp_c":      Column(float, Check.in_range(10, 45), nullable=True),   # reg. 8
}, unique=["estacion_id", "ts"])                                         # reg. 2
```

La normalización del registro 7 (formato de `ts` y coma decimal) va **antes** de esta validación, en el paso de tipificación de Silver (`laboratorio_1/sql/04c_silver_lecturas.sql`). Si se validara después, el registro ya habría perdido su valor original.

---

# Actividad 2.2 · Contrato de datos de la fuente F3

Un contrato de datos fija lo que el **productor** se compromete a entregar y lo que el **consumidor** puede esperar. Los valores de este contrato salen del **perfil real de F3** (`lecturas_api.csv`, 53 962 lecturas del 18 al 31 de octubre de 2026), no de supuestos:

| Medida en F3 | Valor observado | Uso en el contrato |
|---|---|---|
| Estaciones | 40 válidas (EST-001 a EST-040) + EST-099 inexistente | Integridad referencial |
| Lecturas por día | 3 765 – 3 946 (esperado 40 × 96 = **3 840**) | Volumen esperado |
| `lluvia_mm` | p99 = 9,4 mm · p99,9 = 13,3 mm · 150 negativos · 12 picos (máx. 999) · 200 nulos · 40 con coma | Rango y completitud |
| `nivel_m` | 1,44 – 4,30 m · sin nulos | Rango |
| `temp_c` | p0,1 = 21,8 °C · p99,9 = 31,2 °C · valores centinela −20 y 99,9 | Rango |
| `ts` | 2 formatos (ISO y `dd/mm/aaaa h:mm`) · 12 fechas futuras · 250 duplicados | Formato, validez temporal y unicidad |

## 1. Elementos del contrato (tabla del cuaderno)

| Elemento del contrato | Definición del equipo |
|---|---|
| **Dataset / versión** | `lecturas_hidromet` · **v1.0** |
| **Productor (propietario del dato)** | Unidad de Hidrometeorología de HidroDatos, dueña de la red de 40 estaciones y de la API de telemetría (`GET /lecturas`). Es responsable del dato en origen: calibración de sensores, formato y disponibilidad de la API. |
| **Consumidores** | (1) Equipo de Ingeniería de Datos: pipeline ELT (`bronze.lecturas_api` → `silver.lecturas`). (2) `gold.lluvia_subcuenca_diaria`, que alimenta el tablero de operaciones. (3) Analistas de mantenimiento, que cruzan la lluvia con las órdenes de trabajo (F1) y la disponibilidad de activos. |
| **Frescura (SLA)** | Las lecturas del día D están completas en la API a las **05:00 del día D+1**. El lote se publica en Gold **antes de las 06:00** (1 h desde la extracción, dentro del umbral de *oportunidad* del Lab. 2, < 2 h). Retraso máximo de una lectura en llegar a la API: 30 min. |
| **Volumen esperado por lote** | **3 840 lecturas por día** (40 estaciones × 96 intervalos de 15 min). Rango aceptado: **3 650 – 4 030** (± 5 %). Por debajo, faltan estaciones o intervalos; por encima, probablemente hay duplicados. Cada estación debe aportar entre 91 y 96 lecturas. |
| **Criterio de aceptación del lote** | El lote se acepta si se cumplen las cuatro condiciones: (1) el esquema coincide (campos, tipos y nombres). (2) El volumen está dentro del rango. (3) Hay **≥ 98 % de registros válidos** (sin reglas críticas incumplidas). (4) Los indicadores por dimensión cumplen sus umbrales: completitud ≥ 98 %, unicidad 100 % tras deduplicar, validez de rangos ≥ 99 %, validez de formato ≥ 99 %, integridad referencial 100 % en lo publicado, oportunidad < 2 h. |
| **Acción si se incumple** | **Por registro:** si falla una regla crítica, el registro va a `quarantine.lecturas_rechazadas` (registro original, regla, motivo, `_id_ejecucion`, fecha). Si falla una advertencia, el registro pasa a Silver y queda registrado. **Por lote:** en **verde**, se publica en Gold. En **amarillo** (hasta 2 puntos bajo el umbral), se publica con advertencia en el tablero. En **rojo**, o si el esquema o el volumen no cumplen, se **retiene el lote**: Gold conserva el último día válido, se alerta al productor y al responsable de datos, y la marca de agua **no avanza**. Una vez corregido en origen, se vuelve a extraer con `?desde=` y la carga idempotente (UPSERT por `estacion_id, ts`) evita duplicados. |
| **Canal de comunicación de cambios** | Aviso con **10 días hábiles** de anticipación mediante un ticket en la mesa de ayuda de datos y un mensaje en el canal del equipo de datos. El contrato está versionado en Git (`contrato_datos_lecturas.yaml`) y cada cambio se registra en la bitácora. **Agregar** un campo opcional es compatible y sube la versión menor (v1.1). **Renombrar, quitar o cambiar el tipo** de un campo rompe la compatibilidad: exige v2.0 y un período de convivencia de las dos versiones. |

## 2. Esquema acordado (tabla del cuaderno)

| Campo | Tipo | ¿Obligatorio? | Dominio / rango válido | Descripción |
|---|---|---|---|---|
| `estacion_id` | texto (7) | Sí | Patrón `EST-###` y existente en F4 | Identificador de la estación |
| `ts` | timestamp ISO 8601 (`AAAA-MM-DDTHH:MM:SS`), hora local de Panamá (UTC−5, sin horario de verano) | Sí | `ts ≤ now()`; minutos ∈ {00, 15, 30, 45} y segundos = 00; dentro de la ventana del lote (día D). `(estacion_id, ts)` es **único**. | Fin del intervalo de 15 minutos al que corresponde la lectura |
| `lluvia_mm` | decimal (6,1), con **punto** decimal | Sí | **Crítica:** 0 ≤ `lluvia_mm` ≤ 200. **Advertencia:** > 50 (evento extremo, se revisa). No se admiten códigos centinela (999). | Lluvia acumulada en el intervalo de 15 minutos, en milímetros |
| `nivel_m` | decimal (5,2) | No | **Crítica:** 0 ≤ `nivel_m` ≤ 10. **Advertencia:** variación > 1 m respecto a la lectura anterior de la misma estación. Si el sensor no mide, se envía `null` (nunca 0 ni −1). | Nivel del cauce o embalse en metros sobre el cero de la regla limnimétrica |
| `temp_c` | decimal (4,1) | No | **Crítica:** 10 ≤ `temp_c` ≤ 45. Se rechazan los centinelas (−20, 99,9). Si el sensor no mide, se envía `null`. | Temperatura del aire en grados Celsius |

**Clave única:** `(estacion_id, ts)`.

### Por qué esos umbrales

- **`lluvia_mm` ≤ 200 como regla crítica y > 50 como advertencia.** El límite de 200 mm es el del cuaderno (matriz del Lab. 2). Separa lo **imposible**, como 512 o 999, de lo **extremo pero posible**: un aguacero tropical intenso. En F3 el p99,9 es 13,3 mm, así que una lectura > 50 mm es muy rara. Merece revisión, pero no debe borrarse: perder un evento extremo real sería peor que publicarlo con advertencia. *En la Actividad 1.3 se usó 50 mm como tope crítico. Este contrato lo ajusta al valor del cuaderno y deja 50 como advertencia.*
- **`temp_c` entre 10 y 45 °C.** Es el rango del código de apoyo del cuaderno y es amplio para Panamá: el dato real va de 21,8 a 31,2 °C. Así acepta estaciones de altura sin dejar pasar los centinelas −20 y 99,9.
- **`nivel_m` y `temp_c` opcionales.** No todas las estaciones tienen limnímetro o termómetro. Un `null` explícito es preferible a un 0 inventado, porque el 0 es un nivel válido. **Implicación para el Lab. 2:** en Pandera hay que declarar `nullable=True` en estos dos campos. El código de apoyo del cuaderno omite ese parámetro, y por defecto Pandera **rechaza** los nulos.
- **`lluvia_mm` obligatorio.** Es el insumo directo del indicador Gold (`SUM` por subcuenca). Un nulo no se puede imputar como 0 sin sesgar el acumulado.

## 3. Contrato en YAML (completa los `TODO` de `contrato_datos_lecturas.yaml`)

```yaml
dataset: lecturas_hidromet
version: "1.0"
descripcion: Lecturas hidrometeorológicas cada 15 minutos de las estaciones de la cuenca (fuente F3, API REST).

productor:
  sistema: API de telemetría hidrometeorológica
  responsable: Unidad de Hidrometeorología (dueña de la red de 40 estaciones)
  contacto: mesa de ayuda de datos · canal del equipo de datos

consumidores:
  - gold.lluvia_subcuenca_diaria (tablero de operaciones)
  - silver.lecturas (pipeline ELT · Ingeniería de Datos)
  - analistas de mantenimiento (cruce lluvia × órdenes de trabajo F1)

entrega:
  mecanismo: API REST · GET /lecturas?desde=&pagina=&limite=
  frecuencia: diaria, 05:00
  carga: incremental por marca de agua (campo ts)
  frescura_sla: "día D completo en la API a las 05:00 de D+1; publicado en Gold antes de las 06:00 (1 h; umbral de oportunidad < 2 h)"
  volumen_esperado_por_lote: "3 840 lecturas/día (40 × 96); aceptado 3 650 – 4 030; 91 – 96 por estación"

esquema:
  - campo: estacion_id
    tipo: string
    obligatorio: true
    regla: "patrón ^EST-[0-9]{3}$ y existente en silver.estaciones"
  - campo: ts
    tipo: timestamp (ISO 8601, hora local de Panamá)
    obligatorio: true
    regla: "no futura; múltiplo de 15 minutos"
  - campo: lluvia_mm
    tipo: decimal(6,1)
    obligatorio: true
    regla: "crítica: 0 <= lluvia_mm <= 200; advertencia: > 50; punto decimal; sin centinelas (999)"
  - campo: nivel_m
    tipo: decimal(5,2)
    obligatorio: false
    regla: "crítica: 0 <= nivel_m <= 10; advertencia: salto > 1 m vs. lectura anterior de la estación; null si no mide"
  - campo: temp_c
    tipo: decimal(4,1)
    obligatorio: false
    regla: "crítica: 10 <= temp_c <= 45; sin centinelas (-20, 99.9); null si no mide"

clave_unica: [estacion_id, ts]

calidad:
  criterio_aceptacion_lote: >-
    esquema conforme, volumen en rango y >= 98 % de registros válidos;
    completitud >= 98 %, unicidad 100 %, rangos >= 99 %, formato >= 99 %,
    integridad referencial 100 %, oportunidad < 2 h
  accion_si_incumple: >-
    registro con regla crítica a quarantine.lecturas_rechazadas; lote en amarillo se publica
    con advertencia; lote en rojo se retiene (Gold conserva el último día válido, la marca de
    agua no avanza) y se alerta al productor; reproceso con ?desde= y UPSERT idempotente

gestion_de_cambios:
  aviso_previo: 10 días hábiles antes de cambiar el esquema
  canal: ticket en la mesa de ayuda de datos + canal del equipo de datos; contrato versionado en Git
  compatibilidad: "agregar campos es compatible; renombrar o quitar campos requiere nueva versión"
```

## 4. Revisión entre pares

La tabla del cuaderno pide la **observación del par**, así que esa columna la completa el equipo revisor. Antes de entregarla, el equipo autor revisó por su cuenta los tres criterios:

| Criterio | Autoverificación del equipo autor | Observación del par | Ajuste realizado |
|---|---|---|---|
| Las reglas son medibles y verificables | Cada regla es una condición booleana por registro (rango, patrón, pertenencia a F4, unicidad) o un conteo por lote (volumen, % válidos). Todas se pueden traducir a Pandera o SQL (ver sección 5 de la Act. 2.1). | | |
| Los umbrales son realistas para el negocio | Salen del perfil real de F3: volumen 3 765 – 3 946 por día frente a 3 650 – 4 030 aceptados; temperatura real de 21,8 a 31,2 °C dentro de 10 – 45; p99,9 de lluvia de 13,3 mm, muy por debajo de 200. Con los errores del perfil completo (≈ 0,4 % de nulos y ≈ 0,3 % fuera de rango), un día normal **cumple** el 98 %. | | |
| Está claro qué pasa si el lote no cumple | Hay acción por registro (cuarentena o advertencia) y por lote (verde, amarillo o rojo), y se dice quién recibe la alerta, qué pasa con Gold y con la marca de agua, y cómo se reprocesa. | | |

---

## Relación con el Laboratorio No. 2

| Regla del contrato | Error de la 2.1 | Dimensión del reporte Lab. 2 | Severidad |
|---|---|---|---|
| `lluvia_mm` no nula | Reg. 4 | Completitud (≥ 98 %) | Crítica |
| `(estacion_id, ts)` única | Reg. 2 | Unicidad (100 %) | Descarte (duplicado exacto) |
| `0 ≤ lluvia_mm ≤ 200`, `10 ≤ temp_c ≤ 45`, `ts ≤ now()` | Reg. 3, 6, 8 | Validez de rangos (≥ 99 %) | Crítica |
| `ts` ISO 8601, punto decimal | Reg. 7 | Validez de formato (≥ 99 %) | Advertencia (se normaliza) |
| `estacion_id` ∈ F4 | Reg. 5 | Integridad referencial (100 %) | Crítica |
| Publicado en Gold antes de las 06:00 | — | Oportunidad (< 2 h) | Lote |
| Estación dentro de una subcuenca (`ST_Within`) | — (EST-038 y EST-040 en la Act. 1.3) | Validez geoespacial (100 %) | Crítica |
