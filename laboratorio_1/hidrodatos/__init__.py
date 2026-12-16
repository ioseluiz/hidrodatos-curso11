"""
hidrodatos · Pipeline ETL/ELT del caso HidroDatos · Laboratorio No. 1 (Curso 11)

Paquete construido paso a paso sobre el código base del curso
(Recursos-Cuaderno-de-trabajo/04 Código Base/etl_hidrodatos.py), separado por
responsabilidad para que cada parte se lea, pruebe y reutilice por su cuenta
(el DAG de Airflow del Laboratorio 3 importará estos mismos módulos).

    Módulo          Responsabilidad                                     Paso del laboratorio
    ─────────────   ─────────────────────────────────────────────────   ────────────────────
    config          Rutas, variables del .env y constantes              (todos)
    db              Conexión, consultas y ejecución de scripts SQL      (todos)
    control         run_id, marca de agua y auditoría de tareas         2, 7, 8
    entorno         Reiniciar el entorno y preparar la base             0, 1
    extraccion      Una función por fuente + cliente HTTP con reintentos 2
    bronze          Columnas técnicas, hash y carga en Bronze           3
    silver          Homologación y transformación Bronze → Silver       4
    gold            Productos Gold con reemplazo de partición           5
    verificacion    Huellas MD5 y duplicados por clave (idempotencia)   6, 8
    pipeline        Orquestación con manejo de errores por fuente       7, 8

Uso típico (desde laboratorio_1/):
    from hidrodatos import entorno, control, extraccion, bronze, silver, gold, db
    run_id = control.nuevo_run_id()
    ordenes, marca, propuesta = extraccion.extraer_ordenes()
    bronze.cargar_bronze(ordenes, "F1", run_id)
    silver.cargar_silver(run_id)
    gold.construir_gold(run_id)

    # o todo junto, con manejo de errores y auditoría:
    from hidrodatos import pipeline
    run_id, auditoria = pipeline.ejecutar_pipeline()

Los scripts SQL viven en laboratorio_1/sql/ (config.SQL_DIR).
"""
__all__ = ["config", "db", "control", "entorno", "extraccion", "bronze", "silver", "gold", "verificacion", "pipeline"]
