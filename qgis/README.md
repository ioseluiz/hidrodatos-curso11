# Proyecto QGIS · HidroDatos

Capas geoespaciales del caso en QGIS y capturas para los notebooks.

| Archivo | Contenido |
|---|---|
| `hidrodatos.qgs` | Proyecto QGIS conectado a la base `hidrodatos` del PostgreSQL local, con las capas ya simbolizadas y 5 composiciones de impresión |
| `generar_mapas.py` | Crea el proyecto y exporta cada composición a PNG |
| `hidrodatos_attachments.zip` | Estilos que QGIS guarda junto al proyecto |

## Abrir el proyecto

Si es la primera vez que usa QGIS, empiece por la sección **QGIS desde cero** del [README principal](../README.md#4-qgis-desde-cero): instalación, conceptos y cómo moverse por el mapa.

1. Encienda PostgreSQL y compruebe que responde: `pg_isready -h localhost` (agregue `-p <puerto>` si no usa el 5432).
2. Abra `qgis/hidrodatos.qgs` en QGIS.
3. La conexión es la de `PG_URL` en el `.env` (host `localhost`, el puerto de su `PG_URL`, base `hidrodatos`, usuario `hidro`). Si su PostgreSQL pide contraseña, QGIS la pedirá al abrir: marque **Guardar**. El proyecto nunca guarda la contraseña, para no subirla a Git.

Cada grupo del panel de capas corresponde a un mapa. Los diseños de impresión están en **Proyecto → Administrador de diseños** (*Project → Layout Manager*); cada uno se exporta con **Diseño → Exportar como imagen**.

## Regenerar las capturas

Desde la raíz del repositorio, con la base encendida y con el Python que trae QGIS (no el del venv):

| Sistema | Comando |
|---|---|
| Mac | `/Applications/QGIS.app/Contents/MacOS/python qgis/generar_mapas.py` |
| Windows | `"C:\Program Files\QGIS 3.xx\bin\python-qgis.bat" qgis\generar_mapas.py` |
| Linux | `python3 qgis/generar_mapas.py` |

Los mapas muestran el estado **actual** de la base. Ejecute antes el notebook cuyo resultado quiere capturar: los mapas del Laboratorio 2 necesitan la cuarentena y los hallazgos geoespaciales que deja su notebook.

| Composición | PNG | Notebook y celda |
|---|---|---|
| 1.3 · CRS de origen de F4 y F5 | `actividad_1.3/evidencias/qgis/act13_crs_original.png` | Actividad 1.3 · antes del boceto del flujo |
| Lab 1 · SC-07 de Bronze a Silver | `laboratorio_1/evidencias/qgis/lab1_sc07_reparacion.png` | Laboratorio 1 · Evidencia 4.6b |
| Lab 1 · Unión espacial | `laboratorio_1/evidencias/qgis/lab1_union_espacial.png` | Laboratorio 1 · Evidencia 4.6b |
| Lab 2 · Hallazgos geoespaciales | `laboratorio_2/evidencias/qgis/lab2_hallazgos_geo.png` | Laboratorio 2 · después de la Evidencia 5.5 |
| Lab 2 · Lluvia en Gold por subcuenca | `laboratorio_2/evidencias/qgis/lab2_gold_lluvia.png` | Laboratorio 2 · después de la Evidencia 4.5 |

El mapa SC-07 del Laboratorio 1 aplica la misma transformación de `sql/04e` sobre `bronze.subcuencas`, así que muestra la reparación del Laboratorio 1 aunque Silver ya tenga la corrección del Laboratorio 2.
