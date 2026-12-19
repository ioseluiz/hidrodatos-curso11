# Laboratorio No. 3 · Orquestación, trazabilidad y monitoreo

**Curso 11 · Sesión 3 · Sumativa 20 %** · Caso HidroDatos

El pipeline de los laboratorios 1 y 2 pasa a ejecutarse como un **DAG de Apache Airflow 3** con el diseño de la Actividad 3.1: programación diaria, dependencias, reintentos con espera exponencial, alertas, auditoría por intento, linaje operativo, métricas con umbrales y cuatro fallas simuladas. Se entregan también el manual de operación (runbook) y la bitácora técnica.

---

## Guía paso a paso (para principiantes)

### Conceptos básicos

| Concepto | Qué es | En este laboratorio |
|---|---|---|
| **Orquestador** | Programa que decide *cuándo* y *en qué orden* corren las tareas, las reintenta si fallan y avisa | Apache Airflow 3.4 |
| **DAG** | Grafo dirigido sin ciclos: las tareas y las flechas que dicen cuál va después de cuál | `hidrodatos_diario`, 11 tareas |
| **Tarea** | Un paso del pipeline que Airflow ejecuta y puede reintentar por separado | `extraer_lecturas`, `cargar_silver`, … |
| **Ejecución (DAG run)** | Una pasada completa del DAG. Tiene un `run_id` y una *fecha lógica* | `scheduled__2026-12-19T10:00:00+00:00` |
| **Reintento** | Volver a correr una tarea que falló, tras una espera | La API: 4 reintentos, esperas que se duplican |
| **XCom** | Mensajes pequeños que una tarea deja para las siguientes | La marca de agua propuesta, qué fuentes llegaron |
| **Callback** | Función que Airflow llama cuando pasa algo | `alerta_falla` cuando una tarea falla definitivamente |
| **SLA de frescura** | Compromiso de hora: los datos del día deben estar listos antes de una hora | Gold antes de las 06:00 |
| **Linaje** | De dónde viene cada dato: qué tarea leyó qué y escribió dónde | `etl_control.linaje` |
| **Observabilidad** | Medir cada ejecución (volumen, frescura, duración, rechazo, errores) y alertar cuando algo se sale de lo normal | Tarea `monitorear` |

### Antes de empezar

Necesita lo de los laboratorios anteriores, funcionando:

- PostgreSQL con PostGIS, la base `hidrodatos` y el usuario `hidro` (README principal, Pasos 1 a 5).
- El entorno virtual del proyecto `venv/` con `requirements.txt` instalado, y el kernel de Jupyter **«Python (venv curso_11 HidroDatos)»**.
- El archivo `.env` en la raíz del repositorio.

### Paso 1 · Instalar Apache Airflow en su equipo

Airflow se instala en **su propio entorno virtual**, separado del proyecto: usa otras versiones de algunas librerías (SQLAlchemy 2.0 frente a 2.1 del proyecto) y mezclarlas rompe uno de los dos.

**Mac o Linux:**

```bash
mkdir -p ~/airflow-local && cd ~/airflow-local
python3.12 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install "apache-airflow==3.4.1" \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.12.txt"
mkdir -p dags home
```

El archivo de *constraints* fija las versiones exactas que Airflow probó; sin él, `pip` puede elegir combinaciones que no funcionan.

**Windows:** Airflow no corre de forma nativa en Windows. Use **WSL 2** (Ubuntu) y siga los pasos de Linux dentro de WSL, o use la variante con Docker del README principal.

Cree el script de arranque `~/airflow-local/start.sh` (en Mac/Linux):

```bash
#!/bin/zsh
# Airflow local (standalone) -> http://localhost:8081
cd "$(dirname "$0")"
export AIRFLOW_HOME="$PWD/home"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__API__PORT=8081
export AIRFLOW__API__BASE_URL=http://localhost:8081
mkdir -p dags home
export PATH="$PWD/.venv/bin:$PATH"
exec airflow standalone
```

```bash
chmod +x ~/airflow-local/start.sh
```

Se usa el puerto **8081** para no chocar con otros servicios en el 8080. `airflow standalone` arranca en un solo comando la base de datos interna, el planificador, el procesador de DAGs, el *triggerer* y la interfaz web: es la forma recomendada para trabajar en un equipo personal.

### Paso 2 · Conectar el DAG del repositorio con Airflow

Airflow solo ve los DAG de su carpeta `dags/`. En lugar de copiar el archivo (y tener dos versiones), se crea un **enlace simbólico** al del repositorio:

