# Curso 11 · Procesos ETL/ELT Avanzados y Calidad de Datos

| | |
|---|---|
| **Estudiante** | José Luis Muñoz |
| **Correo** | jluis.munoz@usma.com.pa |
| **Programa** | Diplomado Ingeniería de Datos |
| **Curso** | Curso 11 - Procesos ETL/ELT Avanzados y Calidad de Datos |
| **Caso integrador** | HidroDatos (datos ficticios con fines didácticos) |

Repositorio de las actividades y laboratorios del curso. Todos trabajan sobre el caso **HidroDatos**: cinco fuentes de datos de mantenimiento e hidrometeorología que se integran con un pipeline ELT en arquitectura medallón (**Bronze → Silver → Gold**) sobre PostgreSQL 17 + PostGIS 3.5.

| ID | Fuente | Formato | Patrón de carga |
|---|---|---|---|
| F1 | Órdenes de trabajo | PostgreSQL · `mant.ordenes_trabajo` | Incremental por `updated_at` |
| F2 | Catálogo de activos | CSV | Completa |
| F3 | Lecturas hidrometeorológicas | API REST (`?desde=`) · extracto en CSV | Incremental por `ts` |
| F4 | Estaciones | GeoPackage (EPSG:32617) | Completa |
| F5 | Subcuencas | Shapefile (EPSG:4326) | Completa |

---

## Contenido

| Actividad | Sesión | Tipo | Carpeta o archivo | Estado |
|---|---|---|---|---|
| 1.3 · Perfilado de fuentes del caso | 1 | Formativa | [`actividad_1.3/`](actividad_1.3/) | ✅ |
| **Laboratorio No. 1** · Construcción de un pipeline ETL/ELT multifuente | 1 | Sumativa 20 % | [`laboratorio_1/`](laboratorio_1/README.md) | ✅ |
| **Laboratorio No. 2** · Validación y calidad de datos en el pipeline | 2 | Sumativa 20 % | [`laboratorio_2/`](laboratorio_2/README.md) | ✅ |

### Actividad 1.3 · Perfilado de fuentes

Notebook que perfila las cinco fuentes: filas, clave, nulos, duplicados y, para las fuentes geoespaciales, CRS y validez de las geometrías. Con ese perfil se decide el patrón de carga y el destino en Bronze.

Notebook: `actividad_1.3/actividad_1.3_jlmunoz.ipynb`. **Evidencias** en `actividad_1.3/evidencias/`:
- `Actividad_1.3_Notebook_Evidencia.pdf`: el notebook ejecutado.
- `Boceto_Flujo_HidroDatos.png` / `.pdf`: el boceto del flujo fuente → Bronze → Silver → Gold, el diseño **previo** a la implementación.

### Laboratorio No. 1 · Pipeline ETL/ELT multifuente

Pipeline en Python y SQL que extrae las 5 fuentes y las carga en Bronze, Silver y Gold, con carga incremental, idempotencia y manejo de errores. Se construyó paso a paso (Pasos 0 a 8 del cuaderno); el detalle de cada decisión está en [`laboratorio_1/README.md`](laboratorio_1/README.md).

| Componente | Contenido |
|---|---|
| `laboratorio_1/hidrodatos/` | Paquete Python separado por responsabilidad: `config`, `db`, `control`, `entorno`, `extraccion`, `bronze`, `silver`, `gold`, `verificacion` y `pipeline` |
| `laboratorio_1/sql/` | Transformaciones ELT ejecutadas dentro de PostgreSQL: homologación, 5 tablas Silver y 2 productos Gold |
| `laboratorio_1/laboratorio_1.ipynb` | Ejecución paso a paso con todas las evidencias |
| `laboratorio_1/respuestas_cuaderno.md` | Las 5 tablas del cuaderno (págs. 9 a 11), llenas con resultados reales |
| `laboratorio_1/evidencias/` | Diagrama de flujo del pipeline implementado (PNG y PDF) y PDF del notebook ejecutado |

**Resultados principales:**
- **Silver:** 61 918 órdenes, 1 500 activos (1 560 sin duplicados), 53 712 lecturas, 40 estaciones y 12 subcuencas en EPSG:32617.
- **Gold:** `disponibilidad_activos_diaria` (34 231 filas) y `lluvia_subcuenca_diaria` (168 filas, unión espacial estación–subcuenca).
- **Idempotencia:** 3 ejecuciones seguidas con 61 918 → 0 → 35 registros leídos (10 insertados y 25 actualizados con el script 03), 0 duplicados.
- **Errores:** 4 fallas provocadas y controladas (API con error 500, CSV inexistente, fecha inválida y caída real de la conexión durante Silver).

