"""
geo · Paso 5 del Laboratorio 2: validaciones geoespaciales de F4 (estaciones) y F5 (subcuencas).

Se ejecuta con GeoPandas sobre las capas tal como quedaron en Bronze, ENTRE Bronze y
Silver, igual que la validación de lecturas. Aplica las reglas G01–G05 de la matriz y
registra cada hallazgo en quarantine.geometrias_observadas con la acción que Silver
debe aplicar (sql/04d y 04e). La validación decide; Silver obedece.

    Regla  Validación (tabla del cuaderno)     Cómo se verifica                         Acción
    ─────  ──────────────────────────────────  ───────────────────────────────────────  ─────────────────────────────
    G02    CRS esperado de F4 (EPSG:32617)     crs.to_epsg() de la capa                  Distinto: se RETIENE F4
                                                                                         (F5 se valida igual)
    G01    Validez de la geometría (F5)        is_valid + explain_validity              make_valid; si no basta, excluir
           y CRS final EPSG:32617              to_crs(32617) y verificación
    G05    Solapamientos entre subcuencas      intersección de áreas por pares          Parte de la reparación dentro de
                                                                                         otra subcuenca: se descarta.
                                                                                         Solapamiento del dato: se registra
    G03    Coordenadas nulas o en (0, 0)       is_empty, isna, x == 0 y y == 0          Estación sin geometría en Silver
    G04    Dentro del área de la cuenca        within(unión de subcuencas corregidas)   Se registra con la distancia

Parte del código de apoyo del cuaderno (validación geoespacial, pág. 15).
"""
import geopandas as gpd
import pandas as pd
import shapely
from shapely.validation import explain_validity
from sqlalchemy import text

from . import reglas
from . import config
from .db import engine, ejecutar_sql

CONTENIDA = 0.99          # una parte está "dentro" de otra subcuenca si comparte el 99 % o más de su área
AREA_MINIMA_M2 = 1_000    # solapamientos menores son ruido numérico de la reproyección


class CapaRetenida(Exception):
    """F5 no tiene CRS: no se puede reproyectar. validar_geo la convierte en una capa retenida."""
    def __init__(self, capa, mensaje):
        super().__init__(mensaje)
        self.capa = capa


def preparar_registro():
    ejecutar_sql("07_validaciones_geo.sql")


def leer_capas():
    """F4 y F5 desde Bronze. El CRS se toma del SRID guardado en PostGIS."""
    with engine.connect() as cx:
        est = gpd.read_postgis(text("SELECT UPPER(TRIM(estacion_id)) AS estacion_id, _id_ejecucion, geometry "
                                    "FROM bronze.estaciones ORDER BY 1"), cx, geom_col="geometry")
        sub = gpd.read_postgis(text("SELECT UPPER(TRIM(id_subcuen)) AS id_subcuenca, _id_ejecucion, geometry "
                                    "FROM bronze.subcuencas ORDER BY 1"), cx, geom_col="geometry")
    return est, sub


COLUMNAS = ["_id_ejecucion", "capa", "id_objeto", "regla", "severidad", "detalle", "accion", "accion_silver",
            "corregida", "geometria_original"]


def _hallazgo(lote, capa, objeto, rid, detalle, accion, accion_silver, corregida, wkt=None):
    return {"_id_ejecucion": lote, "capa": capa, "id_objeto": objeto, "regla": rid,
            "severidad": reglas.regla(rid).severidad, "detalle": detalle, "accion": accion,
            "accion_silver": accion_silver, "corregida": corregida, "geometria_original": wkt}


