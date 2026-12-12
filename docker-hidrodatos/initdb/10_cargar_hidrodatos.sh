#!/bin/bash
# Se ejecuta una sola vez, cuando el volumen de datos está vacío.
set -euo pipefail
cd /scripts                         # 02_cargar usa la ruta relativa datos/ordenes_trabajo.csv
PSQL="psql -v ON_ERROR_STOP=1 -U $POSTGRES_USER -d $POSTGRES_DB"
$PSQL -f 01_crear_base_hidrodatos.sql
$PSQL -f 02_cargar_ordenes_trabajo.sql
