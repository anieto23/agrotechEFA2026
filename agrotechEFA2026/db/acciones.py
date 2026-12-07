"""Órdenes a distancia (regar, ventilar...) y automatización de los sectores.

La app crea la orden en `pending`; el aparato del sector la recoge con su clave
(GET /api/device/actions), avisa de que empieza (`running`) y de que ha terminado
(`done` o `failed`) con PATCH /api/actions/{id}. Mientras, sigue enviando lecturas: así se ve
en el panel cómo sube o baja la medida.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Session, col, or_, select

from .models import ACCIONES_POR_TIPO, CORRECCIONES, Action, Parcel, Sector, Sensor
from .seguridad import hash_api_key
from .session import sesion

DURACION_POR_DEFECTO_MIN = 10
ACTIVAS = ("pending", "running")
# Cambios de estado que puede pedir el aparato
PASOS_PERMITIDOS = {
    "pending": ("running", "done", "failed"),
    "running": ("done", "failed"),
}


class ClaveIncorrecta(Exception):
    """La clave no es la de ningún sector, o no es la del sector de la orden (HTTP 401)."""


class AccionNoEncontrada(Exception):
    """La orden no existe (HTTP 404)."""


@dataclass
class OrdenAparato:
    id: int
    type: str
    duration_min: int
    status: str


def acciones_posibles(tipo_parcela: str, medida: str) -> list[str]:
    """Órdenes que pueden corregir una medida en ese tipo de parcela, sin repetir."""
    permitidas = ACCIONES_POR_TIPO.get(tipo_parcela, ())
    posibles = []
    for accion in CORRECCIONES.get(medida, {}).values():
        if accion in permitidas and accion not in posibles:
            posibles.append(accion)
    return posibles


def accion_correctora(tipo_parcela: str, medida: str, tipo_alerta: str) -> Optional[str]:
    """Orden que corrige un aviso (p. ej. tierra seca -> regar) o None si no la hay."""
    accion = CORRECCIONES.get(medida, {}).get(tipo_alerta)
    return accion if accion in ACCIONES_POR_TIPO.get(tipo_parcela, ()) else None


def orden_activa(s: Session, sector_id: int, tipo: str) -> Optional[Action]:
    return s.exec(
        select(Action).where(
            Action.sector_id == sector_id,
            Action.type == tipo,
            col(Action.status).in_(ACTIVAS),
        )
    ).first()


def automatizar(s: Session, sensor: Sensor, sector: Sector, tipo_alerta: str) -> Optional[Action]:
    """Con la automatización activa, un aviso nuevo manda solo la orden que lo corrige.

    No se manda otra igual si ya hay una esperando o en marcha en ese sector.
    """
    if not sector.automation:
        return None
    parcela = s.get(Parcel, sector.parcel_id)
    tipo = accion_correctora(parcela.kind, sensor.type, tipo_alerta)
    if tipo is None or orden_activa(s, sector.id, tipo):
        return None
    accion = Action(
        parcel_id=parcela.id,
        sector_id=sector.id,
        user_id=parcela.owner_id,
        type=tipo,
        duration_min=DURACION_POR_DEFECTO_MIN,
        origin="auto",
    )
    s.add(accion)
    return accion


def _sector_por_clave(s: Session, clave: str) -> Sector:
    if not clave:
        raise ClaveIncorrecta("Falta la clave del aparato.")
    sector = s.exec(select(Sector).where(Sector.api_key_hash == hash_api_key(clave))).first()
    if sector is None or not sector.active:
        raise ClaveIncorrecta("Esta clave no está conectada a ningún sector de Agrotech.")
    return sector


def _de_este_aparato(sector: Sector):
    # Las órdenes del sector y las de toda la parcela (sin sector)
    return (Action.parcel_id == sector.parcel_id) & or_(
        Action.sector_id == sector.id, col(Action.sector_id).is_(None)
    )


def ordenes_pendientes(clave: str) -> list[OrdenAparato]:
    """Órdenes que el aparato con esa clave tiene que hacer, de la más antigua a la más nueva."""
    with sesion() as s:
        sector = _sector_por_clave(s, clave)
        acciones = s.exec(
            select(Action)
            .where(_de_este_aparato(sector), Action.status == "pending")
            .order_by(Action.created_at)
        ).all()
        return [
            OrdenAparato(a.id, a.type, a.duration_min or DURACION_POR_DEFECTO_MIN, a.status)
            for a in acciones
        ]


def cambiar_estado(clave: str, accion_id: int, estado: str) -> Action:
    """El aparato avisa de que empieza (`running`) o termina (`done` / `failed`) una orden."""
    with sesion() as s:
        sector = _sector_por_clave(s, clave)
        accion = s.get(Action, accion_id)
        if accion is None:
            raise AccionNoEncontrada("La orden no existe.")
        if s.exec(select(Action.id).where(Action.id == accion_id, _de_este_aparato(sector))).first() is None:
            raise ClaveIncorrecta("Esta orden es de otro sector.")
        if estado not in PASOS_PERMITIDOS.get(accion.status, ()):
            raise ValueError(f"Una orden en estado «{accion.status}» no puede pasar a «{estado}».")
        ahora = datetime.now(timezone.utc)
        accion.status = estado
        if estado == "running":
            accion.started_at = ahora
        else:
            accion.done_at = ahora
        s.add(accion)
        s.commit()
        s.refresh(accion)
        return accion
