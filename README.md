# HidroDatos · Actividad 1.3 · Perfilado de fuentes

**Curso 11 · Procesos ETL/ELT Avanzados y Calidad de Datos** (Diplomado en Ingeniería de Datos con Especialización en SIG)

Notebook que perfila las cinco fuentes del caso integrador HidroDatos: filas, clave, nulos, duplicados y, para las fuentes geoespaciales, CRS y validez de geometrías. Con ese perfil se decide el patrón de carga y el destino en Bronze.

| ID | Fuente | Formato | Cómo la lee el notebook |
|---|---|---|---|
| F1 | Órdenes de trabajo | PostgreSQL · `mant.ordenes_trabajo` | `pd.read_sql` desde el contenedor Docker |
| F2 | Catálogo de activos | CSV | `pd.read_csv` |
| F3 | Lecturas hidrometeorológicas | CSV (extracto de la API) | `pd.read_csv` |
| F4 | Estaciones | GeoPackage (EPSG:32617) | `gpd.read_file` |
| F5 | Subcuencas | Shapefile (EPSG:4326) | `gpd.read_file` |

> Datos ficticios con fines didácticos.

---

## Estructura del repositorio

```
curso_11/
├── actividad_1.3_jlmunoz.ipynb      # Notebook de la actividad
├── requirements.txt                 # Dependencias de Python (versiones fijas)
├── .env.ejemplo                     # Plantilla de conexión del notebook → copiar a .env
├── docker-hidrodatos/
│   ├── docker-compose.yml           # PostgreSQL 17 + PostGIS 3.5
│   ├── .env.ejemplo                 # Plantilla de credenciales → copiar a .env
│   └── initdb/
│       └── 10_cargar_hidrodatos.sh  # Ejecuta los scripts 01 y 02 al crear la base
└── Recursos-Cuaderno-de-trabajo/
    ├── 01-Datasets/
    │   ├── F1_ordenes_trabajo/LEEME.txt
    │   ├── F2_activos/activos_catalogo.csv
    │   ├── F3_lecturas_api/lecturas_api.csv
    │   ├── F4_estaciones/estaciones.gpkg
    │   └── F5_subcuencas/subcuencas.{shp,shx,dbf,prj,cpg}
    └── 02 Base de datos/
        ├── 01_crear_base_hidrodatos.sql   # Esquemas mant, bronze, silver, gold, etl_control, quarantine
        ├── 02_cargar_ordenes_trabajo.sql  # Carga 61 918 órdenes en mant.ordenes_trabajo
        └── datos/ordenes_trabajo.csv
```

---

## Requisitos

- **Docker Desktop** (incluye `docker compose`)
- **Python 3.10 o superior** (probado con 3.12)
- **VS Code** con las extensiones *Python* y *Jupyter*, o JupyterLab

---

## Puesta en marcha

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

### 3. Variables de conexión del notebook

```bash
cp .env.ejemplo .env
```

La contraseña de `PG_URL` debe coincidir con `POSTGRES_PASSWORD` de `docker-hidrodatos/.env`. El notebook lee la conexión así, sin escribir credenciales en el código:

```python
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()
engine = create_engine(os.environ["PG_URL"])
```

### 4. Ejecutar el notebook

1. En VS Code: **File → Open Folder** sobre la raíz del repositorio. No abra solo el `.ipynb`.
2. Abra `actividad_1.3_jlmunoz.ipynb`.
3. En **Select Kernel**, elija `venv` o **"Python (venv curso_11 HidroDatos)"**.
4. **Run All**.

Las rutas de los datasets son relativas a la raíz del repositorio (`Recursos-Cuaderno-de-trabajo/01-Datasets/...`), donde está el notebook.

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
| `KeyError: 'PG_URL'` | Falta el `.env` en la raíz, o el notebook no se ejecuta desde la raíz del repositorio. |
| `ModuleNotFoundError` en el notebook | El kernel seleccionado no es el del venv. Cámbielo en **Select Kernel**. |
| `KeyError: 'id_subcuenca'` | El shapefile limita los nombres de columna a 10 caracteres: la clave se llama `id_subcuen`. |

---

## Qué NO incluye este repositorio

Por diseño (ver `.gitignore`), no se versionan:

- Archivos `.env` con credenciales reales.
- El entorno virtual `venv/`.
- Presentaciones, el cuaderno de trabajo en PDF, el ZIP de recursos y las plantillas.
- Material de actividades posteriores: scripts 03 y 04 de la base, catálogo v2, muestra de la Actividad 2.1, API simulada y código base del Laboratorio 1.
