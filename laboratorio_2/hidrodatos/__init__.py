"""
hidrodatos · Pipeline ETL/ELT del caso HidroDatos · Laboratorio No. 2 (Curso 11)

Parte del paquete entregado en el Laboratorio No. 1 (copiado sin cambios en
laboratorio_1/, que queda congelado como evidencia de ese laboratorio) y le
agrega la capa de CALIDAD entre Bronze y Silver: reglas, validación con
Pandera, cuarentena, validaciones geoespaciales y reporte de calidad.

    Módulo          Responsabilidad                                     Laboratorio · Paso
    ─────────────   ─────────────────────────────────────────────────   ──────────────────
    config          Rutas, variables del .env y constantes              L1
    db              Conexión, consultas y ejecución de scripts SQL      L1
    control         run_id, marca de agua y auditoría de tareas         L1 · 2, 7, 8
    entorno         Reiniciar el entorno y preparar la base             L1 · 0, 1
    extraccion      Una función por fuente + cliente HTTP con reintentos L1 · 2
    bronze          Columnas técnicas, hash y carga en Bronze           L1 · 3
    silver          Homologación y transformación Bronze → Silver       L1 · 4
    gold            Productos Gold con reemplazo de partición           L1 · 5
    verificacion    Huellas MD5 y duplicados por clave (idempotencia)   L1 · 6, 8
    pipeline        Orquestación con manejo de errores por fuente       L1 · 7, 8
    reglas          Matriz de reglas de calidad, severidad y línea base L2 · 1, 2
    calidad         Validación de F3 con Pandera (crítica y advertencias) L2 · 3
    cuarentena      Zona de cuarentena, advertencias y reproceso        L2 · 4
    pipeline (L2)   + tareas validar_calidad, validar_geo y reporte_calidad; reprocesar_cuarentena()  L2 · 4, 5, 6
    geo             Validaciones geoespaciales de F4 y F5 (GeoPandas) y mapa  L2 · 5
    reporte         Reporte de calidad por dimensión, semáforo y decisión sobre el lote  L2 · 6

Uso típico (desde laboratorio_2/):
    from hidrodatos import reglas
    reglas.matriz()                       # la matriz del cuaderno
    reglas.medir_linea_base(run_id)       # cuántos registros incumplen cada regla

    from hidrodatos import calidad
    val = calidad.validar_lecturas(run_id)  # válidos, rechazados, advertencias, copias descartadas

    from hidrodatos import pipeline
    run_id, auditoria = pipeline.ejecutar_pipeline()               # con validación (por defecto)
    run_id, auditoria = pipeline.ejecutar_pipeline(validar=False)  # como el Laboratorio 1

Los scripts SQL viven en laboratorio_2/sql/ (config.SQL_DIR).
"""
__all__ = ["config", "db", "control", "entorno", "extraccion", "bronze", "silver", "gold", "verificacion",
           "pipeline", "reglas", "calidad", "cuarentena", "geo", "reporte"]