def reparar_subcuencas(sub):
    """F5 → EPSG:32617 con make_valid, como en Silver. Devuelve (subcuencas reparadas, hallazgos G01)."""
    hallazgos, lote = [], sub["_id_ejecucion"].iloc[0]
    if sub.crs is None:
        raise CapaRetenida("F5", "F5 no tiene CRS definido: no se puede reproyectar a EPSG:32617")
    rep = sub.to_crs(config.CRS_TRABAJO)
    for i in rep.index[~rep.is_valid]:
        motivo = explain_validity(sub.geometry[i])
        reparada = shapely.make_valid(rep.geometry[i])
        partes = [g for g in getattr(reparada, "geoms", [reparada]) if g.geom_type in ("Polygon", "MultiPolygon")]
        ok = reparada.is_valid and len(partes) > 0
        rep.loc[i, "geometry"] = shapely.MultiPolygon([p for g in partes for p in getattr(g, "geoms", [g])]) if ok else None
        hallazgos.append(_hallazgo(
            lote, "F5", rep.id_subcuenca[i], "G01", motivo,
            f"make_valid: {len(partes)} parte(s), {reparada.area / 1e6:.2f} km²" if ok else "Sin reparación posible: excluida",
            None if ok else "excluir", ok, sub.geometry[i].wkt))
    if rep.crs.to_epsg() != config.CRS_TRABAJO:
        raise CapaRetenida("F5", f"CRS final {rep.crs} distinto de EPSG:{config.CRS_TRABAJO}")
    return rep[rep.geometry.notna()], hallazgos


def _descartar_partes_invasoras(rep, ids_reparados):
    """G05 · En las subcuencas que reparó make_valid, una parte contenida en OTRA subcuenca no le
    pertenece: es un pliegue del anillo original que invade a la vecina. Se descarta."""
    hallazgos, lote = [], rep["_id_ejecucion"].iloc[0]
    rep = rep.copy()
    for i in rep.index[rep.id_subcuenca.isin(ids_reparados)]:
        quedan = []
        for parte in rep.geometry[i].geoms:
            dueña = next((rep.id_subcuenca[j] for j in rep.index if j != i
                          and parte.intersection(rep.geometry[j]).area >= CONTENIDA * parte.area), None)
            if dueña:
                hallazgos.append(_hallazgo(
                    lote, "F5", f"{rep.id_subcuenca[i]} × {dueña}", "G05",
                    f"La reparación de {rep.id_subcuenca[i]} dejó una parte de {parte.area / 1e6:.3f} km² "
                    f"contenida por completo en {dueña}",
                    f"Parte descartada de {rep.id_subcuenca[i]}", "descartar_parte", True, parte.wkt))
            else:
                quedan.append(parte)
        rep.loc[i, "geometry"] = shapely.MultiPolygon(quedan)
    return rep, hallazgos


def _solapamientos(rep, est):
    """G05 · Solapamientos que quedan después de las correcciones (vienen del dato original)."""
    hallazgos, lote = [], rep["_id_ejecucion"].iloc[0]
    ids, geoms = list(rep.id_subcuenca), list(rep.geometry)
    puntos = est[est.geometry.notna() & ~est.geometry.is_empty]
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            inter = geoms[a].intersection(geoms[b])
            if inter.area >= AREA_MINIMA_M2:
                dentro = puntos[puntos.within(inter)].estacion_id.tolist()
                hallazgos.append(_hallazgo(
                    lote, "F5", f"{ids[a]} × {ids[b]}", "G05",
                    f"Solapamiento de {inter.area / 1e6:.3f} km² en el dato original · estaciones en la zona: "
                    f"{', '.join(dentro) if dentro else 'ninguna (sin doble conteo en Gold)'}",
                    "Se registra · revisión con el productor (qué subcuenca es dueña del área)", None, False,
                    inter.wkt))
    return hallazgos


