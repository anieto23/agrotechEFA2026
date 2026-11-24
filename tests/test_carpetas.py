"""Los documentos de texto van en docs/ y el resto de lo que no es código en data/.

Ver docs/documentos/README.md y data/README.md.
"""

import shutil
import subprocess
from pathlib import Path, PurePosixPath

import pytest

RAIZ = Path(__file__).resolve().parent.parent

DOCUMENTOS = {".pdf", ".doc", ".docx", ".odt", ".rtf"}
# Tablas, presentaciones, imágenes, vídeos y comprimidos
OTROS_DATOS = {
    ".ppt", ".pptx", ".odp", ".key",
    ".csv", ".xls", ".xlsx", ".ods", ".tsv",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".heic", ".ico",
    ".mp4", ".mov", ".avi", ".mkv", ".mp3", ".wav",
    ".zip", ".rar", ".7z",
}
# assets/ es la excepción: Reflex solo sirve a la web las imágenes de esa carpeta
CARPETAS_DE_DATOS = ("data", "assets")


def _archivos_del_repo() -> list[str]:
    """Los archivos que git sube o subiría (los de .gitignore no cuentan)."""
    if shutil.which("git") is None:
        pytest.skip("git no está instalado")
    salida = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    return [linea for linea in salida.splitlines() if (RAIZ / linea).exists()]


def fuera_de_sitio(rutas: list[str]) -> list[str]:
    """Devuelve cada archivo mal colocado con la carpeta a la que tiene que ir."""
    errores = []
    for ruta in rutas:
        extension, carpeta = PurePosixPath(ruta).suffix.lower(), PurePosixPath(ruta).parts[0]
        if extension in DOCUMENTOS and carpeta != "docs":
            errores.append(f"{ruta} -> docs/documentos/")
        elif extension in OTROS_DATOS and carpeta not in CARPETAS_DE_DATOS:
            errores.append(f"{ruta} -> data/")
    return errores


def test_detecta_archivos_fuera_de_sitio():
    rutas = [
        "docs/documentos/informe.docx", "data/tablas/medidas.csv", "assets/logo.png", "app.py",
        "data/fuentes.pdf", "Foto.JPG", "docs/medidas.xlsx",
    ]
    assert fuera_de_sitio(rutas) == [
        "data/fuentes.pdf -> docs/documentos/", "Foto.JPG -> data/", "docs/medidas.xlsx -> data/",
    ]


def test_cada_archivo_en_su_carpeta():
    """Si falla: mueve cada archivo a la carpeta que indica (con git mv)."""
    assert fuera_de_sitio(_archivos_del_repo()) == []
