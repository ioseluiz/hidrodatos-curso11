# Laboratorio No. 1 · Pipeline ETL/ELT multifuente · HidroDatos

**Curso 11 · Procesos ETL/ELT Avanzados y Calidad de Datos** · Sumativa 20 % · Python, SQL y PostgreSQL/PostGIS

Pipeline que extrae datos de cinco fuentes del caso HidroDatos y los carga en **Bronze → Silver → Gold**, con carga incremental, idempotencia y manejo de errores.

## Estructura

```
laboratorio_1/
├── README.md               # Este archivo: guía y lista de evidencias
├── respuestas_cuaderno.md  # Tablas del cuaderno (págs. 9 a 11) llenas con resultados reales
├── laboratorio_1.ipynb     # Ejecución paso a paso con resultados (evidencia)
├── etl_hidrodatos.py       # Código del pipeline (lo importará el DAG del Laboratorio 3)
├── sql/
│   └── 01_preparar_base.sql
└── evidencias/             # Capturas, diagrama de flujo y PDF del notebook
```

`etl_hidrodatos.py` se construye sobre el código base del curso (`Recursos-Cuaderno-de-trabajo/04 Código Base/`), completando sus bloques `TODO`. Se separa del notebook porque en el Laboratorio 3 un DAG de Airflow importará estas mismas funciones.

## Requisitos

1. Contenedor de la base encendido: `cd docker-hidrodatos && docker compose up -d` (ver el README de la raíz).
2. `.env` en la raíz del repositorio (copiado de `.env.ejemplo`).
3. Venv con `requirements.txt` instalado y el kernel **"Python (venv curso_11 HidroDatos)"** seleccionado.
4. A partir del Paso 2, la API simulada de F3:
   ```bash
   python Recursos-Cuaderno-de-trabajo/01-Datasets/F3_lecturas_api/api_lecturas_mock.py
   ```

## Avance por paso

| Paso | Descripción (cuaderno) | Artefactos | Estado |
|---|---|---|---|
| 0 | Reiniciar el entorno de práctica (no está en el cuaderno: hace reproducible el notebook) | `reiniciar_entorno()` (script 04 del curso) | ✅ |
| 1 | Prepare la base: esquemas `bronze`, `silver`, `gold`, `etl_control` y `etl_control.watermark` | `sql/01_preparar_base.sql`, `preparar_base()` | ✅ |
| 2 | Extraiga: F2 completa; F1 incremental por `updated_at`; F3 incremental con `?desde=`; F4 y F5 con GeoPandas | `extraer_activos()`, `extraer_ordenes()`, `extraer_lecturas()`, `extraer_geo()` | ✅ |
| 3 | Cargue en Bronze sin transformar, con `_fuente`, `_fecha_ingesta`, `_id_ejecucion`, `_hash_registro` | `agregar_columnas_tecnicas()`, `cargar_bronze()`, `hash_registro()` | ✅ |
| 4 | Transforme a Silver: tipos, nombres y estados estandarizados, ISO 8601, deduplicación, EPSG:32617 | | ⏳ |
| 5 | Construya Gold: `disponibilidad_activos_diaria` y `lluvia_subcuenca_diaria` (unión espacial) | | ⏳ |
| 6 | Asegure la idempotencia con UPSERT o reemplazo de partición por fecha | | ⏳ |
| 7 | Maneje errores: try/except por fuente, reintento con espera para la API, registro y continuación | | ⏳ |
| 8 | Actualice la marca de agua solo con éxito y ejecute dos veces sin duplicar | | ⏳ |

## Evidencias que pide el cuaderno

- [ ] Código en Git
- [ ] Diagrama de flujo del pipeline del equipo (fuentes → Bronze → Silver → Gold)
- [ ] Mapeo de transformaciones por capa
- [ ] Tabla de idempotencia: 3 ejecuciones (inicial, repetida y con 10 órdenes nuevas)
- [ ] Simulación de errores: API con error 500, archivo inexistente, fecha inválida y caída de conexión en Silver
- [ ] Capturas de las tablas Bronze, Silver y Gold
- [ ] Reflexión: desafíos de la carga incremental y la idempotencia

## Decisiones tomadas

### Paso 1 · Preparar la base

- **Script propio e idempotente** (`IF NOT EXISTS` / `ON CONFLICT DO NOTHING`) en lugar del script 01 del curso, que hace `DROP SCHEMA … CASCADE`. Se puede ejecutar en cualquier momento sin perder datos. El notebook lo ejecuta dos veces a propósito para demostrarlo.
- **Marca de agua solo para F1 y F3**, las fuentes incrementales. F2, F4 y F5 son cargas completas.
- **Valor inicial `1900-01-01`**: significa "nunca cargado", así que la primera ejecución trae todo el histórico.
- **Configuración desde `.env`** sin valores por defecto para `PG_URL`: si falta, el pipeline falla en lugar de conectarse con credenciales escritas en el código.

