"""
hidrodatos · Pipeline ETL/ELT del caso HidroDatos · Laboratorio No. 3 (Curso 11)

Parte del paquete del Laboratorio No. 2 (laboratorio_2/ queda congelado como evidencia
de ese laboratorio) y lo pone a correr en Apache Airflow 3, con auditoría por intento,
linaje operativo, métricas de observabilidad y alertas. Los módulos de los labs 1 y 2
se reutilizan sin cambios de lógica.

    Módulo          Responsabilidad                                     Laboratorio · Paso
    ─────────────   ─────────────────────────────────────────────────   ──────────────────
    config          Rutas, variables del .env y constantes              L1
    db              Conexión, consultas y ejecución de scripts SQL      L1
    control         run_id, marca de agua y auditoría (+ intento)       L1 · L3 · 3
    entorno         Reiniciar el entorno y preparar la base (+ sql/09)  L1 · L3 · 0
    extraccion      Una función por fuente + cliente HTTP con reintentos L1
    bronze          Columnas técnicas, hash y carga en Bronze           L1
    silver          Homologación y transformación Bronze → Silver       L1
    gold            Productos Gold con reemplazo de partición           L1
    verificacion    Huellas MD5 y duplicados por clave (idempotencia)   L1
    pipeline        Orquestación en un solo proceso (labs 1 y 2)        L1 · L2
    reglas          Matriz de reglas de calidad y severidad             L2
    calidad         Validación de F3 con Pandera                        L2
    cuarentena      Zona de cuarentena y advertencias                   L2
    geo             Validaciones geoespaciales de F4 y F5               L2
    reporte         Reporte de calidad y decisión sobre el lote         L2
    tareas          Cada tarea del DAG como función + programa (CLI)    L3 · 1, 3, 4, 6
    alertas         Registro y envío de alertas (tabla, log, webhook)   L3 · 2, 5
    observabilidad  Métricas de cada ejecución con umbral y alerta      L3 · 5
    orquestador     Manejar Airflow y la API simulada desde el notebook L3 · 6

El DAG está en laboratorio_3/dags/hidrodatos_diario.py y corre en el entorno de Airflow;
cada tarea llama a este paquete con el Python del venv del proyecto:
    python -m hidrodatos.tareas extraer_lecturas '{"run_id": "...", "intento": 1}'

Los scripts SQL viven en laboratorio_3/sql/ (config.SQL_DIR).
"""
__all__ = ["config", "db", "control", "entorno", "extraccion", "bronze", "silver", "gold", "verificacion",
           "pipeline", "reglas", "calidad", "cuarentena", "geo", "reporte",
           "tareas", "alertas", "observabilidad", "orquestador"]
