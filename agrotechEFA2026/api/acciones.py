"""Órdenes a distancia para los aparatos (cabecera X-API-Key).

GET /api/device/actions: órdenes esperando o en marcha del sector del aparato.
PATCH /api/actions/{id}: el aparato dice que empieza (running) o termina (done / failed).
"""
from typing import Literal

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from ..db.acciones import AccionNoEncontrada, ClaveIncorrecta, cambiar_estado, ordenes_activas

router = APIRouter(tags=["acciones"])
CABECERA_CLAVE = Header(default="", description="Clave del aparato conectado al sector")


class OrdenSalida(BaseModel):
    id: int
    type: str
    duration_min: int
    status: str


class CambioEstado(BaseModel):
    status: Literal["running", "done", "failed"]


@router.get("/device/actions", response_model=list[OrdenSalida])
def ordenes_del_aparato(x_api_key: str = CABECERA_CLAVE) -> list[OrdenSalida]:
    try:
        ordenes = ordenes_activas(x_api_key)
    except ClaveIncorrecta as error:
        raise HTTPException(401, str(error))
    return [OrdenSalida(id=o.id, type=o.type, duration_min=o.duration_min, status=o.status) for o in ordenes]


@router.patch("/actions/{accion_id}", response_model=OrdenSalida)
def cambiar_estado_orden(accion_id: int, cambio: CambioEstado, x_api_key: str = CABECERA_CLAVE) -> OrdenSalida:
    try:
        accion = cambiar_estado(x_api_key, accion_id, cambio.status)
    except ClaveIncorrecta as error:
        raise HTTPException(401, str(error))
    except AccionNoEncontrada as error:
        raise HTTPException(404, str(error))
    except ValueError as error:
        raise HTTPException(409, str(error))
    return OrdenSalida(id=accion.id, type=accion.type, duration_min=accion.duration_min or 0, status=accion.status)