```bash
ln -s "$PWD/laboratorio_3/dags/hidrodatos_diario.py" ~/airflow-local/dags/hidrodatos_diario.py   # desde la raíz del repo
```

El DAG encuentra solo el resto del proyecto (el paquete `hidrodatos`, el `venv/` y el `.env`) a partir de la ubicación real del archivo. Si su venv está en otro lugar, defina `HIDRODATOS_PYTHON` con la ruta de su Python.

Agregue al `.env` las rutas de su Airflow (ya están en `.env.ejemplo`):

```bash
AIRFLOW_BIN=~/airflow-local/.venv/bin/airflow
AIRFLOW_HOME=~/airflow-local/home
```

### Paso 3 · Encender Airflow y entrar a la interfaz

```bash
~/airflow-local/start.sh
```

Deje esa terminal abierta. La primera vez tarda un minuto. Luego:

1. Abra **http://localhost:8081**.
2. Usuario: `admin`. La contraseña la genera Airflow la primera vez y la guarda en `~/airflow-local/home/simple_auth_manager_passwords.json.generated` (también aparece en la terminal).
3. En **Dags** debe aparecer `hidrodatos_diario`. Si no aparece en un minuto, revise el enlace del Paso 2 y busque errores en la pestaña **Import errors**.
4. Active el DAG con el interruptor de la izquierda. Con `catchup=False`, Airflow crea **una sola** ejecución (la de las 05:00 de hoy, si ya pasó) y luego una cada día a las 05:00.

Comprobación por línea de comandos:

```bash
curl -s http://localhost:8081/api/v2/monitor/health     # todo «healthy»
```

### Paso 4 · Encender la API de F3

Igual que en los laboratorios anteriores, en otra terminal, desde la raíz del repositorio:

```bash
venv/bin/python Recursos-Cuaderno-de-trabajo/01-Datasets/F3_lecturas_api/api_lecturas_mock.py --puerto 8000
```

(Si no está encendida, el notebook la enciende.)

### Paso 5 · Ejecutar el notebook

Abra `laboratorio_3/laboratorio_3.ipynb`, elija el kernel **«Python (venv curso_11 HidroDatos)»** y pulse **Run All**. Tarda unos 10 minutos: la mayor parte es la falla de la API, que espera sus reintentos.

El notebook **no ejecuta el pipeline por su cuenta**: le pide a Airflow cada ejecución (como el botón *Trigger*), espera a que termine y muestra lo que quedó en la base.

| Parte del notebook | Qué hace | Qué debe ver |
|---|---|---|
| Paso 0 | Reinicia el entorno, baja las esperas de los reintentos al 5 % y comprueba Airflow y la API | Airflow «healthy», próxima ejecución a las 05:00 (Panamá) |
| Pasos 1 y 2 | Explica las tareas y muestra el diseño tal como está en el archivo del DAG | Tabla de 11 tareas con reintentos, esperas y tiempos máximos; grafo del DAG |
| Ejecución 1 | Carga inicial | Todas las tareas en `success`; ~62 000 órdenes y ~54 000 lecturas leídas |
| Ejecución 2 | El script 03 cambia 35 órdenes en F1 y se ejecuta de nuevo | `extraer_ordenes` lee solo 35 filas |
| Paso 3 | Auditoría por intento y registro por ejecución | Una fila por tarea e intento; vista `registro_ejecuciones` |
| Paso 4 | Linaje de la ejecución incremental y del indicador `gold.lluvia_subcuenca_diaria` | Tabla entrada → salida y cadena de la fuente a Gold |
| Paso 5 | Métricas de la ejecución incremental | Ocho métricas, todas `ok` o con su motivo |
| Paso 6 | Cuatro fallas, cada una con su recuperación | Ver la tabla siguiente |
| Final | Registro de ejecuciones, todas las alertas, estado de métricas; devuelve las esperas a su valor real | — |

**Las cuatro fallas:**

| Falla | Cómo se provoca | Qué debe pasar |
|---|---|---|
| 1 · API no disponible | `--conf '{"simular": "api_caida"}'`: F3 apunta a un puerto vacío | `extraer_lecturas` hace 5 intentos con esperas crecientes, falla y alerta; las demás fuentes llegan a Gold; la marca de F3 no se mueve |
| 2 · Cambio de esquema en CSV | `{"simular": "esquema_csv"}`: F2 lee el CSV del curso con columnas renombradas | `extraer_activos` falla **en el primer intento, sin reintentos** (error de datos) y alerta; Bronze conserva el catálogo anterior |
| 3 · 30 % de lecturas negativas | API del curso en modo `negativos` (puerto 8001) y `{"simular": "lecturas_negativas"}` | Cuarentena, lote retenido por el reporte, alerta por tasa de rechazo; Gold no se toca |
| 4 · Supera el SLA | Ejecución con fecha lógica 3 h atrás (como si arrancara tarde) | La `DeadlineAlert` avisa al vencer el plazo; `monitorear` marca la frescura en crítica |

