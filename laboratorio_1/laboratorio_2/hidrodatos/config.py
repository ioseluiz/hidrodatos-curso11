"""
config · Rutas, variables del .env y constantes del pipeline.

No abre conexiones: solo resuelve configuración. Lee el .env de la raíz del
repositorio, de modo que funciona igual desde el notebook (cwd = laboratorio_2)
o desde una terminal en cualquier carpeta.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

PAQUETE_DIR = Path(__file__).resolve().parent       # .../laboratorio_2/hidrodatos
LAB_DIR = PAQUETE_DIR.parent                         # .../laboratorio_2
RAIZ = LAB_DIR.parent                                # .../curso_11 (donde está el .env)
load_dotenv(RAIZ / ".env")

PG_URL = os.environ["PG_URL"]                        # sin valor por defecto: nunca credenciales en el código
API_URL = os.environ.get("API_URL", "http://localhost:8000")

# DATOS_DIR en el .env es relativo a la raíz del repositorio.
_datos = Path(os.environ.get("DATOS_DIR", "Recursos-Cuaderno-de-trabajo/01-Datasets"))
DATOS_DIR = _datos if _datos.is_absolute() else RAIZ / _datos

SQL_DIR = LAB_DIR / "sql"                                                # scripts SQL del laboratorio
SCRIPTS_CURSO = RAIZ / "Recursos-Cuaderno-de-trabajo" / "02 Base de datos"  # scripts 01 a 04 del curso
CRS_TRABAJO = 32617                                                     # WGS84 / UTM 17N (metros)
