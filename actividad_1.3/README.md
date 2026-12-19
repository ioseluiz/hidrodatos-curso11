# Actividad 1.3 · Perfilado de fuentes del caso · HidroDatos

**Curso 11 · Procesos ETL/ELT Avanzados y Calidad de Datos** · Sesión 1 · Formativa · Python, Pandas, GeoPandas y PostgreSQL

Antes de construir un pipeline hay que conocer los datos. Esta actividad carga las cinco fuentes del caso y mide de cada una: cuántas filas tiene, cuál es su clave, cuántos nulos y duplicados trae y, en las fuentes geoespaciales, en qué sistema de coordenadas (CRS) vienen y si sus geometrías son válidas. Con ese perfil se decide cómo cargar cada fuente (completa o incremental) y en qué tabla de Bronze guardarla.

## Estructura

```
actividad_1.3/
├── README.md                    # Esta guía
├── respuestas_cuaderno.md       # Lo que va en la página 8 del cuaderno
├── actividad_1.3_jlmunoz.ipynb  # Notebook del perfilado
└── evidencias/
    ├── Boceto_Flujo_HidroDatos.png   # Boceto fuente → Bronze → Silver → Gold (al final del notebook)
    ├── boceto_flujo_hidrodatos.html  # Fuente editable del boceto
    └── qgis/act13_crs_original.png   # F4 y F5 en su CRS original, exportado desde QGIS
```

---

## Guía paso a paso

### Antes de empezar