def validar_geo():
    """Valida F4 y F5 tal como están en Bronze.
    Devuelve (hallazgos, lotes, retenidas, subcuencas corregidas, estaciones):
      · lotes = {"F4": _id_ejecucion, "F5": _id_ejecucion}: cada hallazgo pertenece al lote de Bronze
        de su capa, que es el que Silver carga.
      · retenidas = {capa: motivo} de las capas que incumplen el CRS (G02 en F4, CRS indefinido en F5).
    Cada capa se valida por su cuenta: retener F4 no impide validar y corregir F5, y viceversa
    (si no, Silver recargaría F5 sin sus correcciones)."""
    est, sub = leer_capas()
    lote_f4 = est["_id_ejecucion"].iloc[0]
    lotes = {"F4": lote_f4, "F5": sub["_id_ejecucion"].iloc[0]}
    hallazgos, retenidas, rep = [], {}, None

    # G02 · CRS de F4 ------------------------------------------------------------------------
    epsg = est.crs.to_epsg() if est.crs else None
    if epsg != config.CRS_TRABAJO:
        retenidas["F4"] = f"CRS de F4 = EPSG:{epsg}, se esperaba EPSG:{config.CRS_TRABAJO}"

    # G01 · Validez y CRS final de F5 + G05 · partes invasoras ---------------------------------
    try:
        rep, hallazgos = reparar_subcuencas(sub)
        reparadas = [h["id_objeto"] for h in hallazgos if h["corregida"]]
        rep, invasoras = _descartar_partes_invasoras(rep, reparadas)
        hallazgos += invasoras
    except CapaRetenida as e:
        retenidas["F5"] = str(e)

    # Una capa retenida queda registrada como hallazgo de la capa completa (crítico, sin corregir):
    # el reporte de calidad (Paso 6) cuenta todos sus objetos como inválidos.
    for capa, motivo in retenidas.items():
        hallazgos.append(_hallazgo(lotes[capa], capa, f"{capa} · capa completa", "G02" if capa == "F4" else "G01",
                                   motivo, f"Capa retenida · silver.{'estaciones' if capa == 'F4' else 'subcuencas'} "
                                   f"conserva su última versión", None, False))

    validas = est.iloc[0:0]
    if "F4" not in retenidas:
        # G03 · Coordenadas nulas, vacías o (0, 0) ------------------------------------------
        g = est.geometry
        sin_coord = g.isna() | g.is_empty | ((g.x == 0) & (g.y == 0))
        for i in est.index[sin_coord]:
            hallazgos.append(_hallazgo(
                lote_f4, "F4", est.estacion_id[i], "G03",
                f"Coordenada {g[i].wkt if g[i] is not None else 'nula'}",
                "Estación sin geometría en Silver · sus lecturas pasan a Silver · fuera de Gold hasta que el "
                "productor corrija la coordenada", "geom_nula", False, g[i].wkt if g[i] is not None else None))
        validas = est[~sin_coord]

        # G04 · Dentro del área de la cuenca (necesita F5 corregida) --------------------------
        if rep is not None:
            cuenca = rep.union_all()
            for i in validas.index[~validas.within(cuenca)]:
                d = validas.geometry[i].distance(cuenca)
                hallazgos.append(_hallazgo(
                    lote_f4, "F4", validas.estacion_id[i], "G04", f"A {d / 1000:.1f} km del límite de la cuenca",
                    "Se conserva en Silver · su lluvia no entra a Gold · aviso al productor", None, False,
                    validas.geometry[i].wkt))

    # G05 · Solapamientos que quedan después de las correcciones -----------------------------
    if rep is not None:
        hallazgos += _solapamientos(rep, validas)
    return pd.DataFrame(hallazgos, columns=COLUMNAS), lotes, retenidas, rep, est


def registrar(hallazgos, lotes):
    """Guarda los hallazgos. Antes borra los de los mismos lotes: revalidar un lote (reintento o
    ejecución que no recargó la capa) reemplaza sus hallazgos en lugar de duplicarlos."""
    with engine.begin() as cx:
        cx.execute(text("DELETE FROM quarantine.geometrias_observadas WHERE _id_ejecucion = ANY(:l)"),
                   {"l": list(set(lotes.values()))})
        if len(hallazgos):
            cx.execute(text("""
                INSERT INTO quarantine.geometrias_observadas
                       (_id_ejecucion, capa, id_objeto, regla, severidad, detalle, accion, accion_silver,
                        corregida, geometria_original)
                VALUES (:_id_ejecucion, :capa, :id_objeto, :regla, :severidad, :detalle, :accion, :accion_silver,
                        :corregida, :geometria_original)"""), hallazgos.to_dict("records"))
    return len(hallazgos)


