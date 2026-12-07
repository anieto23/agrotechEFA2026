"""Registro y autenticación de usuarios de la aplicación."""
import base64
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
LONGITUD_MAXIMA_NOMBRE = 40
TAMANO_MAXIMO_FOTO = 300 * 1024  # bytes; la foto se guarda en la propia base de datos
# Formatos de foto aceptados: tipo -> primeros bytes del archivo (para no fiarse de la extensión)
_FIRMAS_FOTO = {
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/webp": (b"RIFF",),
}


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
    _validar_password(password)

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


@dataclass(frozen=True)
class Perfil:
    username: str
    nombre: str  # nombre visible; si no tiene, el username
    foto: str  # data URL o "" si no tiene


def _validar_password(password: str) -> None:
    if not _LONGITUD_MINIMA_PASSWORD <= len(password) <= _LONGITUD_MAXIMA_PASSWORD:
        raise ValueError("La contraseña debe tener entre 8 y 128 caracteres.")


def _buscar(db, usuario_id: int) -> User:
    usuario = db.get(User, usuario_id)
    if usuario is None:
        raise ValueError("La cuenta ya no existe. Vuelve a iniciar sesión.")
    return usuario


def obtener_perfil(usuario_id: int) -> Perfil:
    with sesion() as db:
        usuario = _buscar(db, usuario_id)
        return Perfil(usuario.username, usuario.display_name or usuario.username, usuario.photo or "")


def cambiar_nombre(usuario_id: int, nombre: str) -> str:
    """Guarda el nombre visible (vacío: vuelve a usarse el usuario). Devuelve el que se verá."""
    nombre = " ".join(nombre.split())  # quita espacios de más y saltos de línea
    if len(nombre) > LONGITUD_MAXIMA_NOMBRE:
        raise ValueError(f"El nombre puede tener como mucho {LONGITUD_MAXIMA_NOMBRE} caracteres.")
    if any(not caracter.isprintable() for caracter in nombre):
        raise ValueError("El nombre tiene caracteres no válidos.")
    with sesion() as db:
        usuario = _buscar(db, usuario_id)
        usuario.display_name = nombre or None
        db.add(usuario)
        db.commit()
        return nombre or usuario.username


def foto_a_data_url(datos: bytes, tipo: str) -> str:
    """Comprueba que es una imagen PNG, JPEG o WebP pequeña y la convierte en data URL."""
    firmas = _FIRMAS_FOTO.get(tipo)
    if firmas is None:
        raise ValueError("La foto debe ser PNG, JPG o WebP.")
    if not datos:
        raise ValueError("El archivo está vacío.")
    if len(datos) > TAMANO_MAXIMO_FOTO:
        raise ValueError("La foto ocupa demasiado: el máximo es 300 KB.")
    es_webp = tipo != "image/webp" or datos[8:12] == b"WEBP"
    if not datos.startswith(firmas) or not es_webp:
        raise ValueError("El archivo no parece una imagen válida.")
    return f"data:{tipo};base64," + base64.b64encode(datos).decode("ascii")


def cambiar_foto(usuario_id: int, datos: bytes, tipo: str) -> str:
    foto = foto_a_data_url(datos, tipo)
    with sesion() as db:
        usuario = _buscar(db, usuario_id)
        usuario.photo = foto
        db.add(usuario)
        db.commit()
    return foto


def quitar_foto(usuario_id: int) -> None:
    with sesion() as db:
        usuario = _buscar(db, usuario_id)
        usuario.photo = None
        db.add(usuario)
        db.commit()


def cambiar_password(usuario_id: int, actual: str, nueva: str) -> None:
    """Pide la contraseña actual para que nadie la cambie con una sesión abierta ajena."""
    _validar_password(nueva)
    with sesion() as db:
        usuario = _buscar(db, usuario_id)
        if not verificar_password(actual, usuario.password_hash):
            raise ValueError("La contraseña actual no es correcta.")
        usuario.password_hash = hash_password(nueva)
        db.add(usuario)
        db.commit()
