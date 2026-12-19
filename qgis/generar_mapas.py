"""
Proyecto QGIS del caso HidroDatos y capturas para los notebooks.

Crea qgis/hidrodatos.qgs con las capas de PostGIS ya simbolizadas y cinco
composiciones de impresión (layouts), y exporta cada composición a PNG en la
carpeta de evidencias del notebook que la usa:

    Composición                       PNG                                                   Notebook
    ────────────────────────────────  ────────────────────────────────────────────────────  ─────────────────
    1.3 · CRS de origen               actividad_1.3/evidencias/qgis/act13_crs_original.png  Actividad 1.3
    Lab 1 · SC-07 Bronze → Silver     laboratorio_1/evidencias/qgis/lab1_sc07_reparacion.png Laboratorio 1 (4.6)
    Lab 1 · Unión espacial            laboratorio_1/evidencias/qgis/lab1_union_espacial.png  Laboratorio 1 (4.6)
    Lab 2 · Hallazgos G01–G05         laboratorio_2/evidencias/qgis/lab2_hallazgos_geo.png   Laboratorio 2 (5.5)
    Lab 2 · Lluvia Gold por subcuenca laboratorio_2/evidencias/qgis/lab2_gold_lluvia.png     Laboratorio 2 (4.5)

Se ejecuta con el Python que trae QGIS (no con el venv del curso), desde la raíz
del repositorio y con el PostgreSQL local encendido:

    /Applications/QGIS.app/Contents/MacOS/python qgis/generar_mapas.py

Los mapas muestran el estado ACTUAL de la base: ejecute antes el notebook cuyo
resultado quiere capturar (por ejemplo, el del Laboratorio 2).

La conexión se lee de PG_URL en el .env de la raíz. La contraseña se usa para
dibujar, pero NO se guarda en el proyecto: al abrir hidrodatos.qgs, QGIS la pide.
"""
import os
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")      # dibujar sin abrir ventanas
# Fuera de la aplicación, PROJ y GDAL no encuentran sus datos: se apuntan a los que trae QGIS.
_RECURSOS = Path("/Applications/QGIS.app/Contents/Resources/qgis")
if _RECURSOS.is_dir():
    os.environ.setdefault("PROJ_DATA", str(_RECURSOS / "proj"))
    os.environ.setdefault("PROJ_LIB", str(_RECURSOS / "proj"))
    os.environ.setdefault("GDAL_DATA", str(_RECURSOS / "gdal"))