def resumen(hallazgos):
    """Tabla del cuaderno: validación, registros afectados y acción tomada, por regla."""
    filas = []
    for rid, nombre in [("G01", "Validez de la geometría"), ("G02", "CRS esperado (EPSG:32617)"),
                        ("G04", "Dentro del área de la cuenca"), ("G05", "Solapamientos entre subcuencas"),
                        ("G03", "Coordenadas nulas o en (0,0)")]:
        h = hallazgos[hallazgos.regla == rid] if len(hallazgos) else hallazgos
        filas.append({"validacion": nombre, "regla": rid, "registros_afectados": len(h),
                      "objetos": ", ".join(h.id_objeto) if len(h) else "—",
                      "corregidos": int(h.corregida.sum()) if len(h) else 0,
                      "accion": " | ".join(dict.fromkeys(h.accion)) if len(h) else "Sin hallazgos"})
    return pd.DataFrame(filas)


# ── Evidencia visual: mapa SVG de los hallazgos (sin dependencias nuevas) ────────────────────
# Paleta validada (light): azul = subcuenca corregida, naranja = parte descartada,
# aqua con trama = solapamiento que queda. Tinta de texto: #191919 / #666666.
AZUL, NARANJA, AQUA = "#257de0", "#f47230", "#00b894"
TINTA, TINTA_2, BORDE, FONDO_SUB = "#191919", "#666666", "#c2c2c2", "#f3f3f3"


