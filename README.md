# Curso 11 · Procesos ETL/ELT Avanzados y Calidad de Datos

| | |
|---|---|
| **Estudiante** | José Luis Muñoz |
| **Correo** | jluis.munoz@usma.com.pa |
| **Programa** | Diplomado Ingeniería de Datos |
| **Curso** | Curso 11 - Procesos ETL/ELT Avanzados y Calidad de Datos |
| **Profesor** | Ing. Samuel Díaz |
| **Caso integrador** | HidroDatos (datos ficticios con fines didácticos) |

Repositorio de las actividades y laboratorios del curso. Todos trabajan sobre el caso **HidroDatos**: cinco fuentes de datos de mantenimiento e hidrometeorología que se integran con un pipeline ELT en arquitectura medallón (**Bronze → Silver → Gold**) sobre PostgreSQL + PostGIS instalados en el equipo (probado con PostgreSQL 17 y PostGIS 3.6). Desde el Laboratorio 3, el pipeline se orquesta con **Apache Airflow 3** (probado con 3.4.1).

| ID | Fuente | Formato | Patrón de carga |
|---|---|---|---|
| F1 | Órdenes de trabajo | PostgreSQL · `mant.ordenes_trabajo` | Incremental por `updated_at` |
| F2 | Catálogo de activos | CSV | Completa |
| F3 | Lecturas hidrometeorológicas | API REST (`?desde=`) · extracto en CSV | Incremental por `ts` |
| F4 | Estaciones | GeoPackage (EPSG:32617) | Completa |
| F5 | Subcuencas | Shapefile (EPSG:4326) | Completa |

---

## Cómo empezar

Si es la primera vez que usa este repositorio, siga este orden. Cada paso enlaza a la sección que lo explica.