### Paso 6 · Ver lo mismo en la interfaz de Airflow (capturas)

Para las evidencias del cuaderno, en **http://localhost:8081 → Dags → hidrodatos_diario**:

- **Grid:** una columna por ejecución y una fila por tarea; verde = éxito, rojo = falla, naranja = `upstream_failed`. Ahí se ven juntas las ejecuciones exitosas y las fallidas.
- **Graph:** el grafo del DAG con el estado de cada tarea en la ejecución elegida.
- Al hacer clic en una tarea → **Logs**: la salida completa de cada intento (por ejemplo, los 5 intentos de `extraer_lecturas` en la falla 1).
- **Details** de una ejecución: su `conf` (la falla simulada) y su fecha lógica.

### Paso 7 · Revisar los resultados en la base

```bash
psql -h localhost -p 5434 -U hidro -d hidrodatos     # use el puerto de su .env
```

```sql
-- Una fila por ejecución (tabla «Registro de ejecuciones» del cuaderno)
SELECT run_id, duracion_s, leidas, escritas_silver, rechazadas, intentos_fallidos, tareas_fallidas, estado
FROM etl_control.registro_ejecuciones ORDER BY inicio;

-- Los intentos de una tarea
SELECT run_id, intento, estado, left(mensaje_error, 80) FROM etl_control.auditoria_ejecucion
WHERE task_id = 'extraer_lecturas' ORDER BY inicio;

-- Alertas emitidas
SELECT fecha, tipo, task_id, metrica, severidad, left(mensaje, 90) FROM etl_control.alertas ORDER BY id;

-- Métricas de la última ejecución
SELECT metrica, detalle, valor, unidad, estado FROM etl_control.metricas_ejecucion
WHERE run_id = (SELECT run_id FROM etl_control.registro_ejecuciones ORDER BY inicio DESC LIMIT 1);

-- Linaje hacia un producto Gold
SELECT DISTINCT task_id, entrada, salida FROM etl_control.linaje WHERE salida LIKE 'gold.%';
```

### Paso 8 · Llenar el cuaderno

Las tablas de las páginas 18 a 22 están resueltas en [`respuestas_cuaderno.md`](respuestas_cuaderno.md), el manual de operación en [`runbook.md`](runbook.md) y la bitácora en [`bitacora_tecnica.md`](bitacora_tecnica.md).

### Si algo falla

| Problema | Solución |
|---|---|
| El DAG no aparece en la interfaz | Revise el enlace: `ls -la ~/airflow-local/dags/`. Busque el error en **Import errors** o con `airflow dags list-import-errors` |
| `Airflow no encuentra el DAG hidrodatos_diario` en el notebook | Airflow no está encendido o `AIRFLOW_BIN`/`AIRFLOW_HOME` del `.env` no apuntan a su instalación |
| Las tareas fallan con `No such file or directory: .../venv/bin/python` | El DAG no encuentra el venv del proyecto: defina `HIDRODATOS_PYTHON` antes de encender Airflow |
| Las tareas fallan con `password authentication failed` | El `.env` no tiene la contraseña correcta de `hidro` |
| Una ejecución queda en `queued` y no avanza | El DAG está pausado: actívelo en la interfaz o con `airflow dags unpause hidrodatos_diario` |
| La interfaz pide contraseña y no la tiene | Está en `~/airflow-local/home/simple_auth_manager_passwords.json.generated` |
| Los reintentos tardan minutos | La Variable `hidrodatos_escala_reintentos` vale 1 (tiempos reales). Para pruebas: `airflow variables set hidrodatos_escala_reintentos 0.05` |

---

## Estructura

