"""Todo lo que no es código va en data/ (ver data/README.md)."""

import shutil
import subprocess
from pathlib import Path, PurePosixPath

import pytest

RAIZ = Path(__file__).resolve().parent.parent

# Documentos, tablas, imágenes, vídeos y comprimidos: lo que no es código
EXTENSIONES_DE_DATOS = {
    ".pdf", ".doc", ".docx", ".odt", ".rtf",
    ".ppt", ".pptx", ".odp", ".key",
    ".csv", ".xls", ".xlsx", ".ods", ".tsv",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".heic", ".ico",
    ".mp4", ".mov", ".avi", ".mkv", ".mp3", ".wav",
    ".zip", ".rar", ".7z",
}
# assets/ es la excepción: Reflex solo sirve a la web las imágenes de esa carpeta
CARPETAS_PERMITIDAS = ("data", "assets")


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
    return [
        ruta for ruta in rutas
        if PurePosixPath(ruta).suffix.lower() in EXTENSIONES_DE_DATOS
        and PurePosixPath(ruta).parts[0] not in CARPETAS_PERMITIDAS
    ]


def test_detecta_archivos_fuera_de_data():
    rutas = ["data/tablas/medidas.csv", "assets/logo.png", "docs/fuentes.pdf", "Foto.JPG", "app.py"]
    assert fuera_de_sitio(rutas) == ["docs/fuentes.pdf", "Foto.JPG"]


def test_lo_que_no_es_codigo_esta_en_data():
    """Si falla: mueve esos archivos a data/ (mira data/README.md para elegir la subcarpeta)."""
    assert fuera_de_sitio(_archivos_del_repo()) == []