def _ruta(geom, a_px):
    """Polígonos de una geometría → atributo d de un <path> SVG. La intersección de dos subcuencas
    puede traer también líneas o puntos (bordes compartidos): solo se dibujan las áreas."""
    partes = [g for g in shapely.get_parts(geom) if g.geom_type == "Polygon"]
    d = []
    for p in partes:
        for anillo in [p.exterior, *p.interiors]:
            pts = [a_px(x, y) for x, y in anillo.coords]
            d.append("M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + " Z")
    return " ".join(d)


def _panel(bbox, x0, y0, w, h):
    minx, miny, maxx, maxy = bbox
    esc = min(w / (maxx - minx), h / (maxy - miny))
    ox = x0 + (w - (maxx - minx) * esc) / 2
    oy = y0 + (h - (maxy - miny) * esc) / 2
    return lambda x, y: (ox + (x - minx) * esc, oy + (maxy - y) * esc)


def _km2(m2):
    return f"{m2 / 1e6:.2f}".replace(".", ",")


def mapa_svg(hallazgos, rep, est):
    """Dos paneles: la cuenca completa y un acercamiento a SC-07. Devuelve el SVG como texto."""
    W, H = 1200, 680
    PANELES = {"izq": (30, 120, 560, 500), "der": (610, 120, 560, 500)}
    descartadas = [shapely.from_wkt(w) for w in
                   hallazgos.loc[hallazgos.accion_silver == "descartar_parte", "geometria_original"]]
    solapes = hallazgos[(hallazgos.regla == "G05") & hallazgos.accion_silver.isna()]
    fuera = hallazgos[hallazgos.regla == "G04"].set_index("id_objeto")
    sin_coord = hallazgos[hallazgos.regla == "G03"]
    g = est.geometry
    puntos = est[g.notna() & ~g.is_empty & ~((g.x == 0) & (g.y == 0))]

    cuenca = shapely.unary_union([*rep.geometry, *descartadas])
    bb = shapely.box(*cuenca.bounds).union(shapely.box(*puntos.total_bounds)).buffer(2500).bounds
    sc07 = rep.loc[rep.id_subcuenca == "SC-07", "geometry"].iloc[0]
    caja_zoom = shapely.box(*shapely.unary_union([sc07, *descartadas]).bounds).buffer(3500)
    izq, der = _panel(bb, *PANELES["izq"]), _panel(caja_zoom.bounds, *PANELES["der"])

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="max-width:100%;height:auto" '
         f'font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
         '<defs><pattern id="trama" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
         f'<rect width="7" height="7" fill="{AQUA}" fill-opacity="0.18"/>'
         f'<line x1="0" y1="0" x2="0" y2="7" stroke="{AQUA}" stroke-width="2.5"/></pattern>'
         + "".join(f'<clipPath id="clip-{k}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>'
                   for k, (x, y, w, h) in PANELES.items()) + '</defs>',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         f'<text x="30" y="40" font-size="22" font-weight="600" fill="{TINTA}">Validaciones geoespaciales de F4 y F5</text>',
         f'<text x="30" y="66" font-size="14" fill="{TINTA_2}">Laboratorio 2 · Paso 5 · EPSG:32617 · '
         f'izquierda: cuenca completa · derecha: acercamiento a SC-07</text>']
    lx = 30                                                              # leyenda en una fila
    for tipo, texto in [("azul", "SC-07 corregida (make_valid)"), ("naranja", "Parte descartada (G05)"),
                        ("trama", "Solapamiento que queda (G05)"), ("punto", "Estación"),
                        ("anillo", "Estación fuera de la cuenca (G04)")]:
        if tipo == "punto":
            s.append(f'<circle cx="{lx + 8}" cy="96" r="4.5" fill="{TINTA_2}" stroke="#fff" stroke-width="2"/>')
        elif tipo == "anillo":
            s.append(f'<circle cx="{lx + 8}" cy="96" r="5" fill="#fff" stroke="{TINTA}" stroke-width="2"/>')
        elif tipo == "azul":
            s.append(f'<rect x="{lx}" y="89" width="16" height="14" rx="3" fill="{AZUL}" fill-opacity="0.35" '
                     f'stroke="{AZUL}" stroke-width="2"/>')
        else:
            s.append(f'<rect x="{lx}" y="89" width="16" height="14" rx="3" '
                     f'fill="{NARANJA if tipo == "naranja" else "url(#trama)"}"/>')
        s.append(f'<text x="{lx + 24}" y="101" font-size="13" fill="{TINTA_2}">{texto}</text>')
        lx += 24 + len(texto) * 7.2 + 26

    for clave, a_px in [("izq", izq), ("der", der)]:
        zoom = clave == "der"
        x0, y0, w, h = PANELES[clave]
        s.append(f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="#ffffff" stroke="#e7e7e7"/>')
        s.append(f'<g clip-path="url(#clip-{clave})">')
        for _, r in rep.iterrows():
            es07 = r.id_subcuenca == "SC-07"
            s.append(f'<path d="{_ruta(r.geometry, a_px)}" fill-rule="evenodd" '
                     f'fill="{AZUL if es07 else FONDO_SUB}" fill-opacity="{0.35 if es07 else 1}" '
                     f'stroke="{AZUL if es07 else BORDE}" stroke-width="{2 if es07 else 1}"/>')
        for geom in descartadas:
            s.append(f'<path d="{_ruta(geom, a_px)}" fill="{NARANJA}" stroke="#fff" stroke-width="1.5"/>')
        for wkt in solapes.geometria_original:
            s.append(f'<path d="{_ruta(shapely.from_wkt(wkt), a_px)}" fill="url(#trama)" stroke="{AQUA}" '
                     f'stroke-width="1.5"/>')
        visibles = rep[rep.geometry.intersects(caja_zoom)] if zoom else rep
        for _, r in visibles.iterrows():
            parte = r.geometry.intersection(caja_zoom) if zoom else r.geometry
            if zoom:
                x, y = a_px(*parte.representative_point().coords[0])
            else:                    # cuenca completa: nombre en la franja baja, lejos de las estaciones
                minx, miny, maxx, maxy = parte.bounds
                abajo = shapely.Point(parte.centroid.x, miny + 0.10 * (maxy - miny))
                if any(abajo.buffer(1500).intersects(shapely.from_wkt(w)) for w in solapes.geometria_original):
                    abajo = shapely.Point(parte.centroid.x, maxy - 0.14 * (maxy - miny))   # sobre la trama no
                x, y = a_px(abajo.x, abajo.y)
            s.append(f'<text x="{x:.0f}" y="{y:.0f}" font-size="{14 if zoom else 11}" text-anchor="middle" '
                     f'fill="{TINTA if r.id_subcuenca == "SC-07" else TINTA_2}" '
                     f'font-weight="{600 if zoom or r.id_subcuenca == "SC-07" else 400}">{r.id_subcuenca}</text>')
        if not zoom:
            for _, p in puntos.iterrows():
                x, y = a_px(p.geometry.x, p.geometry.y)
                if p.estacion_id in fuera.index:
                    s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.5" fill="#fff" stroke="{TINTA}" stroke-width="2"/>')
                    s.append(f'<text x="{x + 4:.0f}" y="{y + 26:.0f}" font-size="12" text-anchor="end" '
                             f'font-weight="600" fill="{TINTA}">{p.estacion_id}</text>')
                    s.append(f'<text x="{x + 4:.0f}" y="{y + 42:.0f}" font-size="12" text-anchor="end" fill="{TINTA}">'
                             f'{fuera.detalle[p.estacion_id].lower().replace(".", ",")}</text>')
                else:
                    s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{TINTA_2}" stroke="#fff" stroke-width="2"/>')
        s.append("</g>")

    # Rótulos directos del acercamiento, al pie del panel y con línea guía (fuera de las formas)
    x0, y0, w, h = PANELES["der"]
    for k, geom in enumerate(descartadas):
        px, py = der(*geom.representative_point().coords[0])
        ty = y0 + h - 18 - 20 * k
        s.append(f'<line x1="{px:.0f}" y1="{py:.0f}" x2="{px:.0f}" y2="{ty - 14}" stroke="{TINTA}" stroke-width="1"/>')
        s.append(f'<text x="{px:.0f}" y="{ty}" font-size="13" text-anchor="end" fill="{TINTA}">Parte descartada · '
                 f'{_km2(geom.area)} km² dentro de SC-08</text>')
    for wkt in solapes.geometria_original:
        geom = shapely.from_wkt(wkt)
        px, py = der(*geom.representative_point().coords[0])
        s.append(f'<line x1="{px:.0f}" y1="{py:.0f}" x2="{px:.0f}" y2="{y0 + 26}" stroke="{TINTA}" stroke-width="1"/>')
        s.append(f'<text x="{px:.0f}" y="{y0 + 20}" font-size="13" text-anchor="middle" fill="{TINTA}">'
                 f'Solapamiento SC-07 × SC-11 · {_km2(geom.area)} km² · se registra</text>')
    def _nota(r):
        p = est.loc[est.estacion_id == r.id_objeto, "geometry"].iloc[0]
        km = f"{p.distance(cuenca) / 1000:,.0f}".replace(",", " ") if p is not None and not p.is_empty else ""
        lugar = (f"está en ({p.x:.0f}, {p.y:.0f}), a {km} km de la cuenca"
                 if p is not None and not p.is_empty else "no tiene coordenada")
        return f"{r.id_objeto} {lugar}: fuera del mapa · sin geometría en Silver (G03)"
    nota = "; ".join(_nota(r) for _, r in sin_coord.iterrows())
    s.append(f'<line x1="30" y1="{H - 32}" x2="{W - 30}" y2="{H - 32}" stroke="#e7e7e7"/>')
    s.append(f'<text x="30" y="{H - 12}" font-size="13" fill="{TINTA_2}">{nota or "Sin estaciones sin coordenadas"}</text>')
    s.append("</svg>")
    return "\n".join(s)