### Laboratorio No. 2 · Validación y calidad de datos

Agrega al pipeline del Laboratorio 1 una capa de calidad **entre Bronze y Silver**: reglas validadas con **Pandera** (lecturas F3) y **GeoPandas** (estaciones F4 y subcuencas F5), zona de cuarentena y un reporte de calidad por dimensión que decide si el lote se publica en Gold. Se construyó paso a paso (Pasos 0 a 6 del cuaderno); el detalle está en [`laboratorio_2/README.md`](laboratorio_2/README.md).

| Componente | Contenido |
|---|---|
| `laboratorio_2/hidrodatos/` | Copia del paquete del Laboratorio 1 más `reglas`, `calidad`, `cuarentena`, `geo` y `reporte`. Con `validar=False` el pipeline se comporta igual que en el Laboratorio 1 |
| `laboratorio_2/sql/` | Scripts del Laboratorio 1 más cuarentena (06), registro geoespacial (07) y reporte de calidad (08). Silver (04c, 04d, 04e) aplica lo que decide la validación |
| `laboratorio_2/laboratorio_2.ipynb` | Ejecución paso a paso con todas las evidencias |
| `laboratorio_2/respuestas_cuaderno.md` | Las tablas del cuaderno (págs. 14 a 16), la decisión sobre el lote y la reflexión |
| `laboratorio_2/evidencias/` | Mapa de las validaciones geoespaciales (PNG y SVG) y PDF del notebook ejecutado |

**Resultados principales:**
- **Matriz de 21 reglas** (12 de F3, 5 geoespaciales, 4 de F1): 11 críticas y 10 advertencias.
- **Pandera:** de 53 962 lecturas, 250 copias exactas se descartan, 480 van a cuarentena y 53 232 pasan a Silver, con 80 advertencias registradas. Coincide regla por regla con la línea base medida en SQL.
- **Cuarentena:** reproceso de registros corregidos (10 temperaturas recuperadas) sin duplicar lo que llega otra vez.
- **Geoespacial:** SC-07 reparada con `make_valid` y sin la parte que invadía SC-08. EST-040, con coordenada (0, 0), queda sin geometría. EST-038, fuera de la cuenca, y el solapamiento SC-07 × SC-11 quedan registrados para el productor.
- **Reporte de calidad:** 5 dimensiones en verde y 2 en amarillo (integridad referencial 99,82 % y validez geoespacial 98,08 %). **Decisión: publicar con advertencia.** Con un rojo, el pipeline retiene el lote: no construye Gold ni mueve la marca de agua (probado con 6 % de lluvia nula y con F4 en otro CRS).

---

## Estructura del repositorio

```
curso_11/
├── README.md                        # Este archivo: guía general del curso
├── requirements.txt                 # Dependencias de Python (versiones fijas)
├── .env.ejemplo                     # Plantilla de conexión → copiar a .env
├── actividad_1.3/                   # Actividad 1.3
│   ├── actividad_1.3_jlmunoz.ipynb
│   └── evidencias/                  # PDF del notebook, boceto del flujo y mapa QGIS
├── laboratorio_1/                   # Laboratorio No. 1 (ver su README)
│   ├── hidrodatos/                  # Paquete del pipeline
│   ├── sql/                         # Scripts ELT (Silver y Gold)
│   ├── evidencias/                  # Diagrama y PDF del notebook
│   ├── laboratorio_1.ipynb
│   ├── respuestas_cuaderno.md
│   └── README.md
├── laboratorio_2/                   # Laboratorio No. 2 (ver su README)
│   ├── hidrodatos/                  # Paquete del Laboratorio 1 + capa de calidad
│   ├── sql/                         # Scripts ELT + cuarentena, registro geoespacial y reporte
│   ├── evidencias/                  # Mapa geoespacial y PDF del notebook
│   ├── laboratorio_2.ipynb
│   ├── respuestas_cuaderno.md
│   └── README.md
├── docker-hidrodatos/
│   ├── docker-compose.yml           # PostgreSQL 17 + PostGIS 3.5
│   ├── .env.ejemplo                 # Plantilla de credenciales → copiar a .env
│   └── initdb/10_cargar_hidrodatos.sh   # Ejecuta los scripts 01 y 02 al crear la base
└── Recursos-Cuaderno-de-trabajo/    # Material del curso que usan las actividades
    ├── 01-Datasets/
    │   ├── F1_ordenes_trabajo/LEEME.txt
    │   ├── F2_activos/activos_catalogo.csv
    │   ├── F3_lecturas_api/lecturas_api.csv
    │   ├── F3_lecturas_api/api_lecturas_mock.py   # API REST simulada de F3
    │   ├── F4_estaciones/estaciones.gpkg
    │   └── F5_subcuencas/subcuencas.{shp,shx,dbf,prj,cpg}
    └── 02 Base de datos/
        ├── 01_crear_base_hidrodatos.sql         # Esquemas mant, bronze, silver, gold, etl_control, quarantine
        ├── 02_cargar_ordenes_trabajo.sql        # Carga 61 918 órdenes en mant.ordenes_trabajo
        ├── 03_simular_cambios_incrementales.sql # 10 órdenes nuevas y 25 cerradas (Laboratorio 1, Paso 8)
        ├── 04_reiniciar_entorno.sql             # Vacía Bronze, Silver y Gold (no toca la fuente)
        └── datos/ordenes_trabajo.csv
```

