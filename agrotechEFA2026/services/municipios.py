"""Provincias y municipios oficiales de España (INE) para elegir la ubicación de una parcela."""
from functools import lru_cache
import json
from pathlib import Path

ARCHIVO_MUNICIPIOS = Path(__file__).resolve().parents[2] / "data" / "municipios.json"


@lru_cache(maxsize=1)
def _municipios_por_provincia() -> dict[str, tuple[str, ...]]:
    with ARCHIVO_MUNICIPIOS.open(encoding="utf-8") as archivo:
        datos = json.load(archivo)
    return {
        provincia["nombre"]: tuple(provincia["municipios"])
        for provincia in datos["provincias"]
    }


def provincias() -> list[str]:
    """Las 52 provincias (y ciudades autónomas) en orden alfabético."""
    return list(_municipios_por_provincia())


def municipios_de(provincia: str) -> list[str]:
    """Municipios de una provincia en orden alfabético; lista vacía si la provincia no existe."""
    return list(_municipios_por_provincia().get(provincia, ()))


def ubicacion_valida(municipio: str, provincia: str) -> bool:
    return municipio in _municipios_por_provincia().get(provincia, ())