from qgis.core import (  # noqa: E402
    Qgis, QgsApplication, QgsCategorizedSymbolRenderer, QgsCoordinateReferenceSystem, QgsDataSourceUri,
    QgsFillSymbol, QgsGraduatedSymbolRenderer, QgsLayerTree, QgsLayoutExporter, QgsLayoutItemLabel,
    QgsLayoutItemLegend, QgsLayoutItemMap, QgsLegendStyle, QgsLayoutItemMapGrid, QgsLayoutItemScaleBar, QgsLayoutPoint,
    QgsLayoutSize, QgsMarkerSymbol, QgsPalLayerSettings, QgsPrintLayout, QgsProject, QgsRectangle,
    QgsRendererCategory, QgsRendererRange, QgsTextBufferSettings, QgsTextFormat, QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtGui import QColor, QFont  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
PROYECTO = RAIZ / "qgis" / "hidrodatos.qgs"
SALIDA = {
    "act13": RAIZ / "actividad_1.3" / "evidencias" / "qgis",
    "lab1": RAIZ / "laboratorio_1" / "evidencias" / "qgis",
    "lab2": RAIZ / "laboratorio_2" / "evidencias" / "qgis",
}
UTM = QgsCoordinateReferenceSystem("EPSG:32617")
WGS84 = QgsCoordinateReferenceSystem("EPSG:4326")
FUENTE = "Helvetica Neue"

# Paleta (la misma del mapa SVG del Laboratorio 2)
GRIS, BORDE, TINTA, SUAVE = "#f2f2f2", "#b8b8b8", "#1f1f1f", "#6b6b6b"
AZUL, NARANJA, VERDE, ROJO = "#2b7bd8", "#f07030", "#18a77a", "#d43c3c"


# ── Conexión ────────────────────────────────────────────────────────────────────────────────
def leer_env():
    valores = {}
    for linea in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.lstrip().startswith("#"):
            k, v = linea.split("=", 1)
            valores[k.strip()] = v.strip()
    url = urlparse(valores["PG_URL"])
    return {"host": url.hostname, "port": str(url.port or 5432), "db": url.path.lstrip("/"),
            "user": unquote(url.username or ""), "password": unquote(url.password or "")}


PG = None


def capa(nombre, *, tabla=None, sql=None, geom="geom", clave=None, filtro="", srid=32617, tipo=None):
    """Capa PostGIS: una tabla (esquema.tabla) o una consulta SQL (con una columna qid única)."""
    uri = QgsDataSourceUri()
    uri.setConnection(PG["host"], PG["port"], PG["db"], PG["user"], PG["password"])
    if tabla:
        esquema, nombre_tabla = tabla.split(".")
        uri.setDataSource(esquema, nombre_tabla, geom, filtro, clave or "")
    else:
        uri.setDataSource("", f"({sql})", geom, filtro, "qid")
    uri.setSrid(str(srid))
    if tipo:
        uri.setWkbType(tipo)
    lyr = QgsVectorLayer(uri.uri(False), nombre, "postgres")
    if not lyr.isValid():
        raise RuntimeError(f"No se pudo abrir la capa «{nombre}». ¿Está encendido PostgreSQL (pg_isready) y es correcto PG_URL en .env?")
    return lyr


# ── Simbología ──────────────────────────────────────────────────────────────────────────────
def relleno(lyr, color="none", borde=BORDE, ancho=0.3, estilo="solid", borde_estilo="solid", alfa=255):
    c = QColor(color) if color != "none" else QColor(0, 0, 0, 0)
    if color != "none":
        c.setAlpha(alfa)
    sym = QgsFillSymbol.createSimple({"color": c.name(QColor.HexArgb), "style": estilo if color != "none" else "no",
                                      "outline_color": borde, "outline_width": str(ancho),
                                      "outline_style": borde_estilo})
    lyr.renderer().setSymbol(sym)
    return lyr


def puntos(lyr, color=TINTA, tamano=2.0, borde="#ffffff", hueco=False):
    sym = QgsMarkerSymbol.createSimple({"name": "circle", "color": "0,0,0,0" if hueco else color,
                                        "size": str(tamano), "outline_color": color if hueco else borde,
                                        "outline_width": "0.6" if hueco else "0.3"})
    lyr.renderer().setSymbol(sym)
    return lyr


def formato(tamano=8, color=TINTA, negrita=False, halo=True):
    f = QgsTextFormat()
    fuente = QFont(FUENTE)
    fuente.setBold(negrita)
    f.setFont(fuente)
    f.setSize(tamano)
    f.setColor(QColor(color))
    if halo:
        b = QgsTextBufferSettings()
        b.setEnabled(True)
        b.setSize(0.8)
        b.setColor(QColor("#ffffff"))
        f.setBuffer(b)
    return f


def rotulos(lyr, expresion, tamano=8, color=TINTA, negrita=False, puntual=False):
    s = QgsPalLayerSettings()
    s.fieldName = expresion
    s.isExpression = True
    s.setFormat(formato(tamano, color, negrita))
    if puntual:
        s.placement = Qgis.LabelPlacement.OverPoint
        s.yOffset = -3.5
    else:
        s.placement = Qgis.LabelPlacement.OverPoint     # en el centro del polígono
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(s))
    lyr.setLabelsEnabled(True)
    return lyr


# ── Composiciones ───────────────────────────────────────────────────────────────────────────
_ARBOLES = []      # QgsLayerTree de las leyendas: deben seguir vivos hasta exportar


def texto(lay, contenido, x, y, w, h, tamano=10, color=TINTA, negrita=False):
    item = QgsLayoutItemLabel(lay)
    item.setText(contenido)
    item.setTextFormat(formato(tamano, color, negrita, halo=False))
    lay.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x, y))
    item.attemptResize(QgsLayoutSize(w, h))
    return item


