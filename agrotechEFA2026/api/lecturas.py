"""Entrada de lecturas de los aparatos (cabecera X-API-Key).

POST /api/sensors/{sensor_id}/data guarda una lectura; GET /api/device dice al aparato qué
sensores tiene su sector.
"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from ..db.lecturas import ClaveIncorrecta, NoEncontrado, aparato_por_clave, guardar_lectura

router = APIRouter(tags=["lecturas"])


class LecturaEntrada(BaseModel):
    """Mismo formato que envía scripts/gen_sample_data.py. Solo `value` es obligatorio."""

    value: float
    timestamp: Optional[datetime] = None
    sensor_id: Optional[int] = None
    type: Optional[str] = None
    unit: Optional[str] = None


class AlertaSalida(BaseModel):
    type: str
    message: str


class LecturaSalida(BaseModel):
    id: int
    sensor_id: int
    timestamp: datetime
    value: float
    alert: Optional[AlertaSalida]


class SensorSalida(BaseModel):
    sensor_id: int
    type: str
    unit: str
    value: Optional[float] = None  # última lectura guardada (null si aún no hay)


class AparatoSalida(BaseModel):
    parcel_name: str
    sector_name: str
    sensors: list[SensorSalida]


@router.get("/device", response_model=AparatoSalida)
def datos_del_aparato(
    x_api_key: str = Header(default="", description="Clave del aparato conectado al sector"),
) -> AparatoSalida:
    """Parcela, sector y sensores del aparato con esa clave (401 si no está conectada)."""
    try:
        aparato = aparato_por_clave(x_api_key)
    except ClaveIncorrecta as error:
        raise HTTPException(401, str(error))
    return AparatoSalida(
        parcel_name=aparato.parcel_name,
        sector_name=aparato.sector_name,
        sensors=[
            SensorSalida(sensor_id=x.sensor_id, type=x.type, unit=x.unit, value=x.value) for x in aparato.sensors
        ],
    )


@router.post("/sensors/{sensor_id}/data", status_code=201, response_model=LecturaSalida)
def recibir_lectura(
    sensor_id: int,
    lectura: LecturaEntrada,
    x_api_key: str = Header(default="", description="Clave del aparato del sector al que pertenece el sensor"),
) -> LecturaSalida:
    if lectura.sensor_id is not None and lectura.sensor_id != sensor_id:
        raise HTTPException(422, "El sensor_id del cuerpo no coincide con el de la dirección.")
    try:
        resultado = guardar_lectura(
            sensor_id, x_api_key, lectura.value, lectura.timestamp, lectura.type, lectura.unit
        )
    except NoEncontrado as error:
        raise HTTPException(404, str(error))
    except ClaveIncorrecta as error:
        raise HTTPException(401, str(error))
    except ValueError as error:
        raise HTTPException(422, str(error))

    guardada, alerta = resultado.lectura, resultado.alerta
    return LecturaSalida(
        id=guardada.id,
        sensor_id=guardada.sensor_id,
        timestamp=guardada.timestamp,
        value=guardada.value,
        alert=AlertaSalida(type=alerta.type, message=alerta.message) if alerta else None,
    )