```
laboratorio_3/
├── README.md                       ← esta guía
├── laboratorio_3.ipynb             ← notebook ejecutado (lanza el DAG y muestra la evidencia)
├── respuestas_cuaderno.md          ← tablas del cuaderno, páginas 18 a 22
├── runbook.md                      ← manual de operación (plantilla del curso completada)
├── bitacora_tecnica.md             ← bitácora de las sesiones 1 a 3
├── dags/
│   └── hidrodatos_diario.py        ← el DAG de Airflow 3
├── hidrodatos/                     ← paquete del Laboratorio 2 + módulos nuevos
│   ├── tareas.py                   ← cada tarea del DAG como función + programa (CLI)
│   ├── alertas.py                  ← alertas: tabla, archivo y webhook opcional
│   ├── observabilidad.py           ← métricas con umbral (tarea monitorear)
│   ├── orquestador.py              ← manejar Airflow y la API desde el notebook
│   └── …                           ← extraccion, bronze, silver, gold, calidad, geo, reporte (labs 1 y 2)
├── sql/
│   ├── 01 … 08                     ← scripts de los laboratorios 1 y 2
│   └── 09_observabilidad.sql       ← intento, alertas, métricas, linaje y vista registro_ejecuciones
└── evidencias/
    ├── dag_hidrodatos_diario.png / .mmd     ← grafo del DAG
    └── linaje_lluvia_subcuenca.png / .mmd   ← linaje de gold.lluvia_subcuenca_diaria
```

## Decisiones tomadas

**Airflow y el proyecto en entornos separados.** Airflow 3.4.1 necesita SQLAlchemy 2.0 y el proyecto usa 2.1 (y pandas, GeoPandas, Pandera, que Airflow no tiene). Cada tarea es un `PythonOperator` que ejecuta `python -m hidrodatos.tareas <tarea> '<json>'` con el Python del venv del proyecto, desde `laboratorio_3/`. La última línea de la salida (`RESULTADO {...}`) se convierte en el XCom de la tarea. Si Airflow corta la tarea por `execution_timeout`, el proceso hijo se mata.

**Dos clases de error.** Código de salida 3 = error de datos (contrato de F2 incumplido, lote de F3 con estructura inválida, capa geoespacial retenida, reporte «Retener el lote»): el DAG lanza `AirflowFailException` y Airflow **no** reintenta, porque repetir daría lo mismo. Cualquier otro error es transitorio y se reintenta.

**Reintentos y espera exponencial.** Son los de la Actividad 3.1 y se leen de la tabla `DISENO` del DAG. En Airflow 3, `retry_exponential_backoff` es un multiplicador: `True` vale 1 (sin espera exponencial), así que la API usa `2.0` con tope `max_retry_delay` de 10 min. Además, dentro de cada intento, `extraccion` prueba 3 veces la petición HTTP (esperas de 5 y 10 s): un corte de segundos no consume un reintento de Airflow.

**Continuación controlada.** `cargar_silver` usa `trigger_rule="all_done"`: corre aunque una fuente haya fallado, y el DAG le pasa qué tablas omitir según los XCom (una tarea fallida no deja XCom). Así una API caída no impide publicar órdenes y activos. `actualizar_marcas` solo mueve la marca de una fuente si su extracción (y, en F3, su validación) terminó bien.

**Estado de la ejecución.** Airflow decide el estado de una ejecución por sus últimas tareas. Como `monitorear` corre siempre, una ejecución con una fuente caída quedaba en `success`. Ahora `monitorear` guarda las métricas y luego **falla a propósito** si alguna tarea falló definitivamente, sin repetir la alerta (esa tarea ya avisó con su callback). La vista `registro_ejecuciones` usa la misma regla.

**Auditoría por intento.** `control.registrar_auditoria` recibe ahora el número de intento de Airflow; cada intento es una fila con su error. Así se ve cuántos reintentos necesitó una tarea y por qué.

**Alertas en tres lugares.** Siempre en `etl_control.alertas` y en `alertas.log`; además en Teams si se define `ALERTA_WEBHOOK_URL`. El callback de Airflow corre en el entorno de Airflow, así que llama a `python -m hidrodatos.alertas` igual que las tareas.

**SLA con `DeadlineAlert`.** Airflow 3 reemplazó los SLA de Airflow 2 por *Deadline Alerts*: el planificador avisa en cuanto vence el plazo (fecha lógica + 1 h), aunque la ejecución siga corriendo o esté colgada. La métrica de frescura de `monitorear` lo confirma al final sin duplicar la alerta. En las ejecuciones manuales sin fecha lógica, Airflow no crea el plazo; `monitorear` usa entonces la hora en que se pidió la ejecución.

**Escala de las esperas para demostraciones.** La Variable de Airflow `hidrodatos_escala_reintentos` (por defecto 1) multiplica las esperas. El notebook la baja a 0,05 para mostrar los reintentos en segundos y al final la devuelve a 1.

**Fallas simuladas sin tocar los datos del curso.** El DAG lee `dag_run.conf["simular"]` y la tarea afectada cambia de origen (otro puerto, el CSV v2 que trae el curso). Los archivos y scripts del curso no se modifican.

**Ajustes respecto al DAG de referencia del cuaderno.** Ver `respuestas_cuaderno.md`, sección 1.
