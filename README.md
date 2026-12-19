# Curso 11 · Procesos ETL/ELT Avanzados y Calidad de Datos

| | |
|---|---|
| **Estudiante** | José Luis Muñoz |
| **Correo** | jluis.munoz@usma.com.pa |
| **Programa** | Diplomado Ingeniería de Datos |
| **Curso** | Curso 11 - Procesos ETL/ELT Avanzados y Calidad de Datos |
| **Profesor** | Ing. Samuel Díaz |
| **Caso integrador** | HidroDatos (datos ficticios con fines didácticos) |

Repositorio de las actividades y laboratorios del curso. Todos trabajan sobre el caso **HidroDatos**: cinco fuentes de datos de mantenimiento e hidrometeorología que se integran con un pipeline ELT en arquitectura medallón (**Bronze → Silver → Gold**) sobre PostgreSQL + PostGIS instalados en el equipo (probado con PostgreSQL 17 y PostGIS 3.6).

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
- `Actividad_1.3_Notebook_Evidencia.pdf`: el notebook ejecutado *(solo en local, no se sube a GitHub)*.
- `Boceto_Flujo_HidroDatos.png` (fuente editable: `boceto_flujo_hidrodatos.html`): el boceto del flujo fuente → Bronze → Silver → Gold, el diseño **previo** a la implementación.

### Laboratorio No. 1 · Pipeline ETL/ELT multifuente

Pipeline en Python y SQL que extrae las 5 fuentes y las carga en Bronze, Silver y Gold, con carga incremental, idempotencia y manejo de errores. Se construyó paso a paso (Pasos 0 a 8 del cuaderno); el detalle de cada decisión está en [`laboratorio_1/README.md`](laboratorio_1/README.md).

| Componente | Contenido |
|---|---|
| `laboratorio_1/hidrodatos/` | Paquete Python separado por responsabilidad: `config`, `db`, `control`, `entorno`, `extraccion`, `bronze`, `silver`, `gold`, `verificacion` y `pipeline` |
| `laboratorio_1/sql/` | Transformaciones ELT ejecutadas dentro de PostgreSQL: homologación, 5 tablas Silver y 2 productos Gold |
| `laboratorio_1/laboratorio_1.ipynb` | Ejecución paso a paso con todas las evidencias |
| `laboratorio_1/respuestas_cuaderno.md` | Las 5 tablas del cuaderno (págs. 9 a 11), llenas con resultados reales |
| `laboratorio_1/evidencias/` | Diagrama de flujo del pipeline implementado (PNG y su fuente HTML) y mapas QGIS. El PDF del notebook se genera en local |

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
| `laboratorio_2/evidencias/` | Mapa de las validaciones geoespaciales (PNG y SVG) y mapas QGIS. El PDF del notebook se genera en local |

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
│   └── evidencias/                  # Boceto del flujo y mapa QGIS
├── laboratorio_1/                   # Laboratorio No. 1 (ver su README)
│   ├── hidrodatos/                  # Paquete del pipeline
│   ├── sql/                         # Scripts ELT (Silver y Gold)
│   ├── evidencias/                  # Diagrama del flujo y mapas QGIS
│   ├── laboratorio_1.ipynb
│   ├── respuestas_cuaderno.md
│   └── README.md
├── laboratorio_2/                   # Laboratorio No. 2 (ver su README)
│   ├── hidrodatos/                  # Paquete del Laboratorio 1 + capa de calidad
│   ├── sql/                         # Scripts ELT + cuarentena, registro geoespacial y reporte
│   ├── evidencias/                  # Mapa geoespacial y mapas QGIS
│   ├── laboratorio_2.ipynb
│   ├── respuestas_cuaderno.md
│   └── README.md
├── qgis/                            # Proyecto QGIS y script que exporta los mapas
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

- **PostgreSQL 14 o superior con la extensión PostGIS** y su cliente de consola **`psql`** (probado con PostgreSQL 17.12 + PostGIS 3.6). La sección siguiente explica cómo instalarlos desde cero.
- **Python 3.10 o superior** (probado con 3.12)
- **VS Code** con las extensiones *Python* y *Jupyter*, o JupyterLab
- **QGIS** (opcional, para ver las capas geoespaciales)

---

## Puesta en marcha (común a todas las actividades)

### 1. Base de datos PostgreSQL/PostGIS desde cero (fuente F1)