---

## Requisitos

- **Docker Desktop** (incluye `docker compose`)
- **Python 3.10 o superior** (probado con 3.12)
- **VS Code** con las extensiones *Python* y *Jupyter*, o JupyterLab

---

## Puesta en marcha (común a todas las actividades)

### 1. Base de datos PostgreSQL/PostGIS (fuente F1)

```bash
cd docker-hidrodatos
cp .env.ejemplo .env          # opcional: cambie la contraseña
docker compose up -d
```

Al arrancar **por primera vez**, el contenedor ejecuta automáticamente:

1. `01_crear_base_hidrodatos.sql`: crea la extensión PostGIS, los esquemas y las tablas.
2. `02_cargar_ordenes_trabajo.sql`: carga las 61 918 órdenes de trabajo y deja la marca de agua en `1900-01-01`.

Espere a que el estado sea `healthy` (unos 15 a 30 segundos) y verifique:

```bash
docker ps --filter name=hidrodatos-db
docker exec hidrodatos-db psql -U hidro -d hidrodatos -c "SELECT COUNT(*) FROM mant.ordenes_trabajo;"
# Resultado esperado: 61918
```

**Decisiones de diseño del contenedor**

| Decisión | Motivo |
|---|---|
| Imagen `imresamu/postgis:17-3.5` | Es multiarquitectura y corre nativa en Mac con Apple Silicon (arm64). La oficial `postgis/postgis` solo publica imágenes amd64 y correría emulada. En Intel/Windows/Linux funciona igual. |
| Puerto **5433** en el equipo | Evita el conflicto con un PostgreSQL local instalado en el 5432. Se cambia con `HOST_PORT` en `docker-hidrodatos/.env`. |
| Scripts montados en solo lectura (`/scripts:ro`) | Se usan los scripts originales del curso sin copiarlos ni modificarlos. |
| `cd /scripts` antes de ejecutar el 02 | El `\copy` del script 02 usa la ruta relativa `datos/ordenes_trabajo.csv`. |
| Volumen `hidrodatos_data` | Los datos se conservan al detener o reiniciar el contenedor. |
| `healthcheck` con `pg_isready` | Permite saber cuándo la base está lista para recibir conexiones. |

> No hay `Dockerfile` propio: se usa la imagen tal cual y `docker-compose.yml` solo la configura (variables, puerto, volúmenes, script de inicio). No hace falta construir una imagen.

### 2. Entorno de Python

Desde la raíz del repositorio:

```bash
python3 -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m ipykernel install --user --name hidrodatos-curso11 --display-name "Python (venv curso_11 HidroDatos)"
```

`ipykernel` es lo que permite que VS Code y Jupyter usen el venv como kernel. Sin él, el venv no aparece o no conecta.

### 3. Variables de conexión

```bash
cp .env.ejemplo .env
```

La contraseña de `PG_URL` debe coincidir con `POSTGRES_PASSWORD` de `docker-hidrodatos/.env`. El código lee la conexión del `.env`, sin escribir credenciales:

```python
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()
engine = create_engine(os.environ["PG_URL"])
```

| Variable | Uso |
|---|---|
| `PG_URL` | Conexión a PostgreSQL (todas las actividades) |
| `API_URL` | API simulada de F3 (Laboratorios 1 y 2) · por defecto `http://localhost:8000` |
| `DATOS_DIR` | Carpeta de datasets, relativa a la raíz del repositorio |

