# Runbook · Pipeline hidrodatos_diario

> Manual de operación del Laboratorio No. 3, a partir de la plantilla del curso (`03 Plantillas/runbook_hidrodatos.md`). Está escrito para que alguien que **no** construyó el pipeline pueda operarlo. Los comandos son de **Apache Airflow 3** (la plantilla trae los de Airflow 2; donde cambian, se indica).

## 1. Propósito

- **Qué hace:** integra órdenes de trabajo (F1), catálogo de activos (F2), lecturas de la API (F3) y capas geoespaciales (F4, F5) en las capas Bronze → Silver → Gold de PostgreSQL/PostGIS. Entre Bronze y Silver valida la calidad: lo que no cumple va a cuarentena y, si el lote no alcanza los umbrales, se retiene.
- **Productos:** `gold.disponibilidad_activos_diaria`, `gold.lluvia_subcuenca_diaria` y el reporte de calidad del lote (`etl_control.reporte_calidad` y `etl_control.decision_lote`).
- **Usuarios:** el área de Mantenimiento (disponibilidad diaria de activos), el área de Hidrología (lluvia diaria por subcuenca, para la operación de los embalses) y el equipo de datos, que opera el pipeline.

## 2. Programación y dependencias

| Elemento | Valor |
|---|---|
| DAG | `hidrodatos_diario` (archivo `laboratorio_3/dags/hidrodatos_diario.py`) |
| Programación | diaria a las 05:00, hora de Panamá (`0 5 * * *`), `catchup = False`, una ejecución a la vez |
| Tareas | 4 extracciones en paralelo → `validar_calidad` (F3) y `validar_geo` (F4, F5) → `cargar_silver` → `reporte_calidad` → `construir_gold` → `actualizar_marcas` → `monitorear` |
| Reintentos | Por tarea (Actividad 3.1). La API: 4, base 2 min, **×2** en cada intento, tope 10 min. El resto: de 1 a 3 con espera constante. Un **error de datos** (esquema cambiado, lote retenido) no se reintenta |
| Tiempo máximo | De 2 a 20 min por tarea; 2 h para la ejecución completa |
| Dependencias externas | PostgreSQL `hidrodatos` (puerto del `.env`), API de lecturas (`API_URL`, puerto 8000), carpeta de archivos F2/F4/F5 (`DATOS_DIR`), venv del proyecto (`venv/`) |
| SLA de frescura | **Gold actualizado antes de las 06:00** (fecha lógica + 1 h). Lo vigila la `DeadlineAlert` del DAG, que avisa al vencer el plazo aunque la ejecución siga corriendo |
| Alertas | Tabla `etl_control.alertas`, archivo `laboratorio_3/alertas.log` y, si se configura `ALERTA_WEBHOOK_URL` en el `.env`, un canal de Teams |

## 3. Operación manual

Todos los comandos se ejecutan con el Airflow del equipo (en este proyecto, `~/airflow-local`, con `AIRFLOW_HOME=~/airflow-local/home`).

```bash
# Encender Airflow (interfaz en http://localhost:8081)
cd ~/airflow-local && ./start.sh

# Ejecutar ahora
airflow dags trigger hidrodatos_diario

# Ejecutar ahora simulando una falla (solo para pruebas)
airflow dags trigger hidrodatos_diario --conf '{"simular": "api_caida"}'

# Limpiar y reintentar solo una tarea fallida (y las que dependen de ella)
airflow tasks clear hidrodatos_diario -t extraer_lecturas -s 2026-11-20 -e 2026-11-20 -d -y

# Pausar o reanudar la programación diaria
airflow dags pause hidrodatos_diario
airflow dags unpause hidrodatos_diario
```

### Reprocesar una fecha

El pipeline lee **desde la marca de agua**, no por la fecha de la ejecución. Por eso `airflow backfill` (o `dags backfill` en Airflow 2) **no sirve** para reprocesar una fecha: lanza una ejecución con esa fecha lógica, pero lee lo mismo que una ejecución normal. Según el caso:

**Caso A · El dato de origen cambió.** Retroceda la marca de la fuente a justo antes de la fecha y lance una ejecución. Ejemplo para las lecturas del 30/10/2026:

```sql
UPDATE etl_control.watermark SET ultimo_valor = '2026-10-29 23:59:59' WHERE fuente = 'lecturas_api';
```

```bash
airflow dags trigger hidrodatos_diario
```

- Se vuelve a leer desde ese momento **en adelante**, pero el UPSERT solo escribe lo que cambió y Gold recalcula solo los días con cambios. Las demás fechas quedan igual.
- Al terminar bien, la marca vuelve sola a su valor más reciente.
- La lectura es estrictamente posterior a la marca (`>`): con `2026-10-30 00:00` se perdería la lectura de medianoche.
- En F1 (`ordenes_trabajo`) la marca es `updated_at`, la fecha de modificación de la orden, no la de apertura.