### Paso 2 · Extraer

| Fuente | Patrón | Filas (carga inicial) | Marca propuesta |
|---|---|---|---|
| F1 Órdenes | Incremental: `updated_at > marca` | 61 918 | `2026-11-01 01:56:07` |
| F2 Activos | Completa | 1 560 | – |
| F3 Lecturas | Incremental: `?desde=marca`, 6 páginas de 10 000 | 53 962 | `2026-10-31 23:45:00` |
| F4 Estaciones | Completa (GeoPandas, EPSG:32617) | 40 | – |
| F5 Subcuencas | Completa (GeoPandas, EPSG:4326) | 12 | – |

- **Las funciones solo extraen.** No transforman, no cargan y no mueven la marca de agua: devuelven el dato y una *marca propuesta* que se aplica en el Paso 8, solo si toda la carga termina bien. Así cada responsabilidad se prueba por separado.
- **F2 y F3 se extraen como texto.** F2 con `dtype=str`; F3 convierte cada valor a texto, pero conserva los nulos como nulos (el código base usaba `.astype(str)`, que convertía `None` en el texto `"None"`). Bronze debe guardar `"0,8"` y `19/10/2026 0:45` exactamente como llegaron.
- **TODO del código base resuelto (marca de F3):** la marca propuesta es el **máximo `ts` válido y no futuro**. El máximo a secas sería `2027-01-29`, y desde ahí `?desde=` no traería ninguna lectura real.
- **Consecuencia esperada:** las 12 lecturas de 2027 vuelven a llegar en cada ejecución, porque su `ts` siempre supera la marca. Se controlan con el UPSERT (Paso 6) y la cuarentena (Laboratorio 2).
- **F4 y F5 en su CRS original.** Reproyectar es una transformación y va en Silver (Paso 4).
- **Pruebas del filtro incremental:** desde la marca propuesta, F1 devuelve 0 filas y F3 devuelve solo las 12 futuras.

### Paso 0 · Reiniciar el entorno (agregado)

- No está en el cuaderno, pero es necesario desde el Paso 3. F1 y F3 se cargan en modo *append* y la marca de agua no se mueve hasta el Paso 8, así que sin reinicio cada **Run All** acumularía en Bronze otra copia de las 61 918 órdenes.
- Usa el script 04 del curso: borra Bronze, vacía Silver, Gold, cuarentena y auditoría, y devuelve las marcas a `1900-01-01`. No toca la fuente `mant.ordenes_trabajo`.
- Resultado: el notebook siempre parte del mismo estado y produce los mismos números. También es el punto de partida que necesita la prueba de idempotencia del Paso 8.
- El script contiene `format('%I.%I', …)`, y psycopg2 interpretaba el `%` como marcador de parámetro. `ejecutar_sql()` usa ahora el cursor directo del driver sin parámetros.

### Paso 3 · Cargar en Bronze

| Tabla | Modo | Filas | Hashes distintos | Duplicados exactos conservados |
|---|---|---|---|---|
| `bronze.ordenes_trabajo` | append | 61 918 | 61 918 | 0 |
| `bronze.activos_catalogo` | replace | 1 560 | 1 515 | 45 |
| `bronze.lecturas_api` | append | 53 962 | 53 712 | 250 |
| `bronze.estaciones` | replace | 40 | 40 | 0 |
| `bronze.subcuencas` | replace | 12 | 12 | 0 |

- **El modo sigue al patrón de extracción:** lo incremental se acumula (append), porque cada lote es una parte de la historia; lo completo se reemplaza (replace), porque cada lote ya es la historia entera.
- **Bronze no limpia:** los 45 duplicados de F2 y los 250 de F3 se conservan. F3 queda todo en `TEXT` (con `"0,8"`, `19/10/2026 0:45` y nulos reales). F4 y F5 conservan su SRID original (32617 y 4326), y SC-07 sigue inválida.
- **`_hash_registro` con SHA-256 del contenido** (solo columnas de negocio; la geometría como WKB). Es determinista: la misma fila da el mismo hash en cualquier ejecución. El código base usaba `hash_pandas_object`, que depende del tipo de dato de pandas. Los hashes distintos ya revelan los duplicados exactos que Silver debe eliminar.
- **`_id_ejecucion` es el vínculo con Silver:** Silver procesará solo el lote de la ejecución actual. Por eso el *append* en Bronze no rompe la idempotencia: esta se garantiza en Silver.
- **Cada carga va en una transacción:** en modo *replace*, si falla a mitad, el `DROP` se revierte y la tabla anterior queda intacta. Recargar F2 deja 1 560 filas, no 3 120.
- **La marca de agua sigue en `1900-01-01`:** se mueve en el Paso 8.