Esta sección supone que nunca ha usado PostgreSQL. Siga los pasos en orden; cada uno termina con una forma de comprobar que salió bien.

**Conceptos básicos**

| Término | Qué es |
|---|---|
| **PostgreSQL** | El motor de base de datos. Corre en su equipo como un **servidor**: un programa que queda encendido en segundo plano esperando conexiones. |
| **PostGIS** | Una **extensión** de PostgreSQL que agrega tipos y funciones geoespaciales (puntos, polígonos, sistemas de coordenadas). La necesitan F4 y F5. |
| **`psql`** | El **cliente de consola**: el programa con el que usted se conecta al servidor desde la terminal para escribir SQL o ejecutar scripts. |
| **Puerto** | El "número de puerta" por el que el servidor escucha. El de PostgreSQL es **5432** por defecto. |
| **Usuario (rol)** | Cuenta con la que se entra al servidor. Hay un usuario **administrador** (puede todo) y conviene crear uno propio para el proyecto. |
| **Base de datos** | Un contenedor de esquemas y tablas dentro del servidor. El proyecto usa una llamada **`hidrodatos`**. |
| **Esquema** | Una carpeta dentro de la base: `mant`, `bronze`, `silver`, `gold`, `etl_control` y `quarantine`. |

#### Paso 1 · Instalar PostgreSQL y PostGIS

<details open><summary><strong>Mac (con Homebrew)</strong></summary>