**Caso B · Solo hay que recalcular Gold** (Silver ya está correcto). Desde `laboratorio_3/`, con la fecha en `desde` y `hasta`:

```bash
../venv/bin/python -c "from hidrodatos import gold; print(gold.construir_gold('reproceso_2026-10-30', desde='2026-10-30', hasta='2026-10-30'))"
```

Borra e inserta solo ese día en los dos productos, en una transacción. Este comando no pasa por Airflow: no queda en la auditoría ni en el linaje, así que anótelo en la bitácora.

## 4. Fallas frecuentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `extraer_lecturas` falla tras 4 reintentos (alerta `falla_tarea`) | API caída o lenta | Compruebe la API: `curl http://localhost:8000/salud`. Las demás fuentes ya llegaron a Gold y la marca de F3 no se movió: cuando la API vuelva, lance `airflow dags trigger hidrodatos_diario` y se recuperan las lecturas pendientes. Si sigue caída, escale al productor de F3 |
| `extraer_activos` falla en el primer intento con «Cambio de esquema en F2» | El CSV llegó con columnas renombradas | **No reintente**: daría el mismo error. Bronze y Silver conservan el catálogo anterior. Pida al productor el archivo con el esquema del contrato (`id_activo, nombre, tipo, ubicacion_id, fecha_instalacion, criticidad`) o, si el cambio es acordado, actualice el contrato `COLUMNAS_F2` en `hidrodatos/tareas.py` y la homologación de Silver |
| `reporte_calidad` falla con «Retener el lote» y la tasa de rechazo pasa del umbral | Lote con datos anómalos (p. ej., lluvias negativas) | Gold y las marcas de agua no se tocaron. Revise `SELECT * FROM quarantine.resumen_rechazos;`, avise al productor de F3 y, cuando envíe datos corregidos, lance una ejecución: la marca no se movió, así que vuelve a pedir el mismo periodo |
| Gold sin datos del día (alerta `sla_frescura`) | El planificador estuvo apagado a las 05:00, la ejecución quedó en cola o una tarea anterior a Gold falló | Mire en la interfaz si hay una ejecución corriendo o fallida. Si Airflow estuvo apagado, enciéndalo: con `catchup=False` crea una sola ejecución y la marca de agua trae todo lo pendiente. Si falló una tarea, siga la fila correspondiente de esta tabla |
| `validar_geo` falla con «Capa retenida por CRS» | F4 o F5 llegó con un sistema de coordenadas distinto | Silver conserva la última versión buena de la capa. Pida el archivo en el CRS acordado (F4 EPSG:32617, F5 EPSG:4326) |
| Una tarea falla con «Timeout» | La base o la red están lentas | Airflow ya la reintentó. Revise la carga de PostgreSQL y vuelva a ejecutar con `airflow tasks clear ... -d` |

## 5. Dónde mirar

- **Logs:** interfaz de Airflow → DAG `hidrodatos_diario` → ejecución → tarea → *Logs*. Cada intento tiene su log, con la salida completa de la tarea.
- **Auditoría (una fila por intento):** `SELECT run_id, task_id, intento, estado, filas_leidas, filas_escritas, mensaje_error FROM etl_control.auditoria_ejecucion ORDER BY inicio DESC LIMIT 20;`
- **Resumen por ejecución:** `SELECT * FROM etl_control.registro_ejecuciones ORDER BY inicio DESC;`
- **Métricas:** `SELECT * FROM etl_control.metricas_ejecucion WHERE run_id = '<run_id>';`
- **Alertas:** `SELECT * FROM etl_control.alertas ORDER BY id DESC LIMIT 20;` y `laboratorio_3/alertas.log`
- **Linaje:** `SELECT task_id, entrada, salida, filas FROM etl_control.linaje WHERE run_id = '<run_id>';`
- **Marca de agua:** `SELECT * FROM etl_control.watermark;`
- **Cuarentena:** `SELECT * FROM quarantine.resumen_rechazos;`
- **Reporte de calidad:** `SELECT * FROM etl_control.reporte_calidad ORDER BY generado DESC;` y la decisión en `etl_control.decision_lote`

## 6. Contactos y escalamiento

| Nivel | Quién | Cuándo |
|---|---|---|
| 1 | Operador de turno del equipo de datos (destinatario de las alertas, `ALERTA_DESTINATARIO`) | Falla de una tarea |
| 2 | Responsable del pipeline / líder del equipo de datos | Falla que impide publicar Gold antes del SLA de las 06:00 |
| Productor F3 | Equipo de telemetría hidrometeorológica (dueño de la API) | Cambios de esquema o datos anómalos en la API |
| Productor F2 | Área de Mantenimiento (dueña del catálogo de activos) | Cambios de esquema en el CSV del catálogo |

> En el laboratorio, los contactos son roles: en una operación real, cada fila lleva nombre, correo y teléfono.
