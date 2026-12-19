"""
entorno · Paso 0 (reiniciar el entorno de práctica), Paso 1 (preparar la base) y
utilidades del Paso 8 para simular y deshacer cambios en la fuente F1.
"""
from sqlalchemy import text

from . import config
from .db import engine, ejecutar_sql

COLUMNAS_F1 = "id_orden, id_activo, fecha_apertura, fecha_cierre, estado, tipo_mantenimiento, costo, descripcion, updated_at"


def reiniciar_entorno():
    """Paso 0: ejecuta el script 04 del curso. Borra las tablas de Bronze, vacía Silver,
    Gold, cuarentena y auditoría, y devuelve las marcas de agua a 1900-01-01.
    NO toca la fuente mant.ordenes_trabajo. Hace reproducible el notebook."""
    ejecutar_sql(config.SCRIPTS_CURSO / "04_reiniciar_entorno.sql")
    # Lab. 2: el script 04 vacía la cuarentena de lecturas pero no conoce las tablas nuevas
    with engine.begin() as cx:
        for tabla in ("etl_control.advertencias_calidad", "quarantine.geometrias_observadas",
                      "etl_control.reporte_calidad", "etl_control.decision_lote",
                      # Lab. 3: alertas, métricas y linaje operativo (sql/09)
                      "etl_control.alertas", "etl_control.metricas_ejecucion", "etl_control.linaje"):
            cx.execute(text(f"DO $$ BEGIN IF to_regclass('{tabla}') IS NOT NULL THEN TRUNCATE {tabla}; END IF; END $$"))


def preparar_base():
    """Paso 1: crea los esquemas y etl_control.watermark (idempotente).
    Lab. 2: también la zona de cuarentena (sql/06) y el registro geoespacial (sql/07), porque
    Silver (sql/04c, 04d y 04e) los consulta siempre, incluso cuando el pipeline se ejecuta
    sin validación."""
    ejecutar_sql("01_preparar_base.sql")
    ejecutar_sql("06_cuarentena.sql")
    ejecutar_sql("07_validaciones_geo.sql")
    ejecutar_sql("08_reporte_calidad.sql")
    ejecutar_sql("09_observabilidad.sql")          # Lab. 3: intento, alertas, métricas y linaje


def simular_cambios_incrementales():
    """Paso 8: ejecuta el script 03 del curso sobre la FUENTE mant.ordenes_trabajo:
    inserta 10 órdenes nuevas y cierra 25 abiertas, todas con updated_at = now().
    Devuelve cuántas filas de la fuente quedaron con cambios recientes."""
    ejecutar_sql(config.SCRIPTS_CURSO / "03_simular_cambios_incrementales.sql")
    with engine.connect() as cx:
        return cx.execute(text("SELECT COUNT(*) FROM mant.ordenes_trabajo "
                               "WHERE updated_at > now() - INTERVAL '5 minutes'")).scalar()


def restaurar_fuente_f1():
    """Deja mant.ordenes_trabajo exactamente como la entrega el curso (script 02).
    El script 03 modifica la fuente y el 04 no la restaura: sin esto, cada Run All del
    notebook sumaría 10 órdenes más y los resultados dejarían de ser reproducibles.
    El script 02 usa \\copy, que es un comando de psql; aquí se hace lo mismo con
    COPY ... FROM STDIN, en una transacción. Devuelve el número de órdenes de la fuente."""
    csv = config.SCRIPTS_CURSO / "datos" / "ordenes_trabajo.csv"
    crudo = engine.raw_connection()
    try:
        with crudo.cursor() as cur, open(csv, encoding="utf-8") as f:
            cur.execute("TRUNCATE mant.ordenes_trabajo")
            cur.copy_expert(f"COPY mant.ordenes_trabajo ({COLUMNAS_F1}) FROM STDIN "
                            "WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')", f)
            cur.execute("SELECT COUNT(*) FROM mant.ordenes_trabajo")
            total = cur.fetchone()[0]
        crudo.commit()
    except Exception:
        crudo.rollback()
        raise
    finally:
        crudo.close()
    return total
