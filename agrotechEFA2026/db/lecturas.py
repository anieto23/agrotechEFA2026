"""Entrada de lecturas desde los aparatos o el simulador (ver docs/contrato.md).

La API llama a `guardar_lectura`; aquí no hay nada de HTTP para poder probarlo sin servidor.
"""
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlmodel import Session, select

from .acciones import automatizar, marcar_contacto
from .consultas import evaluar_estado, limites_sensor
from .models import TIPOS_MEDIDA, Alert, Parcel, Sector, Sensor, SensorData
from .seguridad import hash_api_key
from .session import sesion

NOMBRES_MEDIDA = {
    "temperature": "Temperatura",
    "air_humidity": "Humedad del aire",
    "soil_moisture": "Humedad del suelo",
    "light": "Luz",
    "ph": "Acidez del suelo",
}
# Margen para relojes un poco adelantados; más allá es un error del aparato
MARGEN_FUTURO = timedelta(minutes=5)


class ClaveIncorrecta(Exception):
    """La clave del aparato no es la del sector del sensor (HTTP 401)."""


class NoEncontrado(Exception):
    """El sensor no existe o está desactivado (HTTP 404)."""


@dataclass
class SensorDelAparato:
    sensor_id: int
    type: str
    unit: str
    value: Optional[float] = None  # última lectura: el aparato de prueba sigue desde ahí


@dataclass
class Aparato:
    parcel_name: str
    sector_name: str
    sensors: list[SensorDelAparato]


def _ultimo_valor(s: Session, sensor_id: int) -> Optional[float]:
    return s.exec(
        select(SensorData.value)
        .where(SensorData.sensor_id == sensor_id)
        .order_by(SensorData.timestamp.desc())
        .limit(1)
    ).first()


def aparato_por_clave(clave: str) -> Aparato:
    """Sector y sensores activos a los que puede enviar un aparato con esa clave.

    Así un aparato recién conectado sabe qué sensor_id usar sin que nadie se lo copie.
    """
    if not clave:
        raise ClaveIncorrecta("Falta la clave del aparato.")
    with sesion() as s:
        sector = s.exec(select(Sector).where(Sector.api_key_hash == hash_api_key(clave))).first()
        if sector is None or not sector.active:
            raise ClaveIncorrecta("Esta clave no está conectada a ningún sector de Agrotech.")
        marcar_contacto(s, sector)
        s.commit()
        parcela = s.get(Parcel, sector.parcel_id)
        sensores = s.exec(
            select(Sensor).where(Sensor.sector_id == sector.id, Sensor.active == True).order_by(Sensor.id)  # noqa: E712
        ).all()
        return Aparato(
            parcel_name=parcela.name,
            sector_name=sector.name,
            sensors=[
                SensorDelAparato(sensor.id, sensor.type, sensor.unit, _ultimo_valor(s, sensor.id))
                for sensor in sensores
            ],
        )


@dataclass
class Resultado:
    lectura: SensorData
    alerta: Optional[Alert]


def _mensaje_alerta(sensor: Sensor, valor: float, minimo: Optional[float], maximo: Optional[float]) -> str:
    nombre = NOMBRES_MEDIDA.get(sensor.type, sensor.type)
    if minimo is not None and valor < minimo:
        limite = f"{minimo:g}-{maximo:g}" if maximo is not None else f"mínimo {minimo:g}"
        return f"{nombre} {valor:g} {sensor.unit}, por debajo de lo recomendado ({limite} {sensor.unit})"
    limite = f"{minimo:g}-{maximo:g}" if minimo is not None else f"máximo {maximo:g}"
    return f"{nombre} {valor:g} {sensor.unit}, por encima de lo recomendado ({limite} {sensor.unit})"


def _alerta_si_hace_falta(s: Session, sensor: Sensor, sector: Sector, lectura: SensorData) -> Optional[Alert]:
    """Crea una alerta si la lectura sale del rango y resuelve las que ya no tienen motivo.

    Si la medida vuelve a lo normal (p. ej. la tierra seca después de regar), el aviso de ese
    sensor queda resuelto y sale de la lista aunque nadie lo haya abierto; si pasa de bajo a
    alto, se resuelve el de bajo. Mientras un problema siga sin resolverse no se crea otro
    aviso igual, aunque ya se haya visto: así no reaparece con cada lectura.
    """
    minimo, maximo = limites_sensor(s, sensor, sector)
    estado = evaluar_estado(lectura.value, minimo, maximo)
    tipo = {"low": "LOW", "high": "HIGH"}.get(estado)
    abiertas = s.exec(
        select(Alert).where(Alert.sensor_id == sensor.id, Alert.resolved == False)  # noqa: E712
    ).all()
    if estado in ("ok", "low", "high"):  # sin rango no se puede saber si se ha arreglado
        for resuelta in (alerta for alerta in abiertas if alerta.type != tipo):
            resuelta.resolved = True
            resuelta.resolved_at = lectura.timestamp
            resuelta.acknowledged = True
            s.add(resuelta)
    if tipo is None:
        return None
    sin_resolver = next((alerta for alerta in abiertas if alerta.type == tipo), None)
    if sin_resolver:
        return sin_resolver
    alerta = Alert(
        sensor_id=sensor.id,
        timestamp=lectura.timestamp,
        type=tipo,
        message=_mensaje_alerta(sensor, lectura.value, minimo, maximo),
    )
    s.add(alerta)
    automatizar(s, sensor, sector, tipo)  # el aviso se guarda igual en el historial
    return alerta


def guardar_lectura(
    sensor_id: int,
    clave: str,
    valor: float,
    timestamp: Optional[datetime] = None,
    tipo: Optional[str] = None,
    unidad: Optional[str] = None,
) -> Resultado:
    """Valida y guarda una lectura. `tipo` y `unidad`, si llegan, deben coincidir con el sensor."""
    with sesion() as s:
        sensor = s.get(Sensor, sensor_id)
        sector = s.get(Sector, sensor.sector_id) if sensor else None
        if sensor is None or not sensor.active or not sector.active:
            raise NoEncontrado("El sensor no existe o está desactivado.")
        if not clave or hash_api_key(clave) != sector.api_key_hash:
            raise ClaveIncorrecta("Clave del aparato incorrecta.")
        marcar_contacto(s, sector)

        if tipo is not None and tipo != sensor.type:
            raise ValueError(f"Este sensor mide {sensor.type}, no {tipo}.")
        if unidad is not None and unidad != sensor.unit:
            raise ValueError(f"La unidad de este sensor es {sensor.unit}, no {unidad}.")
        _, minimo, maximo = TIPOS_MEDIDA[sensor.type]
        if not math.isfinite(valor) or not minimo <= valor <= maximo:
            raise ValueError(f"Valor fuera de rango: {sensor.type} debe estar entre {minimo:g} y {maximo:g} {sensor.unit}.")

        ahora = datetime.now(timezone.utc)
        if timestamp is None:
            timestamp = ahora
        elif timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)  # sin zona horaria se entiende UTC
        if timestamp > ahora + MARGEN_FUTURO:
            raise ValueError("La fecha de la lectura está en el futuro: revisa el reloj del aparato.")

        lectura = SensorData(sensor_id=sensor.id, timestamp=timestamp.astimezone(timezone.utc), value=float(valor))
        s.add(lectura)
        alerta = _alerta_si_hace_falta(s, sensor, sector, lectura)
        s.commit()
        return Resultado(lectura, alerta)
