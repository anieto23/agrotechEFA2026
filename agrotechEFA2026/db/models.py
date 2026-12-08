"""Tablas de la base de datos, tal como están en docs/contrato.md.

Las tablas no validan rangos al crearse (SQLModel no lo hace con table=True):
las comprobaciones van en las funciones que guardan datos.

Nombres de tablas y columnas en inglés (como las bases y el JSON de la API);
el resto del código en español.
"""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, Column, Index, Text, UniqueConstraint
from sqlalchemy import false as sa_false
from sqlmodel import Field, Relationship, SQLModel

# Tipo de medida -> (unidad, mínimo válido, máximo válido). Mismos valores que el simulador.
TIPOS_MEDIDA = {
    "temperature": ("ºC", -10.0, 50.0),
    "air_humidity": ("%", 0.0, 100.0),
    "soil_moisture": ("%", 0.0, 100.0),
    "light": ("lx", 0.0, 120000.0),
    "ph": ("pH", 0.0, 14.0),
}

ROLES = ("farmer", "technician")
TIPOS_PARCELA = ("indoor", "outdoor")
# «drawn»: contorno dibujado por el usuario, guardado en Parcel.outline
FORMAS_PARCELA = ("rectangle", "square", "circle", "polygon", "drawn")

# En exterior no se puede ventilar, calentar, nebulizar ni encender luces: solo regar y sombrear.
ACCIONES_POR_TIPO = {
    "indoor": ("irrigation", "shading", "ventilation", "heating", "misting", "lighting"),
    "outdoor": ("irrigation", "shading"),
}
# Qué orden corrige cada medida cuando baja (LOW) o sube (HIGH) de su umbral. None: no hay
# forma de corregirla (la tierra mojada no se seca a voluntad: solo se deja de regar y se espera).
# El pH no está: no se corrige a distancia.
CORRECCIONES = {
    "soil_moisture": {"LOW": "irrigation", "HIGH": None},
    "temperature": {"LOW": "heating", "HIGH": "ventilation"},
    "air_humidity": {"LOW": "misting", "HIGH": "ventilation"},
    "light": {"LOW": "lighting", "HIGH": "shading"},
}
# pending: esperando al aparato · running: el aparato la está haciendo · done / failed: terminada
ESTADOS_ACCION = ("pending", "running", "done", "failed", "cancelled", "expired")  # expired: nadie la cumplió a tiempo
ORIGENES_ACCION = ("manual", "auto")


def ahora_utc() -> datetime:
    """Fecha y hora actual en UTC. SQLModel exige fechas con zona horaria."""
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    password_hash: str
    role: str = "farmer"
    created_at: datetime = Field(default_factory=ahora_utc)
    # Nombre que se ve en la web (el usuario para entrar no cambia). Vacío: se usa username
    display_name: Optional[str] = None
    # Foto de perfil como «data URL» (data:image/...;base64,...), máx. ~300 KB; vacío: iniciales
    photo: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))


class Parcel(SQLModel, table=True):
    __tablename__ = "parcels"

    id: Optional[int] = Field(default=None, primary_key=True)
    owner_id: int = Field(foreign_key="users.id", index=True)
    name: str
    kind: str = "outdoor"
    area_m2: float
    shape: str = "rectangle"
    province: str
    municipality: str
    # Solo si shape es «drawn»: vértices [[x, y], ...] en % del plano (0-100), como los dibuja el panel
    outline: Optional[list[list[float]]] = Field(default=None, sa_type=JSON)
    location: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    created_at: datetime = Field(default_factory=ahora_utc)

    sectors: list["Sector"] = Relationship(back_populates="parcel")


class ParcelViewer(SQLModel, table=True):
    """Técnicos que pueden ver una parcela que no es suya."""

    __tablename__ = "parcel_viewers"

    parcel_id: int = Field(foreign_key="parcels.id", primary_key=True)
    user_id: int = Field(foreign_key="users.id", primary_key=True)


class Crop(SQLModel, table=True):
    __tablename__ = "crops"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True)
    description: str = ""

    ranges: list["CropRange"] = Relationship(back_populates="crop")


