# Laboratorio No. 1 · Pipeline ETL/ELT multifuente · HidroDatos

**Curso 11 · Procesos ETL/ELT Avanzados y Calidad de Datos** · Sumativa 20 % · Python, SQL y PostgreSQL/PostGIS

Pipeline que extrae datos de cinco fuentes del caso HidroDatos y los carga en **Bronze → Silver → Gold**, con carga incremental, idempotencia y manejo de errores.

## Estructura

```
laboratorio_1/
├── README.md               # Este archivo: guía y lista de evidencias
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
| 1 | Prepare la base: esquemas `bronze`, `silver`, `gold`, `etl_control` y `etl_control.watermark` | `sql/01_preparar_base.sql`, `preparar_base()` | ✅ |
| 2 | Extraiga: F2 completa; F1 incremental por `updated_at`; F3 incremental con `?desde=`; F4 y F5 con GeoPandas | | ⏳ |
| 3 | Cargue en Bronze sin transformar, con `_fuente`, `_fecha_ingesta`, `_id_ejecucion`, `_hash_registro` | | ⏳ |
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
