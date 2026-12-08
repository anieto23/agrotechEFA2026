"""Órdenes a distancia (regar, ventilar...) y automatización de los sectores.

La app crea la orden en `pending`; el aparato del sector la recoge con su clave
(GET /api/device/actions), avisa de que empieza (`running`) y de que ha terminado
(`done` o `failed`) con PATCH /api/actions/{id}. Mientras, sigue enviando lecturas: así se ve
en el panel cómo sube o baja la medida. El agricultor puede cancelar una orden (`cancelled`):
deja de salir en la lista del aparato y este la para. Si nadie la recoge o la termina a tiempo,
caduca (`expired`): así ninguna orden se queda esperando para siempre.

Cada vez que el aparato habla con la app se guarda la hora (`Sector.device_seen_at`): sin un
sensor conectado no se pueden mandar órdenes, porque nadie las cumpliría.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlmodel import Session, col, or_, select

from .models import ACCIONES_POR_TIPO, CORRECCIONES, Action, Parcel, Sector, Sensor
from .seguridad import hash_api_key
from .session import sesion

DURACION_POR_DEFECTO_MIN = 10
ACTIVAS = ("pending", "running")
# El sensor manual pregunta cada 2 s y el ESP32 envía cada 30 s: con 90 s de silencio, desconectado
SEGUNDOS_CONECTADO = 90
SEGUNDOS_ENTRE_MARCAS = 10  # no se escribe en la base cada vez que el aparato pregunta
MINUTOS_CADUCA_PENDIENTE = 2  # una orden que nadie recoge en este tiempo caduca
MINUTOS_MARGEN_EN_MARCHA = 5  # y una en marcha, si pasa su duración más este margen sin terminar
# Cambios de estado que puede pedir el aparato (una orden cancelada ya no se puede tocar)
PASOS_PERMITIDOS = {
    "pending": ("running", "done", "failed"),
    "running": ("done", "failed"),
}
# Órdenes que se contradicen: no pueden estar esperando o en marcha a la vez en un sector
CONTRARIAS = {
    "heating": ("ventilation",),
    "ventilation": ("heating", "misting"),
    "misting": ("ventilation",),
    "lighting": ("shading",),
    "shading": ("lighting",),
}
NOMBRES = {
    "irrigation": "Regar",
    "heating": "Calentar",
    "ventilation": "Ventilar",
    "misting": "Nebulizar",
    "lighting": "Encender luces",
    "shading": "Sombrear",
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


def _utc(fecha: Optional[datetime]) -> Optional[datetime]:
    # SQLite devuelve las fechas sin zona horaria; se guardan siempre en UTC
    return fecha.replace(tzinfo=timezone.utc) if fecha is not None and fecha.tzinfo is None else fecha


def marcar_contacto(s: Session, sector: Sector, ahora: Optional[datetime] = None) -> None:
    """Apunta que el sensor del sector acaba de hablar con la app (sin guardar: lo hace quien llama)."""
    ahora = ahora or datetime.now(timezone.utc)
    visto = _utc(sector.device_seen_at)
    if visto is None or (ahora - visto).total_seconds() >= SEGUNDOS_ENTRE_MARCAS:
        sector.device_seen_at = ahora
        s.add(sector)


def sensor_conectado(sector: Sector, ahora: Optional[datetime] = None) -> bool:
    """True si el sensor del sector ha hablado con la app hace poco."""
    visto = _utc(getattr(sector, "device_seen_at", None))
    ahora = ahora or datetime.now(timezone.utc)
    return visto is not None and (ahora - visto).total_seconds() <= SEGUNDOS_CONECTADO


def _hora_de_caducar(accion: Action) -> datetime:
    if accion.status == "pending":
        return _utc(accion.created_at) + timedelta(minutes=MINUTOS_CADUCA_PENDIENTE)
    duracion = accion.duration_min or DURACION_POR_DEFECTO_MIN
    return _utc(accion.started_at or accion.created_at) + timedelta(minutes=duracion + MINUTOS_MARGEN_EN_MARCHA)


def caducar_ordenes(s: Session, sector_id: int, ahora: Optional[datetime] = None) -> None:
    """Pasa a `expired` las órdenes del sector que nadie ha recogido o terminado a tiempo."""
    ahora = ahora or datetime.now(timezone.utc)
    activas = s.exec(
        select(Action).where(Action.sector_id == sector_id, col(Action.status).in_(ACTIVAS))
    ).all()
    for accion in activas:
        if ahora > _hora_de_caducar(accion):
            accion.status = "expired"
            accion.done_at = ahora
            s.add(accion)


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


def contraria_activa(s: Session, sector_id: int, tipo: str) -> Optional[Action]:
    """Orden contraria a `tipo` (p. ej. ventilar si se quiere calentar) esperando o en marcha."""
    contrarias = CONTRARIAS.get(tipo, ())
    if not contrarias:
        return None
    return s.exec(
        select(Action).where(
            Action.sector_id == sector_id,
            col(Action.type).in_(contrarias),
            col(Action.status).in_(ACTIVAS),
        )
    ).first()


def motivo_para_no_enviar(s: Session, sector_id: int, tipo: str) -> Optional[str]:
    """Por qué no se puede mandar esta orden ahora en el sector, o None si se puede."""
    caducar_ordenes(s, sector_id)  # una orden olvidada no debe bloquear las nuevas
    if orden_activa(s, sector_id, tipo):
        return "Ya hay una orden igual esperando o en marcha en este sector."
    contraria = contraria_activa(s, sector_id, tipo)
    if contraria is not None:
        return (
            f"No se puede «{NOMBRES.get(tipo, tipo)}» mientras hay una orden de "
            f"«{NOMBRES.get(contraria.type, contraria.type)}». Cancélala primero."
        )
    return None


def automatizar(s: Session, sensor: Sensor, sector: Sector, tipo_alerta: str) -> Optional[Action]:
    """Con la automatización activa, un aviso nuevo manda solo la orden que lo corrige.

    No se manda si ya hay una igual o una contraria esperando o en marcha en ese sector
    (la automatización no lleva la contraria a lo que ha pedido el agricultor).
    """
    if not sector.automation:
        return None
    parcela = s.get(Parcel, sector.parcel_id)
    tipo = accion_correctora(parcela.kind, sensor.type, tipo_alerta)
    if tipo is None or motivo_para_no_enviar(s, sector.id, tipo):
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


def ordenes_activas(clave: str) -> list[OrdenAparato]:
    """Órdenes esperando o en marcha del aparato con esa clave, de la más antigua a la más nueva.

    El aparato empieza las `pending`; si una que tiene `running` ya no sale, es que se canceló.
    """
    with sesion() as s:
        sector = _sector_por_clave(s, clave)
        marcar_contacto(s, sector)
        caducar_ordenes(s, sector.id)
        s.commit()
        acciones = s.exec(
            select(Action)
            .where(_de_este_aparato(sector), col(Action.status).in_(ACTIVAS))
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
        marcar_contacto(s, sector)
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
