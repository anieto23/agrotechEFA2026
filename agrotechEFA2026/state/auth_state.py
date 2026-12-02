"""Estado de autenticación, mantenido en el servidor por sesión de Reflex."""
import logging
from typing import Any

import reflex as rx
from sqlalchemy.exc import SQLAlchemyError

from ..db.usuarios import (
    UsuarioSesion,
    autenticar_usuario,
    registrar_usuario,
)

logger = logging.getLogger(__name__)


class AuthState(rx.State):
    _usuario_id: int | None = None
    _usuario_nombre: str = ""
    _rol: str = ""
    _ruta_pendiente: str = "/"

    modo: str = "login"
    error_autenticacion: str = ""

    @rx.var
    def autenticado(self) -> bool:
        return self._usuario_id is not None

    @rx.var
    def puede_editar(self) -> bool:
        return self._rol == "farmer"

    @rx.event
    def comprobar_sesion(self):
        if self._usuario_id is not None:
            return rx.redirect("/")

    @rx.event
    def cambiar_modo(self, modo: str):
        if modo in ("login", "registro"):
            self.modo = modo
            self.error_autenticacion = ""

    @rx.event
    def iniciar_sesion(self, datos: dict[str, Any]):
        try:
            usuario = autenticar_usuario(
                datos.get("username", ""),
                datos.get("password", ""),
            )
        except ValueError as error:
            self.error_autenticacion = str(error)
            return
        except SQLAlchemyError:
            logger.exception("No se pudo consultar la base al iniciar sesión.")
            self.error_autenticacion = (
                "No se pudo conectar con la base de datos. Inténtalo de nuevo."
            )
            return

        return self._crear_sesion(usuario)

    @rx.event
    def crear_cuenta(self, datos: dict[str, Any]):
        password = datos.get("password", "")
        if password != datos.get("confirmar_password", ""):
            self.error_autenticacion = "Las contraseñas no coinciden."
            return

        try:
            usuario = registrar_usuario(
                datos.get("username", ""),
                password,
            )
        except ValueError as error:
            self.error_autenticacion = str(error)
            return
        except SQLAlchemyError:
            logger.exception("No se pudo registrar el usuario en la base de datos.")
            self.error_autenticacion = (
                "No se pudo guardar la cuenta. Inténtalo de nuevo."
            )
            return

        return self._crear_sesion(usuario)

    def _crear_sesion(self, usuario: UsuarioSesion):
        self._usuario_id = usuario.id
        self._usuario_nombre = usuario.username
        self._rol = usuario.role
        self.error_autenticacion = ""

        destino = self._ruta_pendiente
        self._ruta_pendiente = "/"
        if not destino.startswith("/") or destino.startswith("//") or destino == "/login":
            destino = "/"
        return rx.redirect(destino)

    @rx.event
    async def cerrar_sesion(self):
        from .dashboard_state import DashboardState

        panel = await self.get_state(DashboardState)
        panel._limpiar_datos_usuario()
        self._usuario_id = None
        self._usuario_nombre = ""
        self._rol = ""
        self._ruta_pendiente = "/"
        self.modo = "login"
        self.error_autenticacion = ""
        return rx.redirect("/login")