def mapa(lay, capas, crs, extension, x, y, w, h, rejilla=None, titulo=None):
    m = QgsLayoutItemMap(lay)
    m.setFrameEnabled(True)
    m.setFrameStrokeColor(QColor(BORDE))
    lay.addLayoutItem(m)
    m.attemptMove(QgsLayoutPoint(x, y))
    m.attemptResize(QgsLayoutSize(w, h))
    m.setCrs(crs)
    m.setLayers(capas)
    m.setKeepLayerSet(True)
    m.zoomToExtent(extension)
    if rejilla:
        intervalo, decimales = rejilla
        g = QgsLayoutItemMapGrid("rejilla", m)
        m.grids().addGrid(g)
        g.setEnabled(True)
        g.setIntervalX(intervalo)
        g.setIntervalY(intervalo)
        g.setGridLineColor(QColor("#d6d6d6"))
        g.setGridLineWidth(0.15)
        g.setAnnotationEnabled(True)
        g.setAnnotationPrecision(decimales)
        g.setAnnotationTextFormat(formato(6.5, SUAVE, halo=True))
        for borde in (QgsLayoutItemMapGrid.Left, QgsLayoutItemMapGrid.Bottom):
            g.setAnnotationPosition(QgsLayoutItemMapGrid.InsideMapFrame, borde)
            g.setAnnotationDisplay(QgsLayoutItemMapGrid.ShowAll, borde)
        for borde in (QgsLayoutItemMapGrid.Right, QgsLayoutItemMapGrid.Top):
            g.setAnnotationDisplay(QgsLayoutItemMapGrid.HideAll, borde)
        g.setAnnotationDirection(QgsLayoutItemMapGrid.Vertical, QgsLayoutItemMapGrid.Left)
    if titulo:
        texto(lay, titulo, x, y - 6, w, 6, 8.5, TINTA, True)
    mm_por_km = 1e6 / m.scale()
    segmento = max([v for v in (0.5, 1, 2, 5, 10, 20) if 2 * v * mm_por_km <= 34] or [0.5])
    sb = QgsLayoutItemScaleBar(lay)
    sb.setStyle("Single Box")
    sb.setLinkedMap(m)
    sb.setUnits(Qgis.DistanceUnit.Kilometers)
    sb.setUnitLabel("km")
    sb.setNumberOfSegments(2)
    sb.setNumberOfSegmentsLeft(0)
    sb.setUnitsPerSegment(segmento)
    sb.setTextFormat(formato(6.5, SUAVE, halo=False))
    sb.setHeight(1.5)
    lay.addLayoutItem(sb)
    sb.attemptMove(QgsLayoutPoint(x + w - 2 * segmento * mm_por_km - 14, y + 2.5))
    return m


def leyenda(lay, m, capas, x, y, columnas=None):
    arbol = QgsLayerTree()
    for c in capas:
        arbol.addLayer(c)
    _ARBOLES.append(arbol)
    lg = QgsLayoutItemLegend(lay)
    lg.setTitle("")
    lg.setLinkedMap(m)
    lg.setAutoUpdateModel(False)
    lg.model().setRootGroup(arbol)
    for estilo in (QgsLegendStyle.Title, QgsLegendStyle.Group, QgsLegendStyle.Subgroup, QgsLegendStyle.SymbolLabel):
        lg.rstyle(estilo).setTextFormat(formato(8, TINTA, estilo != QgsLegendStyle.SymbolLabel, halo=False))
    lg.setSymbolHeight(3.2)
    lg.setSymbolWidth(5)
    lg.setColumnCount(columnas or len(capas))
    lg.setSplitLayer(True)
    lay.addLayoutItem(lg)
    lg.attemptMove(QgsLayoutPoint(x, y))
    lg.adjustBoxSize()
    return lg


