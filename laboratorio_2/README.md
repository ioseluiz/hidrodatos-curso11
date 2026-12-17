# Laboratorio No. 2 · Validación y calidad de datos en el pipeline · HidroDatos

**Curso 11 · Procesos ETL/ELT Avanzados y Calidad de Datos** · Sumativa 20 % · Pandera, GeoPandas y PostgreSQL/PostGIS

Reglas de calidad y validación (esquema, nulos, duplicados, rangos, integridad referencial y geometrías) **entre Bronze y Silver**, con zona de cuarentena para los registros rechazados y reporte de calidad del lote.

## Estructura

```
laboratorio_2/
├── README.md               # Este archivo: guía y lista de evidencias
├── respuestas_cuaderno.md  # Tablas del cuaderno (págs. 14 a 16) llenas con resultados reales
├── laboratorio_2.ipynb     # Ejecución paso a paso con resultados (evidencia)
├── hidrodatos/             # Paquete del pipeline: el del Laboratorio 1 + la capa de calidad
│   ├── (config, db, control, entorno, extraccion, bronze, silver, gold, verificacion, pipeline)
│   │                       # Laboratorio 1, sin cambios
│   └── reglas.py           # Pasos 1 y 2: matriz de reglas, severidad y línea base
├── sql/                    # Scripts del Laboratorio 1, sin cambios
└── evidencias/
```

### Por qué una copia del paquete del Laboratorio 1

`laboratorio_1/` queda **congelado** como evidencia entregada: su notebook y sus cifras no deben cambiar. Este laboratorio parte de una copia exacta del paquete y de los scripts SQL, y le agrega la capa de calidad. El Laboratorio 3 partirá a su vez de esta versión, y su DAG importará el pipeline ya validado.

Al copiarlo se verificó que el pipeline del Laboratorio 1 da los mismos resultados desde esta carpeta: 53 962 lecturas en Bronze, 53 712 en Silver y 168 filas de lluvia en Gold.

## Requisitos

Los mismos del Laboratorio 1:

1. Contenedor de la base encendido: `cd docker-hidrodatos && docker compose up -d`.
2. `.env` en la raíz del repositorio (copiado de `.env.ejemplo`).
3. Venv con `requirements.txt` instalado (incluye `pandera` y `geopandas`) y el kernel **"Python (venv curso_11 HidroDatos)"** seleccionado.
4. La API simulada de F3:
   ```bash
   python Recursos-Cuaderno-de-trabajo/01-Datasets/F3_lecturas_api/api_lecturas_mock.py
   ```

## Avance por paso

| Paso | Descripción (cuaderno) | Artefactos | Estado |
|---|---|---|---|
| 0 | Reiniciar el entorno y cargar el punto de partida (pipeline del Laboratorio 1, sin calidad) | `entorno`, `pipeline` del Laboratorio 1 | ✅ |
| 1 | Matriz con al menos 8 reglas, 2 geoespaciales, a partir del contrato de la Actividad 2.2 | `reglas.REGLAS`, `reglas.matriz()`, `reglas.medir_linea_base()` | ✅ |
| 2 | Severidad: crítica (cuarentena) o advertencia (pasa a Silver y se registra) | `reglas.impacto_criticas()` | ✅ |
| 3 | Implementar las reglas con Pandera en modo *lazy* | ⏳ | ⏳ |
| 4 | Tabla `quarantine.lecturas_rechazadas` (registro original, regla, motivo, `_id_ejecucion`, fecha) | ⏳ | ⏳ |
| 5 | Validar las geometrías de F4 y F5 y corregir las que sea posible | ⏳ | ⏳ |
| 6 | Indicadores por dimensión, comparación con umbrales y decisión sobre Gold | ⏳ | ⏳ |

## Evidencias que pide el cuaderno

- [x] Matriz de reglas (`respuestas_cuaderno.md`, sección 1 · notebook, Paso 1)
- [ ] Código de validación (Pandera y validación geoespacial)
- [ ] Tabla de cuarentena con registros
- [ ] Validaciones geoespaciales
- [ ] Reporte de calidad con la decisión sobre el lote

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