1. Si no tiene Homebrew, instálelo con el comando que aparece en [brew.sh](https://brew.sh) y siga las instrucciones que muestra al terminar.
2. Instale PostgreSQL 17 y PostGIS:
   ```bash
   brew install postgresql@17 postgis
   ```
3. Encienda el servidor y déjelo configurado para que arranque solo al prender el equipo:
   ```bash
   brew services start postgresql@17
   ```
4. Homebrew no agrega `psql` al PATH para las versiones con número. Agréguelo y recargue la terminal:
   ```bash
   echo 'export PATH="/opt/homebrew/opt/postgresql@17/bin:$PATH"' >> ~/.zshrc
   source ~/.zshrc
   ```
   En Mac con procesador Intel la ruta es `/usr/local/opt/postgresql@17/bin`.

En Mac, Homebrew crea como **administrador a su propio usuario del Mac**, sin contraseña, y deja el servidor en modo `trust`: **acepta cualquier conexión del propio equipo sin revisar la contraseña**. Se corrige en el Paso 4b, después de crear el usuario del proyecto.
</details>

<details><summary><strong>Windows</strong></summary>

1. Descargue el instalador de [postgresql.org/download/windows](https://www.postgresql.org/download/windows/) (botón *Download the installer*, versión 17).
2. Durante la instalación:
   - Deje marcados todos los componentes, incluido **Stack Builder**.
   - Escriba una **contraseña para el usuario `postgres`** (el administrador) y anótela: la necesitará después.
   - Deje el puerto **5432**.
3. Al terminar se abre **Stack Builder**: elija su servidor, abra *Spatial Extensions* y marque **PostGIS** para instalarlo.
4. Para usar `psql` desde PowerShell, agregue `C:\Program Files\PostgreSQL\17\bin` a la variable de entorno PATH (o use **SQL Shell (psql)** del menú Inicio).

El servidor queda instalado como servicio de Windows y arranca solo.
</details>

<details><summary><strong>Linux (Ubuntu/Debian)</strong></summary>

```bash
sudo apt update
sudo apt install postgresql postgresql-contrib postgis
sudo systemctl enable --now postgresql
```

En Linux el administrador es el usuario del sistema **`postgres`**.
</details>

#### Paso 2 · Comprobar que el servidor está encendido

```bash
psql --version          # debe mostrar la versión, p. ej. psql (PostgreSQL) 17.x
pg_isready              # debe responder: localhost:5432 - accepting connections
```

Si `pg_isready` dice *no response*, el servidor está apagado: enciéndalo (`brew services start postgresql@17` en Mac, *Servicios* de Windows, `sudo systemctl start postgresql` en Linux).

> **Si tiene más de un PostgreSQL instalado**, cada uno usa un puerto distinto y hay que indicarlo con `-p`. En el equipo donde se desarrolló este repositorio, PostgreSQL 17 (el que tiene PostGIS) escucha en el **5434**, porque el 5432 lo usa un PostgreSQL 14 sin PostGIS: allí todos los comandos llevan `-p 5434` (o se ejecuta antes `export PGPORT=5434`).

#### Paso 3 · Entrar a PostgreSQL como administrador

| Sistema | Comando |
|---|---|
| Mac (Homebrew) | `psql -d postgres` |
| Windows | `psql -U postgres` (pide la contraseña que eligió al instalar) |
| Linux | `sudo -u postgres psql` |

Si entra, verá el indicador `postgres=#`. Comandos útiles dentro de `psql` (no llevan `;`):

| Comando | Qué hace |
|---|---|
| `\l` | Lista las bases de datos |
| `\du` | Lista los usuarios |
| `\c hidrodatos` | Se conecta a otra base |
| `\dn` | Lista los esquemas de la base actual |
| `\dt silver.*` | Lista las tablas de un esquema |
| `\q` | Sale de `psql` |

Las sentencias SQL, en cambio, **terminan siempre en `;`**. Si olvida el `;`, `psql` espera más texto (el indicador cambia a `postgres-#`): escriba `;` y Enter.

#### Paso 4 · Crear el usuario y la base del proyecto

Todavía como administrador (indicador `postgres=#`), copie y ejecute estas líneas. Cambie `elija_una_clave` por una contraseña propia, usando solo letras, números y `_`:

```sql
CREATE ROLE hidro WITH LOGIN PASSWORD 'elija_una_clave';
CREATE DATABASE hidrodatos OWNER hidro;
\c hidrodatos
CREATE EXTENSION postgis;
SELECT postgis_version();
\q
```

| Línea | Para qué |
|---|---|
| `CREATE ROLE hidro …` | Crea el usuario del proyecto. `LOGIN` le permite conectarse. No es administrador: solo puede tocar lo suyo |
| `CREATE DATABASE hidrodatos OWNER hidro;` | Crea la base y la deja a nombre de `hidro`, así puede crear esquemas y tablas en ella |
| `\c hidrodatos` | Entra a la base recién creada |
| `CREATE EXTENSION postgis;` | Activa PostGIS **en esa base**. Se hace como administrador porque un usuario normal no puede instalar extensiones |
| `SELECT postgis_version();` | Comprueba que PostGIS quedó activo (muestra algo como `3.6 USE_GEOS=1 …`) |

#### Paso 4b (Mac con Homebrew) · Exigir contraseña

Homebrew deja PostgreSQL en modo `trust`. Así, cualquier programa del equipo entra como cualquier usuario, aunque escriba mal la contraseña. Para exigirla se edita `pg_hba.conf`, el archivo que decide quién puede conectarse y cómo:

```bash
psql -d postgres -Atc "SHOW hba_file"        # muestra la ruta, p. ej. /opt/homebrew/var/postgresql@17/pg_hba.conf
cp /opt/homebrew/var/postgresql@17/pg_hba.conf /opt/homebrew/var/postgresql@17/pg_hba.conf.bak   # copia de seguridad
```

Abra el archivo con un editor y, en las líneas que **no** empiezan con `#`, cambie la última palabra:

| Tipo de línea | Antes | Después | Qué significa |
|---|---|---|---|
| `local …` | `trust` | `peer` | Por el socket local solo entra el usuario de PostgreSQL que se llama igual que su usuario del Mac (el administrador), sin contraseña |
| `host … 127.0.0.1/32` y `host … ::1/128` | `trust` | `scram-sha-256` | Por red (`-h localhost`, Python, QGIS) siempre se pide la contraseña |

Luego recargue la configuración y compruebe:

```bash
psql -d postgres -c "SELECT pg_reload_conf();"
psql -h localhost -U hidro -d hidrodatos -c "SELECT 1;"     # ahora pide la contraseña; una incorrecta se rechaza
```

Con esto, el administrador sigue entrando con `psql -d postgres` y el usuario `hidro` siempre se conecta con `-h localhost` y su contraseña. En Windows y Linux no hace falta este paso: sus instaladores ya exigen contraseña por red.

#### Paso 5 · Crear las tablas y cargar F1 con los scripts del curso

Ahora, ya como el usuario `hidro`, ejecute los scripts 01 y 02 **desde la carpeta de los scripts** (el `\copy` del 02 busca el CSV con la ruta relativa `datos/ordenes_trabajo.csv`):

```bash
cd "Recursos-Cuaderno-de-trabajo/02 Base de datos"
psql -h localhost -U hidro -d hidrodatos -f 01_crear_base_hidrodatos.sql
psql -h localhost -U hidro -d hidrodatos -f 02_cargar_ordenes_trabajo.sql
psql -h localhost -U hidro -d hidrodatos -c "SELECT COUNT(*) FROM mant.ordenes_trabajo;"
# Resultado esperado: 61918
```

- `-h localhost` indica el servidor, `-U hidro` el usuario, `-d hidrodatos` la base y `-f` el archivo a ejecutar. Agregue `-p <puerto>` si su servidor no usa el 5432.
- `psql` pide la contraseña de `hidro`. Para no escribirla en cada comando puede definir antes `export PGPASSWORD='elija_una_clave'` en esa terminal (no la guarde en archivos del repositorio).
- Los mensajes `NOTICE: schema … does not exist, skipping` son normales la primera vez.

Es lo mismo que indica el `LEEME.md` del curso (`createdb hidrodatos` y `psql -d hidrodatos -f …`), con un usuario propio en lugar del administrador.

| Script | Para qué |
|---|---|
| `01_crear_base_hidrodatos.sql` | Crea los esquemas `mant`, `bronze`, `silver`, `gold`, `etl_control` y `quarantine` y sus tablas. Se puede volver a ejecutar (borra y recrea) |
| `02_cargar_ordenes_trabajo.sql` | Carga F1 en `mant.ordenes_trabajo` con `\copy` y deja la marca de agua en `1900-01-01` |
| `03_simular_cambios_incrementales.sql` | Agrega 10 órdenes y modifica 25. Lo ejecuta el Laboratorio 1 (Paso 8) |
| `04_reiniciar_entorno.sql` | Vacía Bronze, Silver, Gold, cuarentena y auditoría. Lo ejecuta el Paso 0 de cada laboratorio |

Los laboratorios ejecutan los scripts 03 y 04 por su cuenta desde Python; no hace falta correrlos a mano.

#### Paso 6 (opcional) · Ver la base con un programa gráfico

pgAdmin (se instala con PostgreSQL en Windows), DBeaver o QGIS se conectan con los mismos datos: host `localhost`, puerto `5432` (o el suyo), base `hidrodatos`, usuario `hidro` y su contraseña.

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

Abra `.env` y ponga en `PG_URL` la contraseña de `hidro` que eligió en el Paso 4 (y el puerto, si no es 5432):

```
PG_URL=postgresql+psycopg2://hidro:elija_una_clave@localhost:5432/hidrodatos
```

| Parte | Significado |
|---|---|
| `postgresql+psycopg2://` | Motor (PostgreSQL) y controlador de Python (psycopg2) |
| `hidro:elija_una_clave` | Usuario y contraseña |
| `@localhost:5432` | Servidor y puerto |
| `/hidrodatos` | Base de datos |

El `.env` no se sube a Git. El código lee la conexión de ahí, sin escribir credenciales:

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

## Comandos útiles de PostgreSQL

Agregue `-p <puerto>` si su servidor no usa el 5432 (en el equipo del autor, `-p 5434`).

| Acción | Comando |
|---|---|
| Encender / apagar el servidor | Mac: `brew services start postgresql@17` / `brew services stop postgresql@17` · Linux: `sudo systemctl start postgresql` / `stop` · Windows: app *Servicios* |
| ¿Está encendido? | `pg_isready` |
| Consola SQL en la base del proyecto | `psql -h localhost -U hidro -d hidrodatos` |
| Reiniciar Bronze, Silver y Gold | `psql -h localhost -U hidro -d hidrodatos -f "Recursos-Cuaderno-de-trabajo/02 Base de datos/04_reiniciar_entorno.sql"` |
| Cambiar la contraseña de `hidro` | Como administrador: `ALTER ROLE hidro WITH PASSWORD 'nueva_clave';` (y actualizar `.env`) |
| Borrar todo y empezar de cero | Como administrador: `DROP DATABASE hidrodatos;` y repetir los Pasos 4 y 5 |

---

## Solución de problemas

| Síntoma | Causa y solución |
|---|---|
| `psql: command not found` (o *no se reconoce* en Windows) | `psql` no está en el PATH. Mac: Paso 1, punto 4. Windows: agregue `C:\Program Files\PostgreSQL\17\bin` al PATH. |
| `connection refused` / *no response* | PostgreSQL no está encendido o usa otro puerto. Revise con `pg_isready -p <puerto>` y ajuste el puerto de `PG_URL` en `.env`. |
| `role "…" does not exist` | Entró con un usuario que no existe en PostgreSQL. Use el comando de administrador de su sistema (Paso 3). |
| `Peer authentication failed for user "hidro"` | Falta `-h localhost` en el comando de `psql`: por el socket local solo entra el administrador. |
| `fe_sendauth: no password supplied` | La conexión exige contraseña y no se dio: escríbala cuando `psql` la pida, use `PGPASSWORD` o revise `PG_URL` en `.env`. |
| `database "hidrodatos" does not exist` | Falta crear la base: Paso 4. |
| `permission denied to create extension "postgis"` | La extensión se crea como administrador, no como `hidro` (Paso 4). |
| La tabla `mant.ordenes_trabajo` no existe | Faltó ejecutar el script 01 o el 02. Ejecútelos con `psql` desde la carpeta de los scripts. |
| `could not open extension control file ... postgis` | El PostgreSQL al que se conecta no tiene PostGIS. Instálelo (Paso 1) o conéctese al que sí lo tiene (revise el puerto). |
| `No such file or directory` al ejecutar el script 02 | `psql` no se ejecutó desde `Recursos-Cuaderno-de-trabajo/02 Base de datos`: el `\copy` busca `datos/ordenes_trabajo.csv` ahí. |
| `password authentication failed` | El usuario o la contraseña de `PG_URL` no coinciden con los de su PostgreSQL local. |
| `KeyError: 'PG_URL'` | Falta el `.env` en la raíz del repositorio. |
| `ModuleNotFoundError` (pandas, geopandas…) | El kernel seleccionado no es el del venv. Cámbielo en **Select Kernel**. |
| `ModuleNotFoundError: No module named 'hidrodatos'` | El notebook de cada laboratorio debe ejecutarse con su carpeta (`laboratorio_1/` o `laboratorio_2/`, ambas en la raíz del repositorio) como directorio de trabajo (es lo normal al abrirlo desde VS Code o Jupyter). |
| `La API no respondió después de 3 intentos` en los laboratorios | La API simulada de F3 no está encendida en el puerto 8000. Iníciela (ver arriba) y vuelva a ejecutar. |
| `KeyError: 'id_subcuenca'` | El shapefile limita los nombres de columna a 10 caracteres: la clave se llama `id_subcuen`. |

---

## Evidencias en PDF (solo en local)

Este es un repositorio de código: las guías y las evidencias en PDF (`*_Notebook_Evidencia.pdf`, los diagramas en PDF y la guía paso a paso) se generan y se guardan solo en el equipo; `.gitignore` excluye todos los `*.pdf`. Para regenerar el PDF de un notebook después de ejecutarlo (requiere Google Chrome), desde la carpeta de la actividad:

```bash
cd laboratorio_2
../venv/bin/jupyter nbconvert --to html --HTMLExporter.embed_images=True laboratorio_2.ipynb --output-dir /tmp --output laboratorio_2
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --no-pdf-header-footer \
  --print-to-pdf="$PWD/evidencias/Laboratorio_2_Notebook_Evidencia.pdf" file:///tmp/laboratorio_2.html
```

`embed_images` incrusta los mapas de QGIS en el HTML para que salgan en el PDF. Los diagramas se imprimen igual, desde su fuente HTML en `evidencias/`.

---

## Qué NO incluye este repositorio

Por diseño (ver `.gitignore`), no se versionan:

- Archivos `.env` con credenciales reales.
- El entorno virtual `venv/`.
- Guías y evidencias en PDF (se generan en local, ver arriba).
- Presentaciones, el cuaderno de trabajo en PDF, el ZIP de recursos y las plantillas del curso.
- El código base del curso (`04 Código Base/`): el Laboratorio 1 lo usó como punto de partida y lo completó en el paquete `laboratorio_1/hidrodatos/`, que el Laboratorio 2 amplía con la capa de calidad.
- Material de actividades posteriores: catálogo v2 y muestra de la Actividad 2.1.