def composicion(proyecto, nombre, titulo, subtitulo, ancho=297, alto=200):
    lay = QgsPrintLayout(proyecto)
    lay.initializeDefaults()
    lay.setName(nombre)
    lay.pageCollection().page(0).setPageSize(QgsLayoutSize(ancho, alto))
    texto(lay, titulo, 10, 7, ancho - 20, 9, 15, TINTA, True)
    texto(lay, subtitulo, 10, 16, ancho - 20, 6, 9, SUAVE)
    proyecto.layoutManager().addLayout(lay)
    return lay


def exportar(lay, destino):
    destino.parent.mkdir(parents=True, exist_ok=True)
    ajustes = QgsLayoutExporter.ImageExportSettings()
    ajustes.dpi = 160
    r = QgsLayoutExporter(lay).exportToImage(str(destino), ajustes)
    if r != QgsLayoutExporter.Success:
        raise RuntimeError(f"Falló la exportación de {destino.name} (código {r})")
    print(f"  ✔ {destino.relative_to(RAIZ)}")


def ampliar(rect, margen):
    r = QgsRectangle(rect)
    r.grow(margen)
    return r


# ── Capas ───────────────────────────────────────────────────────────────────────────────────
SQL_SUBCUENCAS_LAB1 = """
    SELECT row_number() OVER () AS qid, UPPER(TRIM(id_subcuen)) AS id_subcuenca,
           ROUND((ST_Area(g) / 1e6)::numeric, 1) AS area_km2, ST_NumGeometries(g) AS partes,
           g::geometry(MultiPolygon, 32617) AS geom
    FROM (SELECT id_subcuen,
                 ST_Multi(ST_CollectionExtract(ST_Transform(ST_MakeValid(geometry), 32617), 3)) AS g
          FROM bronze.subcuencas) x"""

SQL_ESTACIONES_UNION = """
    SELECT row_number() OVER () AS qid, e.estacion_id, sc.id_subcuenca, e.geom::geometry(Point, 32617) AS geom
    FROM silver.estaciones e
    LEFT JOIN silver.subcuencas sc ON ST_Within(e.geom, sc.geom)
    WHERE e.geom IS NOT NULL"""

SQL_SUBCUENCAS_CONTEO = """
    SELECT row_number() OVER () AS qid, s.id_subcuenca, s.area_km2,
           (SELECT COUNT(*) FROM silver.estaciones e WHERE ST_Within(e.geom, s.geom)) AS n_estaciones,
           s.geom::geometry(MultiPolygon, 32617) AS geom
    FROM silver.subcuencas s"""

_WKT = "geometria_original ~ '^(POINT|POLYGON|MULTIPOLYGON|GEOMETRYCOLLECTION)'"
SQL_HALLAZGOS_POLIGONOS = f"""
    SELECT DISTINCT ON (regla, id_objeto) id AS qid, regla, id_objeto, corregida, detalle,
           ST_Multi(ST_CollectionExtract(
               CASE WHEN regla = 'G01' THEN ST_Transform(ST_GeomFromText(geometria_original, 4326), 32617)
                    ELSE ST_GeomFromText(geometria_original, 32617) END, 3))::geometry(MultiPolygon, 32617) AS geom
    FROM quarantine.geometrias_observadas
    WHERE capa = 'F5' AND {_WKT}
    ORDER BY regla, id_objeto, id DESC"""

SQL_HALLAZGOS_PUNTOS = f"""
    SELECT DISTINCT ON (regla, id_objeto) id AS qid, regla, id_objeto, detalle,
           ST_GeomFromText(geometria_original, 32617)::geometry(Point, 32617) AS geom
    FROM quarantine.geometrias_observadas
    WHERE capa = 'F4' AND geometria_original LIKE 'POINT%' AND geometria_original <> 'POINT (0 0)'
    ORDER BY regla, id_objeto, id DESC"""

SQL_LLUVIA_TOTAL = """
    SELECT row_number() OVER () AS qid, s.id_subcuenca, s.nombre, g.dias,
           g.lluvia_total_mm, g.lluvia_max_dia_mm, s.geom::geometry(MultiPolygon, 32617) AS geom
    FROM silver.subcuencas s
    JOIN (SELECT id_subcuenca, COUNT(*) AS dias, SUM(lluvia_acumulada_mm) AS lluvia_total_mm,
                 MAX(lluvia_acumulada_mm) AS lluvia_max_dia_mm
          FROM gold.lluvia_subcuenca_diaria GROUP BY id_subcuenca) g USING (id_subcuenca)"""


