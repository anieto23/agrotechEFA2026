"""Conexión a la base de datos.

Por defecto SQLite en `agrotech.db` (ignorado por git). Para usar otra base basta con
definir AGROTECH_DB_URL en el `.env`, p. ej. la de PostgreSQL de Supabase tal como la da
su panel (`postgresql://...`). Ver README, «Base de datos en Supabase».
"""
import os
from contextlib import contextmanager
from typing import Iterator

from dotenv import load_dotenv
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from . import models  # noqa: F401  (registra las tablas en SQLModel.metadata)

URL_POR_DEFECTO = "sqlite:///agrotech.db"

# Lee el .env de la raíz (si existe) sin pisar las variables ya definidas en el sistema
load_dotenv()

_motor: Engine | None = None


def normalizar_url(url: str) -> str:
    """Usa el driver psycopg 3 (el instalado) con las URL de PostgreSQL copiadas tal cual."""
    for prefijo in ("postgres://", "postgresql://"):
        if url.startswith(prefijo):
            return "postgresql+psycopg://" + url[len(prefijo):]
    return url


def crear_motor(url: str | None = None) -> Engine:
    url = normalizar_url(url or os.environ.get("AGROTECH_DB_URL") or URL_POR_DEFECTO)
    if url.startswith("sqlite"):
        # SQLite solo deja usar la conexión desde el hilo que la creó, y Reflex usa varios
        return create_engine(url, connect_args={"check_same_thread": False})
    # En una base remota la conexión puede cortarse sin avisar: se comprueba antes de usarla
    return create_engine(url, pool_pre_ping=True)


def obtener_motor() -> Engine:
    """Motor compartido por toda la app; se crea la primera vez que se pide."""
    global _motor
    if _motor is None:
        _motor = crear_motor()
    return _motor


def crear_tablas(motor: Engine | None = None) -> None:
    """Crea las tablas de golpe, sin migraciones. Solo para tests con bases en memoria;
    la app y el seed usan migrar.actualizar_bd()."""
    SQLModel.metadata.create_all(motor or obtener_motor())


@contextmanager
def sesion(motor: Engine | None = None) -> Iterator[Session]:
    """Abre una sesión corta: `with sesion() as s: ...`.

    expire_on_commit=False deja usar los objetos devueltos después de cerrar la sesión
    (la interfaz los recibe ya cerrada).
    """
    with Session(motor or obtener_motor(), expire_on_commit=False) as s:
        yield s