---

## Ejecutar las actividades

En VS Code: **File → Open Folder** sobre la **raíz del repositorio** (no abra solo el `.ipynb` ni una subcarpeta) y, en **Select Kernel**, elija **"Python (venv curso_11 HidroDatos)"**.

### Actividad 1.3

Abra `actividad_1.3/actividad_1.3_jlmunoz.ipynb` y use **Run All**. El notebook ubica la raíz del repositorio por su cuenta para leer el `.env` y los datasets.

### Laboratorio No. 1

1. Encienda la API simulada de F3 en una terminal aparte, desde la raíz del repositorio, y déjela corriendo:
   ```bash
   venv/bin/python Recursos-Cuaderno-de-trabajo/01-Datasets/F3_lecturas_api/api_lecturas_mock.py --puerto 8000
   ```
2. Abra `laboratorio_1/laboratorio_1.ipynb` y use **Run All** (tarda unos 2 minutos).
3. El notebook es **reproducible**: el Paso 0 restaura la fuente F1 y reinicia Bronze, Silver y Gold, así que cada ejecución da los mismos resultados. El Paso 7 levanta y apaga por su cuenta una segunda API en el puerto 8001 (modo `error500`).

### Laboratorio No. 2

1. Con la misma API de F3 encendida en el puerto 8000, abra `laboratorio_2/laboratorio_2.ipynb` y use **Run All** (unos 25 segundos).
2. También es **reproducible**: el Paso 0 reinicia Bronze, Silver, Gold, la cuarentena y las tablas de calidad.

---

## Comandos útiles del contenedor

Ejecutar desde `docker-hidrodatos/`:

| Acción | Comando |
|---|---|
| Iniciar | `docker compose up -d` |
| Detener (conserva los datos) | `docker compose stop` |
| Ver logs | `docker logs hidrodatos-db` |
| Consola SQL | `docker exec -it hidrodatos-db psql -U hidro -d hidrodatos` |
| Borrar todo y recargar desde cero | `docker compose down -v && docker compose up -d` |

Conexión desde pgAdmin o DBeaver: host `localhost`, puerto `5433`, base `hidrodatos`, usuario `hidro`, y la contraseña definida en `docker-hidrodatos/.env`.

---

## Solución de problemas

| Síntoma | Causa y solución |
|---|---|
| `port is already allocated` | Otro servicio usa el puerto. Cambie `HOST_PORT` en `docker-hidrodatos/.env` y el puerto de `PG_URL` en `.env`. |
| La tabla `mant.ordenes_trabajo` no existe | Los scripts de inicio solo corren con el volumen vacío. Ejecute `docker compose down -v && docker compose up -d`. |
| `password authentication failed` | La contraseña de `.env` no coincide con la de `docker-hidrodatos/.env`. Si cambió la del contenedor después de crearlo, recree el volumen (`down -v`). |
| `KeyError: 'PG_URL'` | Falta el `.env` en la raíz del repositorio. |
| `ModuleNotFoundError` (pandas, geopandas…) | El kernel seleccionado no es el del venv. Cámbielo en **Select Kernel**. |
| `ModuleNotFoundError: No module named 'hidrodatos'` | El notebook de cada laboratorio debe ejecutarse con su carpeta (`laboratorio_1/` o `laboratorio_2/`, ambas en la raíz del repositorio) como directorio de trabajo (es lo normal al abrirlo desde VS Code o Jupyter). |
| `La API no respondió después de 3 intentos` en los laboratorios | La API simulada de F3 no está encendida en el puerto 8000. Iníciela (ver arriba) y vuelva a ejecutar. |
| `KeyError: 'id_subcuenca'` | El shapefile limita los nombres de columna a 10 caracteres: la clave se llama `id_subcuen`. |

---

## Qué NO incluye este repositorio

Por diseño (ver `.gitignore`), no se versionan:

- Archivos `.env` con credenciales reales.
- El entorno virtual `venv/`.
- Presentaciones, el cuaderno de trabajo en PDF, el ZIP de recursos y las plantillas del curso.
- El código base del curso (`04 Código Base/`): el Laboratorio 1 lo usó como punto de partida y lo completó en el paquete `laboratorio_1/hidrodatos/`, que el Laboratorio 2 amplía con la capa de calidad.
- Material de actividades posteriores: catálogo v2 y muestra de la Actividad 2.1.