def main():
    global PG
    PG = leer_env()
    app = QgsApplication([], False)
    app.initQgis()
    proyecto = QgsProject.instance()
    proyecto.clear()
    proyecto.setCrs(UTM)
    proyecto.setTitle("HidroDatos · capas geoespaciales (Curso 11)")
    raiz = proyecto.layerTreeRoot()

    def grupo(nombre, capas):
        g = raiz.addGroup(nombre)
        for c in capas:
            proyecto.addMapLayer(c, False)
            g.addLayer(c)
        g.setExpanded(False)
        return g

    # ── 1.3 · F4 y F5 tal como llegan ───────────────────────────────────────────────────────
    b_sub = rotulos(relleno(capa("F5 subcuencas · EPSG:4326 (bronze)", tabla="bronze.subcuencas", geom="geometry",
                                 clave="id_subcuen", srid=4326), GRIS, BORDE, 0.3), '"id_subcuen"', 7, SUAVE)
    b_sc07 = relleno(capa("SC-07 · geometría inválida", tabla="bronze.subcuencas", geom="geometry",
                          clave="id_subcuen", srid=4326, filtro="id_subcuen = 'SC-07'"), "none", ROJO, 0.7)
    b_est = rotulos(puntos(capa("F4 estaciones · EPSG:32617 (bronze)", tabla="bronze.estaciones", geom="geometry",
                                clave="estacion_id", filtro="ST_X(geometry) <> 0 AND estacion_id <> 'EST-038'"),
                           TINTA, 1.8), "''", 6)
    b_est.setLabelsEnabled(False)
    b_fuera = rotulos(puntos(capa("EST-038 · fuera de la cuenca", tabla="bronze.estaciones", geom="geometry",
                                  clave="estacion_id", filtro="estacion_id = 'EST-038'"), ROJO, 2.6, hueco=True),
                      '"estacion_id"', 7.5, ROJO, True, puntual=True)
    grupo("1.3 · Fuentes F4 y F5 en su CRS original", [b_fuera, b_sc07, b_est, b_sub])

    lay = composicion(proyecto, "1.3 · CRS de origen de F4 y F5",
                      "F5 llega en grados y F4 en metros: sin reproyectar no se cruzan",
                      "Actividad 1.3 · capas de bronze tal como las entregó la fuente · rejilla en las unidades de cada CRS")
    ext_grados = ampliar(b_sub.extent(), 0.03)
    ext_metros = ampliar(b_est.extent(), 3000)
    ext_metros.combineExtentWith(ampliar(b_fuera.extent(), 3000))
    m1 = mapa(lay, [b_sc07, b_sub], WGS84, ext_grados, 10, 32, 134, 128, rejilla=(0.1, 1),
              titulo="F5 Subcuencas · EPSG:4326 · coordenadas en grados")
    mapa(lay, [b_fuera, b_est], UTM, ext_metros, 153, 32, 134, 128, rejilla=(10000, 0),
         titulo="F4 Estaciones · EPSG:32617 · coordenadas en metros")
    leyenda(lay, m1, [b_sc07, b_fuera, b_est], 10, 164)
    texto(lay, "Las dos capas cubren la misma cuenca, pero F5 usa longitudes cercanas a −80 y F4 valores de "
               "cientos de miles de metros. La unión espacial sin reproyectar dio 0 coincidencias. "
               "EST-040, en (0, 0), queda fuera de ambos paneles.", 10, 180, 277, 14, 8, SUAVE)
    exportar(lay, SALIDA["act13"] / "act13_crs_original.png")

    # ── Lab 1 · SC-07: de Bronze a Silver ──────────────────────────────────────────────────
    l1_sub = rotulos(relleno(capa("Subcuencas en Silver · Laboratorio 1 (EPSG:32617)", sql=SQL_SUBCUENCAS_LAB1),
                             GRIS, BORDE, 0.3), "\"id_subcuenca\" || '\\n' || replace(to_string(\"area_km2\"), '.', ',') || ' km²'", 7, SUAVE)
    l1_sc07 = relleno(capa("SC-07 reparada · ST_MakeValid", sql=SQL_SUBCUENCAS_LAB1,
                           filtro="id_subcuenca = 'SC-07'"), AZUL, AZUL, 0.6, alfa=70)
    l1_orig = relleno(capa("SC-07 original en Bronze · autointersección", tabla="bronze.subcuencas", geom="geometry",
                           clave="id_subcuen", srid=4326, filtro="id_subcuen = 'SC-07'"),
                      "none", ROJO, 0.6, borde_estilo="dash")
    grupo("Lab 1 · SC-07 de Bronze a Silver", [l1_orig, l1_sc07, l1_sub])

    lay = composicion(proyecto, "Lab 1 · SC-07 de Bronze a Silver",
                      "SC-07 se reparó con ST_MakeValid y todas las subcuencas pasaron a EPSG:32617",
                      "Laboratorio 1 · Paso 4 · sql/04e_silver_subcuencas.sql aplicado a bronze.subcuencas "
                      "(área en km² calculada después de reproyectar)")
    ext_cuenca = ampliar(l1_sub.extent(), 1500)
    ext_sc07 = ampliar(l1_sc07.extent(), 2500)
    m1 = mapa(lay, [l1_orig, l1_sc07, l1_sub], UTM, ext_cuenca, 10, 32, 134, 128, rejilla=(10000, 0),
              titulo="Cuenca completa en EPSG:32617")
    l1_zoom = rotulos(relleno(capa("Subcuencas vecinas", sql=SQL_SUBCUENCAS_LAB1), GRIS, BORDE, 0.3),
                      '"id_subcuenca"', 9, SUAVE, True)
    proyecto.addMapLayer(l1_zoom, False)
    raiz.findGroup("Lab 1 · SC-07 de Bronze a Silver").addLayer(l1_zoom)
    mapa(lay, [l1_orig, l1_sc07, l1_zoom], UTM, ext_sc07, 153, 32, 134, 128,
         titulo="Acercamiento a SC-07")
    leyenda(lay, m1, [l1_orig, l1_sc07, l1_sub], 10, 164)
    texto(lay, "El contorno rojo es SC-07 como llegó: su borde se cruza consigo mismo. ST_MakeValid la "
               "convierte en un MultiPolygon (relleno azul); por eso la columna de Silver es "
               "geometry(MultiPolygon, 32617) y todas las subcuencas se fuerzan a multi con ST_Multi.",
          10, 180, 277, 14, 8, SUAVE)
    exportar(lay, SALIDA["lab1"] / "lab1_sc07_reparacion.png")

    # ── Lab 1 · Unión espacial estación → subcuenca ────────────────────────────────────────
    u_sub = rotulos(relleno(capa("Subcuencas (silver)", sql=SQL_SUBCUENCAS_CONTEO), GRIS, BORDE, 0.35),
                    "\"id_subcuenca\" || '\\n' || \"n_estaciones\" || ' estaciones'", 7.5, SUAVE)
    u_dentro = puntos(capa("Estación dentro de una subcuenca", sql=SQL_ESTACIONES_UNION,
                           filtro="id_subcuenca IS NOT NULL", tipo=Qgis.WkbType.Point), TINTA, 2.0)
    u_fuera = rotulos(puntos(capa("Estación sin subcuenca", sql=SQL_ESTACIONES_UNION,
                                  filtro="id_subcuenca IS NULL", tipo=Qgis.WkbType.Point), ROJO, 2.8, hueco=True),
                      '"estacion_id"', 8, ROJO, True, puntual=True)
    grupo("Lab 1 · Unión espacial ST_Within", [u_fuera, u_dentro, u_sub])

    lay = composicion(proyecto, "Lab 1 · Unión espacial",
                      "38 estaciones caen en exactamente una subcuenca; EST-038 queda fuera",
                      "Laboratorio 1 · Pasos 4 y 5 · silver.estaciones ⋈ silver.subcuencas con ST_Within "
                      "(la misma unión que usa gold.lluvia_subcuenca_diaria)")
    ext_union = ampliar(u_sub.extent(), 2000)
    ext_union.combineExtentWith(ampliar(u_fuera.extent(), 6000))
    m1 = mapa(lay, [u_fuera, u_dentro, u_sub], UTM, ext_union, 10, 26, 277, 140, rejilla=(10000, 0))
    leyenda(lay, m1, [u_dentro, u_fuera, u_sub], 10, 170)
    texto(lay, "Cada lectura hereda la subcuenca de su estación. EST-038 (a 19,7 km del límite) y EST-040 "
               "(sin coordenada, fuera del mapa) no encuentran subcuenca, así que su lluvia no entra a Gold.",
          10, 182, 277, 12, 8, SUAVE)
    exportar(lay, SALIDA["lab1"] / "lab1_union_espacial.png")

    # ── Lab 2 · Hallazgos G01–G05 ──────────────────────────────────────────────────────────
    h_sub = rotulos(relleno(capa("Subcuencas en Silver (corregidas)", tabla="silver.subcuencas",
                                 clave="id_subcuenca"), GRIS, BORDE, 0.3), '"id_subcuenca"', 7, SUAVE)
    h_sc07 = relleno(capa("SC-07 corregida (G01 · make_valid)", tabla="silver.subcuencas", clave="id_subcuenca",
                          filtro="id_subcuenca = 'SC-07'"), AZUL, AZUL, 0.6, alfa=70)
    h_desc = relleno(capa("Parte descartada (G05 · dentro de SC-08)", sql=SQL_HALLAZGOS_POLIGONOS,
                          filtro="regla = 'G05' AND corregida"), NARANJA, NARANJA, 0.4, alfa=230)
    h_sola = relleno(capa("Solapamiento que queda (G05 · se informa)", sql=SQL_HALLAZGOS_POLIGONOS,
                          filtro="regla = 'G05' AND NOT corregida"), VERDE, VERDE, 0.5, estilo="b_diagonal")
    h_est = puntos(capa("Estación (silver)", tabla="silver.estaciones", clave="estacion_id",
                        filtro="geom IS NOT NULL"), "#555555", 1.6)
    h_fuera = rotulos(puntos(capa("Estación fuera de la cuenca (G04)", sql=SQL_HALLAZGOS_PUNTOS,
                                  filtro="regla = 'G04'", tipo=Qgis.WkbType.Point), TINTA, 2.8, hueco=True),
                      "\"id_objeto\" || ' · G04'", 8, TINTA, True, puntual=True)
    grupo("Lab 2 · Hallazgos geoespaciales G01–G05", [h_fuera, h_est, h_sola, h_desc, h_sc07, h_sub])

    lay = composicion(proyecto, "Lab 2 · Hallazgos geoespaciales",
                      "Validaciones geoespaciales de F4 y F5: qué se corrigió y qué se informa",
                      "Laboratorio 2 · Paso 5 · quarantine.geometrias_observadas sobre silver.subcuencas y "
                      "silver.estaciones · EPSG:32617")
    ext_todo = ampliar(h_sub.extent(), 2000)
    ext_todo.combineExtentWith(ampliar(h_fuera.extent(), 9000))
    capas_h = [h_fuera, h_est, h_sola, h_desc, h_sc07, h_sub]
    m1 = mapa(lay, capas_h, UTM, ext_todo, 10, 32, 160, 120, rejilla=(10000, 0), titulo="Cuenca completa")
    h_zoom = rotulos(relleno(capa("Subcuencas vecinas (acercamiento)", tabla="silver.subcuencas",
                                  clave="id_subcuenca"), GRIS, BORDE, 0.3), '"id_subcuenca"', 9, SUAVE, True)
    proyecto.addMapLayer(h_zoom, False)
    raiz.findGroup("Lab 2 · Hallazgos geoespaciales G01–G05").addLayer(h_zoom)
    mapa(lay, [h_sola, h_desc, h_sc07, h_zoom], UTM, ampliar(h_sc07.extent(), 2500), 179, 32, 108, 120,
         titulo="Acercamiento a SC-07")
    leyenda(lay, m1, [h_sc07, h_desc, h_sola, h_est, h_fuera], 10, 157, columnas=3)
    texto(lay, "SC-07 se reparó y perdió la parte de 3,63 km² que invadía SC-08. El solapamiento con SC-11 "
               "(5,62 km²) viene del dato original y se informa al productor; ninguna estación cae en él. "
               "EST-040, en (0, 0), queda sin geometría en Silver y no aparece en el mapa (G03).",
          10, 180, 277, 14, 8, SUAVE)
    exportar(lay, SALIDA["lab2"] / "lab2_hallazgos_geo.png")

    # ── Lab 2 · Lluvia en Gold por subcuenca ───────────────────────────────────────────────
    g_lluvia = capa("Lluvia total en Gold por subcuenca (mm)", sql=SQL_LLUVIA_TOTAL)
    valores = sorted(f["lluvia_total_mm"] for f in g_lluvia.getFeatures())
    cortes = [valores[0]] + [valores[round(i * (len(valores) - 1) / 4)] for i in range(1, 5)]
    tonos = ["#deebf7", "#9ecae1", "#6baed6", "#3182bd"]
    rangos = []
    for i in range(4):
        sym = QgsFillSymbol.createSimple({"color": tonos[i], "outline_color": "#ffffff", "outline_width": "0.4"})
        etiqueta = f"{float(cortes[i]):,.0f} – {float(cortes[i + 1]):,.0f} mm".replace(",", " ")
        rangos.append(QgsRendererRange(float(cortes[i]), float(cortes[i + 1]), sym, etiqueta))
    g_lluvia.setRenderer(QgsGraduatedSymbolRenderer("lluvia_total_mm", rangos))
    rotulos(g_lluvia, "\"id_subcuenca\" || '\\n' || format_number(\"lluvia_total_mm\", 0) || ' mm'", 8, TINTA, True)
    g_est = puntos(capa("Estaciones (silver)", tabla="silver.estaciones", clave="estacion_id",
                        filtro="geom IS NOT NULL"), "#555555", 1.2)
    grupo("Lab 2 · Lluvia en Gold", [g_est, g_lluvia])

    dias = max(f["dias"] for f in g_lluvia.getFeatures())
    maximo = max(float(f["lluvia_max_dia_mm"]) for f in g_lluvia.getFeatures())
    lay = composicion(proyecto, "Lab 2 · Lluvia en Gold por subcuenca",
                      "Lluvia acumulada por subcuenca en Gold, después de la cuarentena",
                      f"Laboratorio 2 · gold.lluvia_subcuenca_diaria sumada en {dias} días · "
                      f"máximo diario en una subcuenca: {maximo:.1f} mm".replace(f"{maximo:.1f}", f"{maximo:.1f}".replace(".", ",")))
    m1 = mapa(lay, [g_est, g_lluvia], UTM, ampliar(g_lluvia.extent(), 1500), 10, 26, 215, 160, rejilla=(10000, 0))
    leyenda(lay, m1, [g_lluvia, g_est], 232, 28, columnas=1)
    texto(lay, "Cada subcuenca suma la lluvia promedio por estación de cada día (lluvia_acumulada_mm). "
               "Las 480 lecturas imposibles quedaron en cuarentena y no inflan estos totales.",
          232, 110, 55, 40, 8, SUAVE)
    exportar(lay, SALIDA["lab2"] / "lab2_gold_lluvia.png")

    # ── Guardar el proyecto SIN contraseña ─────────────────────────────────────────────────
    proyecto.write(str(PROYECTO))
    contenido = PROYECTO.read_text(encoding="utf-8")
    limpio = re.sub(r"\s*password='(?:[^'\\]|\\.)*'", "", contenido)
    PROYECTO.write_text(limpio, encoding="utf-8")
    Path(str(PROYECTO) + "~").unlink(missing_ok=True)      # copia de respaldo que deja QGIS al guardar
    print(f"  ✔ {PROYECTO.relative_to(RAIZ)} (sin contraseña: QGIS la pedirá al abrirlo)")
    app.exitQgis()


if __name__ == "__main__":
    main()