1. **Instalar y preparar PostgreSQL con PostGIS**, crear el usuario `hidro`, la base `hidrodatos` y cargar F1 → [Puesta en marcha, sección 1](#1-base-de-datos-postgresqlpostgis-desde-cero-fuente-f1).
2. **Crear el entorno de Python** e instalar las librerías → [sección 2](#2-entorno-de-python).
3. **Configurar la conexión** en el archivo `.env` → [sección 3](#3-variables-de-conexión).
4. **Instalar QGIS** y abrir el proyecto con los mapas (opcional, para ver la parte geoespacial) → [sección 4](#4-qgis-desde-cero).
5. **Instalar Apache Airflow** (solo para el Laboratorio 3) → [sección 5](#5-apache-airflow-laboratorio-3).
6. **Seguir la guía de cada actividad**, en orden, porque cada una parte de la anterior:

| Orden | Guía paso a paso | Qué se aprende |
|---|---|---|
| 1 | [`actividad_1.3/README.md`](actividad_1.3/README.md) | Perfilar las 5 fuentes y decidir cómo cargarlas |
| 2 | [`laboratorio_1/README.md`](laboratorio_1/README.md) | Construir el pipeline Bronze → Silver → Gold |
| 3 | [`laboratorio_2/README.md`](laboratorio_2/README.md) | Agregar reglas de calidad, cuarentena y reporte |
| 4 | [`laboratorio_3/README.md`](laboratorio_3/README.md) | Orquestar el pipeline con Airflow: reintentos, alertas, auditoría, linaje y monitoreo |

Cada carpeta tiene además un `respuestas_cuaderno.md` con las tablas del cuaderno de trabajo ya completadas.

---

## Contenido

| Actividad | Sesión | Tipo | Carpeta o archivo | Estado |
|---|---|---|---|---|
| 1.3 · Perfilado de fuentes del caso | 1 | Formativa | [`actividad_1.3/`](actividad_1.3/README.md) | ✅ |
| **Laboratorio No. 1** · Construcción de un pipeline ETL/ELT multifuente | 1 | Sumativa 20 % | [`laboratorio_1/`](laboratorio_1/README.md) | ✅ |
| **Laboratorio No. 2** · Validación y calidad de datos en el pipeline | 2 | Sumativa 20 % | [`laboratorio_2/`](laboratorio_2/README.md) | ✅ |
| **Laboratorio No. 3** · Orquestación, trazabilidad y monitoreo | 3 | Sumativa 20 % | [`laboratorio_3/`](laboratorio_3/README.md) | ✅ |

### Actividad 1.3 · Perfilado de fuentes

Notebook que perfila las cinco fuentes: filas, clave, nulos, duplicados y, para las fuentes geoespaciales, CRS y validez de las geometrías. Con ese perfil se decide el patrón de carga y el destino en Bronze.

Notebook: `actividad_1.3/actividad_1.3_jlmunoz.ipynb`. La guía paso a paso está en [`actividad_1.3/README.md`](actividad_1.3/README.md) y la tabla del cuaderno (pág. 8) en `actividad_1.3/respuestas_cuaderno.md`. En `actividad_1.3/evidencias/` está `Boceto_Flujo_HidroDatos.png` (fuente editable: `boceto_flujo_hidrodatos.html`), el boceto del flujo fuente → Bronze → Silver → Gold, el diseño **previo** a la implementación.

### Laboratorio No. 1 · Pipeline ETL/ELT multifuente

Pipeline en Python y SQL que extrae las 5 fuentes y las carga en Bronze, Silver y Gold, con carga incremental, idempotencia y manejo de errores. Se construyó paso a paso (Pasos 0 a 8 del cuaderno); el detalle de cada decisión está en [`laboratorio_1/README.md`](laboratorio_1/README.md).

| Componente | Contenido |
|---|---|
| `laboratorio_1/hidrodatos/` | Paquete Python separado por responsabilidad: `config`, `db`, `control`, `entorno`, `extraccion`, `bronze`, `silver`, `gold`, `verificacion` y `pipeline` |
| `laboratorio_1/sql/` | Transformaciones ELT ejecutadas dentro de PostgreSQL: homologación, 5 tablas Silver y 2 productos Gold |
| `laboratorio_1/laboratorio_1.ipynb` | Ejecución paso a paso con todas las evidencias |
| `laboratorio_1/respuestas_cuaderno.md` | Las 5 tablas del cuaderno (págs. 9 a 11), llenas con resultados reales |
| `laboratorio_1/evidencias/` | Diagrama de flujo del pipeline implementado (PNG y su fuente HTML) y mapas QGIS |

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
| `laboratorio_2/evidencias/` | Mapa de las validaciones geoespaciales (PNG y SVG) y mapas QGIS |

**Resultados principales:**
- **Matriz de 21 reglas** (12 de F3, 5 geoespaciales, 4 de F1): 11 críticas y 10 advertencias.
- **Pandera:** de 53 962 lecturas, 250 copias exactas se descartan, 480 van a cuarentena y 53 232 pasan a Silver, con 80 advertencias registradas. Coincide regla por regla con la línea base medida en SQL.
- **Cuarentena:** reproceso de registros corregidos (10 temperaturas recuperadas) sin duplicar lo que llega otra vez.
- **Geoespacial:** SC-07 reparada con `make_valid` y sin la parte que invadía SC-08. EST-040, con coordenada (0, 0), queda sin geometría. EST-038, fuera de la cuenca, y el solapamiento SC-07 × SC-11 quedan registrados para el productor.
- **Reporte de calidad:** 5 dimensiones en verde y 2 en amarillo (integridad referencial 99,82 % y validez geoespacial 98,08 %). **Decisión: publicar con advertencia.** Con un rojo, el pipeline retiene el lote: no construye Gold ni mueve la marca de agua (probado con 6 % de lluvia nula y con F4 en otro CRS).

### Laboratorio No. 3 · Orquestación, trazabilidad y monitoreo

Pone el pipeline del Laboratorio 2 a correr como el DAG `hidrodatos_diario` de **Apache Airflow 3**, con el diseño de la Actividad 3.1, y le agrega auditoría por intento, linaje operativo, métricas con umbrales, alertas, un runbook y la bitácora técnica. El detalle está en [`laboratorio_3/README.md`](laboratorio_3/README.md).

| Archivo | Contenido |
|---|---|
| `laboratorio_3/dags/hidrodatos_diario.py` | El DAG: 11 tareas, diario a las 05:00 (Panamá), reintentos por tarea (exponencial ×2 en la API), tiempo máximo, alerta ante fallas y SLA con `DeadlineAlert` |
| `laboratorio_3/hidrodatos/` | Paquete del Laboratorio 2 más `tareas` (cada tarea del DAG), `alertas`, `observabilidad` y `orquestador` |
| `laboratorio_3/sql/09_observabilidad.sql` | Columna `intento` en la auditoría, tablas de alertas, métricas y linaje, y la vista `registro_ejecuciones` |
| `laboratorio_3/laboratorio_3.ipynb` | Lanza las ejecuciones en Airflow y muestra la evidencia, incluidas las cuatro fallas |
| `laboratorio_3/respuestas_cuaderno.md` | Las tablas del cuaderno (págs. 18 a 22) y la reflexión |
| `laboratorio_3/runbook.md` · `bitacora_tecnica.md` | Manual de operación y bitácora de las sesiones 1 a 3 |
| `laboratorio_3/evidencias/` | Grafo del DAG y linaje de `gold.lluvia_subcuenca_diaria` (PNG y Mermaid) |

**Resultados principales:**
- **10 ejecuciones en Airflow:** carga inicial (117 492 filas leídas), incremental (solo las 35 órdenes que cambió el script 03), cuatro fallas y sus cuatro recuperaciones.
- **Cuatro fallas detectadas, alertadas y recuperadas:** API caída (5 intentos con espera exponencial; las demás fuentes llegan a Gold), CSV con columnas renombradas (falla en el primer intento, sin reintentos), 30 % de lecturas negativas (lote retenido, Gold intacto) y SLA vencido (aviso del planificador en 2 segundos).
- **Cinco métricas por ejecución** (volumen, frescura, duración, tasa de rechazo y errores de tarea) con umbrales, y alertas en `etl_control.alertas`, en un archivo de registro y, opcionalmente, en Teams.

---

## Estructura del repositorio

```
curso_11/
├── README.md                        # Este archivo: guía general del curso
├── requirements.txt                 # Dependencias de Python (versiones fijas)
├── .env.ejemplo                     # Plantilla de conexión → copiar a .env
├── actividad_1.3/                   # Actividad 1.3 (ver su README)
│   ├── actividad_1.3_jlmunoz.ipynb
│   ├── respuestas_cuaderno.md
│   ├── README.md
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
├── laboratorio_3/                   # Laboratorio No. 3 (ver su README)
│   ├── dags/hidrodatos_diario.py    # DAG de Airflow 3
│   ├── hidrodatos/                  # Paquete del Laboratorio 2 + tareas, alertas y observabilidad
│   ├── sql/                         # Scripts del Laboratorio 2 + observabilidad (09)
│   ├── evidencias/                  # Grafo del DAG y linaje
│   ├── laboratorio_3.ipynb
│   ├── respuestas_cuaderno.md
│   ├── runbook.md
│   ├── bitacora_tecnica.md
│   └── README.md
├── qgis/                            # Proyecto QGIS y script que exporta los mapas
└── Recursos-Cuaderno-de-trabajo/    # Material del curso que usan las actividades
    ├── 01-Datasets/
    │   ├── F1_ordenes_trabajo/LEEME.txt
    │   ├── F2_activos/activos_catalogo.csv
    │   ├── F2_activos/activos_catalogo_v2_esquema_cambiado.csv   # Falla 2 del Laboratorio 3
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
- **QGIS 3.34 o superior** (opcional, para ver las capas geoespaciales y regenerar los mapas; probado con 3.44)
- **Apache Airflow 3** (solo el Laboratorio 3; probado con 3.4.1 sobre Python 3.12), en un entorno virtual propio. En Windows, dentro de WSL 2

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
| `API_URL` | API simulada de F3 (Laboratorios 1, 2 y 3) · por defecto `http://localhost:8000` |
| `DATOS_DIR` | Carpeta de datasets, relativa a la raíz del repositorio |
| `AIRFLOW_BIN` · `AIRFLOW_HOME` | Laboratorio 3: el ejecutable `airflow` y la carpeta de configuración de su instalación de Airflow |
| `ALERTA_WEBHOOK_URL` · `ALERTA_DESTINATARIO` | Laboratorio 3 (opcionales): webhook de Teams para las alertas y nombre del responsable |

### 4. QGIS desde cero

QGIS es un programa gratuito para ver y analizar datos geográficos. En este curso sirve para **ver** lo que el pipeline hace con las estaciones (F4) y las subcuencas (F5) y para **generar los mapas** que aparecen en los notebooks. No hace falta para ejecutar los notebooks: los mapas ya están en las carpetas `evidencias/qgis/`.

**Conceptos mínimos:**

| Concepto | Qué es |
|---|---|
| Capa | Un conjunto de datos dibujado en el mapa: por ejemplo, la tabla `silver.estaciones` |
| CRS | Sistema de referencia de coordenadas: dice si los números de la geometría son grados (EPSG:4326) o metros (EPSG:32617) |
| Proyecto (`.qgs`) | Archivo que guarda qué capas se muestran, con qué colores y desde qué base de datos |
| Diseño de impresión | Una hoja con mapa, título y leyenda lista para exportar a imagen (en QGIS en inglés, *layout*) |

#### Paso 1 · Instalar QGIS

<details>
<summary><b>Mac</b></summary>

Descargue el instalador desde [qgis.org](https://qgis.org/download/) (versión *Long Term Release* o la más reciente) o use Homebrew:

```bash
brew install --cask qgis
```

La primera vez, si macOS dice que no puede verificar la app, ábrala con clic derecho → **Abrir**.
</details>

<details>
<summary><b>Windows</b></summary>

Descargue el instalador independiente (*standalone installer*) desde [qgis.org](https://qgis.org/download/) y siga el asistente con las opciones por defecto. Queda en `C:\Program Files\QGIS 3.xx\`.
</details>

<details>
<summary><b>Linux (Ubuntu/Debian)</b></summary>

```bash
sudo apt install qgis python3-qgis
```
</details>

#### Paso 2 · Abrir el proyecto del curso

1. Compruebe que PostgreSQL está encendido: `pg_isready -h localhost`.
2. Ejecute al menos una vez los notebooks de los laboratorios: las capas leen las tablas que ellos crean (Bronze, Silver, Gold y la cuarentena).
3. En QGIS: **Proyecto → Abrir** (*Project → Open*) y elija `qgis/hidrodatos.qgs`.
4. QGIS pedirá usuario y contraseña de la base: escriba `hidro` y su contraseña (la de `PG_URL` en `.env`) y marque **Guardar**. El proyecto no guarda contraseñas, para que no lleguen a Git.

El proyecto se conecta a `localhost` en el puerto de su `PG_URL`. Si cambia el puerto o el usuario, regenere el proyecto con el script del Paso 5.

#### Paso 3 · Moverse por el mapa

- **Panel de capas** (izquierda): cada grupo corresponde a un mapa de una actividad. Active o desactive capas con su casilla.
- **Acercar a una capa**: clic derecho sobre ella → **Zoom a la capa** (*Zoom to Layer*).
- **Ver los datos**: clic derecho → **Abrir tabla de atributos** (*Open Attribute Table*).
- **Ver el CRS de una capa**: clic derecho → **Propiedades → Información**.
- **Consultar un elemento**: herramienta **Identificar objetos** (icono con una «i») y clic sobre el punto o polígono.

| Grupo de capas | Actividad | Qué muestra |
|---|---|---|
| 1.3 · Fuentes F4 y F5 en su CRS original | Actividad 1.3 | F5 en grados y F4 en metros, tal como llegan a Bronze |
| Lab 1 · SC-07 de Bronze a Silver | Laboratorio 1 | La subcuenca inválida antes y después de `ST_MakeValid` |
| Lab 1 · Unión espacial ST_Within | Laboratorio 1 | Qué estaciones caen dentro de una subcuenca y cuáles no |
| Lab 2 · Hallazgos geoespaciales G01–G05 | Laboratorio 2 | Correcciones y hallazgos de la validación geoespacial |
| Lab 2 · Lluvia en Gold | Laboratorio 2 | Lluvia total por subcuenca después de la cuarentena |

#### Paso 4 · Agregar una tabla de la base a mano (opcional)

Sirve para explorar cualquier otra tabla geoespacial del proyecto:

1. Panel **Navegador** (*Browser*) → clic derecho en **PostgreSQL** → **Nueva conexión**.
2. Nombre `hidrodatos`, host `localhost`, puerto el de su `PG_URL`, base de datos `hidrodatos`. En **Autenticación → Básica**, usuario `hidro` y su contraseña.
3. **Probar conexión** y **Aceptar**.
4. Despliegue la conexión y el esquema (`bronze`, `silver`, `gold`) y arrastre la tabla al mapa.

#### Paso 5 · Exportar los mapas de los notebooks

**A mano, desde QGIS:** **Proyecto → Administrador de diseños** (*Project → Layout Manager*), abra el diseño que quiera y use **Diseño → Exportar como imagen** (*Layout → Export as Image*).

**Automático, con el script del curso:** `qgis/generar_mapas.py` vuelve a crear el proyecto y exporta los 5 mapas en las carpetas `evidencias/qgis/` de cada actividad, que es de donde los toman los notebooks. Se ejecuta desde la raíz del repositorio con el **Python que trae QGIS** (no con el del venv, porque ahí no está la librería de QGIS):

| Sistema | Comando |
|---|---|
| Mac | `/Applications/QGIS.app/Contents/MacOS/python qgis/generar_mapas.py` |
| Windows | `"C:\Program Files\QGIS 3.xx\bin\python-qgis.bat" qgis\generar_mapas.py` |
| Linux | `python3 qgis/generar_mapas.py` |

Los mapas muestran el estado **actual** de la base. Para que coincidan con un notebook, ejecute antes ese notebook y después el script. El detalle de cada mapa está en [`qgis/README.md`](qgis/README.md).

---

### 5. Apache Airflow (Laboratorio 3)

El Laboratorio 3 ejecuta el pipeline como un DAG de Airflow. Airflow se instala **en su propio entorno virtual**, separado del `venv/` del proyecto, porque necesita otras versiones de algunas librerías (por ejemplo, SQLAlchemy 2.0 frente a 2.1).

Resumen (los pasos completos, con el script de arranque y cómo entrar a la interfaz, están en [`laboratorio_3/README.md`](laboratorio_3/README.md), Pasos 1 a 3):

```bash
mkdir -p ~/airflow-local && cd ~/airflow-local
python3.12 -m venv .venv
.venv/bin/pip install "apache-airflow==3.4.1" \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.12.txt"
mkdir -p dags home
# Enlazar el DAG del repositorio (desde la raíz del repo):
ln -s "$PWD/laboratorio_3/dags/hidrodatos_diario.py" ~/airflow-local/dags/hidrodatos_diario.py
```

Se enciende con `~/airflow-local/start.sh` (`airflow standalone` en el puerto 8081) y la interfaz queda en **http://localhost:8081**. En Windows, Airflow solo corre dentro de **WSL 2**.

---

## Ejecutar las actividades

En VS Code: **File → Open Folder** sobre la **raíz del repositorio** (no abra solo el `.ipynb` ni una subcarpeta) y, en **Select Kernel**, elija **"Python (venv curso_11 HidroDatos)"**.

| Actividad | Antes de ejecutar | Notebook | Tiempo | Guía paso a paso |
|---|---|---|---|---|
| 1.3 | PostgreSQL encendido | `actividad_1.3/actividad_1.3_jlmunoz.ipynb` | segundos | [`actividad_1.3/README.md`](actividad_1.3/README.md) |
| Laboratorio 1 | PostgreSQL y la API de F3 encendidos | `laboratorio_1/laboratorio_1.ipynb` | unos 2 minutos | [`laboratorio_1/README.md`](laboratorio_1/README.md) |
| Laboratorio 2 | PostgreSQL y la API de F3 encendidos | `laboratorio_2/laboratorio_2.ipynb` | unos 25 segundos | [`laboratorio_2/README.md`](laboratorio_2/README.md) |
| Laboratorio 3 | PostgreSQL, la API de F3 y **Airflow** encendidos, con el DAG enlazado | `laboratorio_3/laboratorio_3.ipynb` | unos 10 minutos | [`laboratorio_3/README.md`](laboratorio_3/README.md) |

La API simulada de F3 se enciende en una terminal aparte, desde la raíz del repositorio, y se deja corriendo:

```bash
venv/bin/python Recursos-Cuaderno-de-trabajo/01-Datasets/F3_lecturas_api/api_lecturas_mock.py --puerto 8000
```

En Windows: `venv\Scripts\python Recursos-Cuaderno-de-trabajo\01-Datasets\F3_lecturas_api\api_lecturas_mock.py --puerto 8000`.

Los notebooks de los laboratorios son **reproducibles**: su Paso 0 reinicia las capas Bronze, Silver y Gold, así que cada ejecución da los mismos resultados.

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
| `ModuleNotFoundError: No module named 'hidrodatos'` | El notebook de cada laboratorio debe ejecutarse con su carpeta (`laboratorio_1/`, `laboratorio_2/` o `laboratorio_3/`, todas en la raíz del repositorio) como directorio de trabajo (es lo normal al abrirlo desde VS Code o Jupyter). |
| `Airflow no encuentra el DAG hidrodatos_diario` (Laboratorio 3) | Airflow no está encendido, falta el enlace en su carpeta `dags/` o `AIRFLOW_BIN`/`AIRFLOW_HOME` del `.env` no apuntan a su instalación. Ver `laboratorio_3/README.md`, «Si algo falla». |
| `La API no respondió después de 3 intentos` en los laboratorios | La API simulada de F3 no está encendida en el puerto 8000. Iníciela (ver arriba) y vuelva a ejecutar. |
| `KeyError: 'id_subcuenca'` | El shapefile limita los nombres de columna a 10 caracteres: la clave se llama `id_subcuen`. |

---

## Qué NO incluye este repositorio

Por diseño (ver `.gitignore`), no se versionan:

- Archivos `.env` con credenciales reales.
- El entorno virtual `venv/`.
- Presentaciones, el cuaderno de trabajo en PDF, el ZIP de recursos y las plantillas del curso.
- El código base del curso (`04 Código Base/`): el Laboratorio 1 lo usó como punto de partida y lo completó en el paquete `laboratorio_1/hidrodatos/`, que el Laboratorio 2 amplía con la capa de calidad y el Laboratorio 3 orquesta con Airflow.
- La muestra de la Actividad 2.1 (no la usa ninguna actividad del repositorio).
- La Actividad 3.1 (diseño del DAG): se entrega en el cuaderno; su resultado es la base del DAG del Laboratorio 3.
- La instalación de Airflow (`~/airflow-local`): vive fuera del repositorio; solo se versiona el DAG.