Haga una sola vez la **Puesta en marcha** del [README principal](../README.md#puesta-en-marcha-común-a-todas-las-actividades): PostgreSQL con PostGIS, la base `hidrodatos` con F1 cargada, el entorno de Python y el archivo `.env`. Esta actividad no necesita la API de F3: lee el extracto `lecturas_api.csv`.

### Paso 1 · Encender PostgreSQL y comprobar F1

En una terminal:

```bash
pg_isready -h localhost              # agregue -p <puerto> si no usa el 5432
psql -h localhost -U hidro -d hidrodatos -c "SELECT COUNT(*) FROM mant.ordenes_trabajo;"
```

Debe responder `accepting connections` y `61918`. Si no, vuelva al Paso 5 de la puesta en marcha.

### Paso 2 · Abrir el notebook

1. En VS Code: **File → Open Folder** y elija la **raíz del repositorio** (`curso_11`), no la carpeta `actividad_1.3`.
2. Abra `actividad_1.3/actividad_1.3_jlmunoz.ipynb`.
3. Arriba a la derecha, **Select Kernel** → **Python (venv curso_11 HidroDatos)**.

### Paso 3 · Ejecutar celda por celda

La primera vez conviene ejecutar una celda a la vez (**Shift+Enter**) y leer lo que imprime. Después basta con **Run All**.

| Celda | Qué hace | Qué debe ver |
|---|---|---|
| Importaciones y conexión | Carga las librerías, busca el `.env` en la raíz del repositorio y crea la conexión `engine` a PostgreSQL | Nada (sin errores) |
| `perfil(df, clave)` | Define la función del cuaderno: filas, columnas, % máximo de nulos y duplicados por clave | Nada |
| `perfil_geo(gdf)` | Función adicional para F4 y F5: CRS, tipos de geometría, inválidas, vacías y nulas | Nada |
| Órdenes de Trabajo (F1) | Lee `mant.ordenes_trabajo` desde PostgreSQL con `pd.read_sql` | `filas 61918 · max_%_nulos 12.9 · duplicados_clave 0` |
| Catálogo (F2) | Lee `activos_catalogo.csv` | `filas 1560 · duplicados_clave 60` |
| Lecturas (F3) | Lee `lecturas_api.csv` y usa la clave compuesta `estacion_id` + `ts` | `filas 53962 · max_%_nulos 0.4 · duplicados_clave 250` |
| Estaciones (F4) | Lee `estaciones.gpkg` con GeoPandas | `crs EPSG:32617 · Point 40 · geometrias_invalidas 0` |
| Subcuencas (F5) | Lee `subcuencas.shp` | `crs EPSG:4326 · Polygon 12 · geometrias_invalidas 1` |
| Vista en QGIS | Muestra el mapa `evidencias/qgis/act13_crs_original.png` | Dos paneles: F5 en grados y F4 en metros |
| Boceto del Flujo | Muestra `evidencias/Boceto_Flujo_HidroDatos.png` | El diseño fuente → Bronze → Silver → Gold |

**Por qué la clave de F3 es compuesta:** cada estación envía una lectura cada 15 minutos. Si la clave fuera solo `estacion_id`, casi todas las filas parecerían duplicadas (53 921). Lo que no debe repetirse es la combinación estación + instante.

**Por qué F5 usa `id_subcuen`:** el formato shapefile limita los nombres de columna a 10 caracteres, así que `id_subcuenca` llega recortado.

### Paso 4 · Ver F4 y F5 en QGIS (opcional)

1. Siga la sección **QGIS desde cero** del [README principal](../README.md#4-qgis-desde-cero) para instalar QGIS y abrir `qgis/hidrodatos.qgs`.
2. En el panel de capas, active el grupo **1.3 · Fuentes F4 y F5 en su CRS original**. Verá las subcuencas (F5) y las estaciones (F4) como las entregó cada fuente.
3. Para comparar el CRS: clic derecho en una capa → **Propiedades → Información**. F5 dice `EPSG:4326` (grados) y F4 `EPSG:32617` (metros).

El mapa del notebook se regenera con `qgis/generar_mapas.py`, como explica el README principal. Las capas de Bronze que usa este mapa las crea el Laboratorio 1: si la base está recién creada, ejecute antes ese notebook.

### Paso 5 · Llenar el cuaderno

Abra [`respuestas_cuaderno.md`](respuestas_cuaderno.md) (en VS Code, **Cmd+Shift+V** o **Ctrl+Shift+V** para verlo con formato) y copie en la página 8:

1. La tabla **Perfil de las fuentes**, con el patrón de carga y el destino en Bronze de cada fuente.
2. El **boceto del flujo** (texto para dibujar o la imagen `evidencias/Boceto_Flujo_HidroDatos.png`).
3. La respuesta a la **pregunta guía**.

---

## Qué decide esta actividad

| Fuente | Patrón de carga | Destino Bronze | Por qué |
|---|---|---|---|
| F1 Órdenes | Incremental por `updated_at` | `bronze.ordenes_trabajo` (append) | Mucho volumen y un campo de control confiable |
| F2 Activos | Completa | `bronze.activos_catalogo` (replace) | 1 560 filas sin campo de control |
| F3 Lecturas | Incremental con `?desde=` | `bronze.lecturas_api` (append, todo como texto) | Solo inserciones y la API filtra por fecha |
| F4 Estaciones | Completa | `bronze.estaciones` (replace) | 40 puntos que cambian una vez al mes |
| F5 Subcuencas | Completa | `bronze.subcuencas` (replace) | 12 polígonos que cambian una vez al año |

Los hallazgos que cambian el diseño (claves duplicadas, valores escritos de varias formas, CRS distintos, una geometría inválida y estaciones fuera de la cuenca) están explicados en `respuestas_cuaderno.md`. El [Laboratorio 1](../laboratorio_1/README.md) construye el pipeline con estas decisiones.

## Problemas comunes

| Síntoma | Solución |
|---|---|
| `KeyError: 'PG_URL'` | Falta el `.env` en la raíz del repositorio (puesta en marcha, sección 3). |
| `relation "mant.ordenes_trabajo" does not exist` | Faltan los scripts 01 y 02 del curso (puesta en marcha, Paso 5). |
| `FileNotFoundError` en un CSV o shapefile | Abrió la carpeta equivocada en VS Code: abra la raíz del repositorio. |
| `ModuleNotFoundError: geopandas` | El kernel no es el del venv: cámbielo en **Select Kernel**. |
| El mapa de QGIS no aparece | Falta `evidencias/qgis/act13_crs_original.png`: regenérelo con `qgis/generar_mapas.py`. |
