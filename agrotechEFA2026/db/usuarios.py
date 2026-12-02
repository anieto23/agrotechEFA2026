"""Registro y autenticación de usuarios de la aplicación."""
import re
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from .models import User
from .seguridad import hash_password, verificar_password
from .session import sesion

_PATRON_USUARIO = re.compile(r"[a-z0-9._-]{3,32}\Z")
_LONGITUD_MINIMA_PASSWORD = 8
_LONGITUD_MAXIMA_PASSWORD = 128


@dataclass(frozen=True)
class UsuarioSesion:
    id: int
    username: str
    role: str


def _normalizar_usuario(username: str) -> str:
    username = username.strip().lower()
    if not _PATRON_USUARIO.fullmatch(username):
        raise ValueError(
            "El usuario debe tener entre 3 y 32 caracteres: letras, números, punto, "
            "guion o guion bajo."
        )
    return username


def registrar_usuario(username: str, password: str) -> UsuarioSesion:
    """Registra un agricultor; el rol no se acepta desde el formulario."""
    username = _normalizar_usuario(username)
    if not _LONGITUD_MINIMA_PASSWORD <= len(password) <= _LONGITUD_MAXIMA_PASSWORD:
        raise ValueError("La contraseña debe tener entre 8 y 128 caracteres.")

    with sesion() as db:
        usuario = User(
            username=username,
            password_hash=hash_password(password),
            role="farmer",
        )
        db.add(usuario)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise ValueError("Ese nombre de usuario ya está registrado.") from None
        db.refresh(usuario)
        if usuario.id is None:
            raise RuntimeError("La base de datos no devolvió el id del usuario creado.")
        return UsuarioSesion(usuario.id, usuario.username, usuario.role)


def autenticar_usuario(username: str, password: str) -> UsuarioSesion:
    """Comprueba las credenciales y devuelve solo los datos de sesión necesarios."""
    username = username.strip().lower()
    if not username or not password:
        raise ValueError("Usuario o contraseña incorrectos.")

    with sesion() as db:
        usuario = db.exec(select(User).where(User.username == username)).first()
        if usuario is None or not verificar_password(password, usuario.password_hash):
            raise ValueError("Usuario o contraseña incorrectos.")
        if usuario.id is None:
            raise RuntimeError("La cuenta no tiene un id válido.")
        return UsuarioSesion(usuario.id, usuario.username, usuario.role)