class CropRange(SQLModel, table=True):
    """Rango óptimo de una magnitud para un cultivo. `source` dice de dónde sale el dato."""

    __tablename__ = "crop_ranges"
    __table_args__ = (UniqueConstraint("crop_id", "type"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    crop_id: int = Field(foreign_key="crops.id")
    type: str
    optimal_min: float
    optimal_max: float
    source: str

    crop: Optional[Crop] = Relationship(back_populates="ranges")


class Sector(SQLModel, table=True):
    """Zona de una parcela, rectangular o dibujada, con un cultivo y sus sensores.

    La posición y el contorno opcional van en % del plano de la parcela (0-100).
    Sus sensores comparten una clave: la del aparato (p. ej. un ESP32) que mide ese sector.
    """

    __tablename__ = "sectors"

    id: Optional[int] = Field(default=None, primary_key=True)
    parcel_id: int = Field(foreign_key="parcels.id", index=True)
    name: str
    crop_id: Optional[int] = Field(default=None, foreign_key="crops.id")
    # Cultivo que el agricultor escribe a mano porque no está en la lista (sin datos de la FAO:
    # los avisos usan solo sus límites). Solo se usa si crop_id está vacío.
    custom_crop: Optional[str] = None
    left_pct: float = 0.0
    top_pct: float = 0.0
    width_pct: float = 100.0
    height_pct: float = 100.0
    outline: Optional[list[list[float]]] = Field(default=None, sa_type=JSON)
    api_key_hash: str
    active: bool = True
    # Si está activa, cada aviso nuevo manda sola la orden que lo corrige (ver CORRECCIONES)
    automation: bool = Field(default=False, sa_column_kwargs={"server_default": sa_false()})
    # Última vez que el sensor del sector habló con la app (envió una medida o pidió sus órdenes)
    device_seen_at: Optional[datetime] = None

    parcel: Optional[Parcel] = Relationship(back_populates="sectors")
    sensors: list["Sensor"] = Relationship(back_populates="sector")


class Sensor(SQLModel, table=True):
    __tablename__ = "sensors"
    __table_args__ = (UniqueConstraint("sector_id", "type"),)  # un sensor de cada tipo por sector

    id: Optional[int] = Field(default=None, primary_key=True)
    sector_id: int = Field(foreign_key="sectors.id", index=True)
    type: str
    unit: str
    description: str = ""
    # Si están vacíos se usan los óptimos del cultivo del sector
    threshold_low: Optional[float] = None
    threshold_high: Optional[float] = None
    active: bool = True

    sector: Optional[Sector] = Relationship(back_populates="sensors")


class SensorData(SQLModel, table=True):
    __tablename__ = "sensor_data"
    __table_args__ = (Index("ix_sensor_data_sensor_tiempo", "sensor_id", "timestamp"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    sensor_id: int = Field(foreign_key="sensors.id")
    timestamp: datetime
    value: float
    raw: Optional[str] = None


class Alert(SQLModel, table=True):
    __tablename__ = "alerts"

    id: Optional[int] = Field(default=None, primary_key=True)
    sensor_id: int = Field(foreign_key="sensors.id", index=True)
    timestamp: datetime = Field(default_factory=ahora_utc)
    type: str  # "LOW" o "HIGH"
    message: str
    # Visto: el usuario lo ha abierto y sale de la lista de avisos
    acknowledged: bool = False
    # Resuelto: la medida ha vuelto a lo normal. Mientras no lo esté, no se crea otro igual
    resolved: bool = Field(default=False, sa_column_kwargs={"server_default": sa_false()})
    resolved_at: Optional[datetime] = None  # cuándo volvió la medida a lo normal


class Action(SQLModel, table=True):
    """Orden enviada desde la app (regar, ventilar...) que ejecuta el aparato o el simulador."""

    __tablename__ = "actions"

    id: Optional[int] = Field(default=None, primary_key=True)
    parcel_id: int = Field(foreign_key="parcels.id", index=True)
    # Sector donde se hace (lo recoge el aparato de ese sector); vacío = toda la parcela
    sector_id: Optional[int] = Field(default=None, foreign_key="sectors.id", index=True)
    user_id: int = Field(foreign_key="users.id")
    type: str
    duration_min: Optional[int] = None
    status: str = "pending"  # ver ESTADOS_ACCION
    origin: str = Field(default="manual", sa_column_kwargs={"server_default": "manual"})  # manual o auto
    created_at: datetime = Field(default_factory=ahora_utc)
    started_at: Optional[datetime] = None
    done_at: Optional[datetime] = None
