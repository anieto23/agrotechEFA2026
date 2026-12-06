"""Carga los 100 cultivos con su pH y temperatura óptimos de la FAO (ECOCROP).

Uso desde la raíz del repositorio:
    python -m agrotechEFA2026.db.cargar_rangos

Los datos están en data/tablas/cultivos_rangos_fao.json, con la fuente de cada cultivo.
Se puede repetir sin miedo: crea lo que falta, pone al día los rangos que cargó este
programa (o la tabla de demostración anterior) y nunca toca los que puso alguien a mano.
"""
import json
from dataclasses import dataclass
from pathlib import Path

from sqlmodel import Session, select

from .migrar import actualizar_bd
from .models import Crop, CropRange
from .session import obtener_motor

ARCHIVO_DATOS = Path(__file__).resolve().parents[2] / "data" / "tablas" / "cultivos_rangos_fao.json"
ALIAS_CULTIVOS = {"aguacate / palta": "aguacate"}  # el seed ya lo crea con el nombre corto
FUENTE_FAO = "FAO ECOCROP"
# Rangos de la tabla anterior, sin fuente: se sustituyen por los de la FAO o se borran
FUENTE_SIN_CONTRASTAR = "DEMO, NO CONTRASTADO"


@dataclass
class Resumen:
    cultivos_nuevos: int = 0
    rangos_nuevos: int = 0
    rangos_actualizados: int = 0
    rangos_borrados: int = 0


def _fuente(registro: dict) -> str:
    return f"{FUENTE_FAO}: {registro['ecocrop_name']} (EcoPort {registro['ecoport_code']}), vía github.com/OpenCLIM/ecocrop"


def _es_de_este_programa(rango: CropRange) -> bool:
    return rango.source.startswith((FUENTE_FAO, FUENTE_SIN_CONTRASTAR))


def cargar_rangos(s: Session) -> Resumen:
    """Deja en la base los rangos del archivo de la FAO. No hace commit: lo decide quien llama."""
    datos = json.loads(ARCHIVO_DATOS.read_text(encoding="utf-8"))
    resumen = Resumen()
    cultivos = {cultivo.name.casefold(): cultivo for cultivo in s.exec(select(Crop)).all()}
    pendientes = []
    for registro in datos["crops"]:
        nombre = ALIAS_CULTIVOS.get(registro["name"].casefold(), registro["name"])
        cultivo = cultivos.get(nombre.casefold())
        if cultivo is None:
            cultivo = Crop(name=nombre, description=f"Nombre científico: {registro['scientific_name']}")
            s.add(cultivo)
            cultivos[nombre.casefold()] = cultivo
            resumen.cultivos_nuevos += 1
        pendientes.append((cultivo, registro))
    s.flush()  # para tener los ids de los cultivos nuevos

    existentes = {(r.crop_id, r.type): r for r in s.exec(select(CropRange)).all()}
    usados = set()
    for cultivo, registro in pendientes:
        for tipo, banda in registro["ranges"].items():
            clave = (cultivo.id, tipo)
            usados.add(clave)
            rango = existentes.get(clave)
            valores = (banda["min"], banda["max"], _fuente(registro))
            if rango is None:
                s.add(CropRange(crop_id=cultivo.id, type=tipo, optimal_min=valores[0],
                                optimal_max=valores[1], source=valores[2]))
                resumen.rangos_nuevos += 1
            elif _es_de_este_programa(rango) and (rango.optimal_min, rango.optimal_max, rango.source) != valores:
                rango.optimal_min, rango.optimal_max, rango.source = valores
                s.add(rango)
                resumen.rangos_actualizados += 1

    # Lo que quede de la tabla sin contrastar (humedades, cultivos sin ficha en la FAO) se quita
    for clave, rango in existentes.items():
        if clave not in usados and rango.source.startswith(FUENTE_SIN_CONTRASTAR):
            s.delete(rango)
            resumen.rangos_borrados += 1
    return resumen


def main() -> None:
    motor = obtener_motor()
    actualizar_bd(motor)
    with Session(motor) as s:
        resumen = cargar_rangos(s)
        s.commit()
    print(
        f"Cultivos nuevos: {resumen.cultivos_nuevos}; rangos nuevos: {resumen.rangos_nuevos}, "
        f"actualizados: {resumen.rangos_actualizados}, quitados (sin fuente): {resumen.rangos_borrados}."
    )
    print("pH y temperatura: FAO ECOCROP. La humedad la pone el agricultor en cada sensor.")


if __name__ == "__main__":
    main()
