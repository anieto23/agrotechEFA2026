"""Carga los rangos de demostracion extraidos del PDF de 100 cultivos.

Uso desde la raiz del repositorio:
    python -m agrotechEFA2026.db.cargar_rangos_demo
"""
import json
from pathlib import Path

from sqlmodel import Session, select

from .migrar import actualizar_bd
from .models import Crop, CropRange
from .session import obtener_motor

ARCHIVO_DATOS = Path(__file__).resolve().parents[2] / "data" / "tablas" / "cultivos_rangos_demo.json"
ALIAS_CULTIVOS = {"aguacate / palta": "aguacate"}
TIPOS_RANGO = ("ph", "temperature", "air_humidity", "soil_moisture")


def cargar_rangos_demo(s: Session) -> tuple[int, int]:
    """Añade cultivos y rangos ausentes sin modificar los valores de los que ya existen.

    Solo actualiza el texto de la fuente de los rangos que cargó este mismo dataset, por si
    ha cambiado la nota (p. ej. la escala de la humedad del suelo).
    """
    datos = json.loads(ARCHIVO_DATOS.read_text(encoding="utf-8"))
    cultivos_existentes = {cultivo.name.casefold(): cultivo for cultivo in s.exec(select(Crop)).all()}
    nuevos_cultivos = 0
    cultivos_dataset = []

    for registro in datos["crops"]:
        nombre = registro["name"]
        nombre_canonico = ALIAS_CULTIVOS.get(nombre.casefold(), nombre)
        cultivo = cultivos_existentes.get(nombre_canonico.casefold())
        if cultivo is None:
            cultivo = Crop(
                name=nombre_canonico,
                description=f"Nombre científico: {registro['scientific_name']}",
            )
            s.add(cultivo)
            cultivos_existentes[nombre_canonico.casefold()] = cultivo
            nuevos_cultivos += 1
        cultivos_dataset.append((cultivo, registro["ranges"]))

    s.flush()
    rangos_existentes = {
        (rango.crop_id, rango.type): rango for rango in s.exec(select(CropRange)).all()
    }
    nuevos_rangos = 0
    for cultivo, rangos in cultivos_dataset:
        for tipo in TIPOS_RANGO:
            if tipo not in rangos:
                raise ValueError(f"Falta el rango {tipo} para el cultivo {cultivo.name}")
            clave = (cultivo.id, tipo)
            fuente = f"{datos['status']}; {datos['source']} ({tipo})"
            if tipo == "soil_moisture":
                fuente += f"; {datos['soil_moisture_note']}"
            existente = rangos_existentes.get(clave)
            if existente is not None:
                if existente.source.startswith(datos["status"]) and existente.source != fuente:
                    existente.source = fuente
                    s.add(existente)
                continue
            banda = rangos[tipo]
            nuevo = CropRange(
                crop_id=cultivo.id,
                type=tipo,
                optimal_min=banda["min"],
                optimal_max=banda["max"],
                source=fuente,
            )
            s.add(nuevo)
            rangos_existentes[clave] = nuevo
            nuevos_rangos += 1

    return nuevos_cultivos, nuevos_rangos


def main() -> None:
    motor = obtener_motor()
    actualizar_bd(motor)
    with Session(motor) as s:
        nuevos_cultivos, nuevos_rangos = cargar_rangos_demo(s)
        s.commit()
    print(f"Cultivos nuevos: {nuevos_cultivos}; rangos nuevos: {nuevos_rangos}.")
    print("Todos los rangos cargados son de demostración y no están contrastados.")


if __name__ == "__main__":
    main()
