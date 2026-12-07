"""Estado de autenticación, mantenido en el servidor por sesión de Reflex."""
import logging
from typing import Any

import reflex as rx
from sqlalchemy.exc import SQLAlchemyError

from ..db import usuarios as cuentas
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

    # Datos de «Mi cuenta» (botón a la derecha de los avisos)
    usuario: str = ""
    nombre_visible: str = ""
    foto_perfil: str = ""  # data URL; vacío: se muestran las iniciales
    cuenta_abierta: bool = False
    mensaje_cuenta: str = ""
    error_cuenta: str = ""

    @rx.var
    def autenticado(self) -> bool:
        return self._usuario_id is not None

    @rx.var
    def puede_editar(self) -> bool:
        return self._rol == "farmer"

    @rx.var
    def rol_visible(self) -> str:
        return "Agricultor" if self._rol == "farmer" else "Técnico (solo consulta)"

    @rx.var
    def iniciales(self) -> str:
        """Hasta dos iniciales del nombre, para el avatar sin foto."""
        palabras = self.nombre_visible.split()
        return "".join(palabra[0] for palabra in palabras[:2]).upper() or "?"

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
        self._cargar_perfil()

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
        self.usuario = ""
        self.nombre_visible = ""
        self.foto_perfil = ""
        self.cuenta_abierta = False
        self._limpiar_mensajes_cuenta()
        return rx.redirect("/login")

    # ---------- Mi cuenta ----------

    def _cargar_perfil(self) -> None:
        try:
            perfil = cuentas.obtener_perfil(self._usuario_id)
        except (ValueError, SQLAlchemyError):
            logger.exception("No se pudo leer el perfil del usuario.")
            self.usuario = self.nombre_visible = self._usuario_nombre
            self.foto_perfil = ""
            return
        self.usuario = perfil.username
        self.nombre_visible = perfil.nombre
        self.foto_perfil = perfil.foto

    def _limpiar_mensajes_cuenta(self) -> None:
        self.mensaje_cuenta = ""
        self.error_cuenta = ""

    def _guardar_cuenta(self, accion, mensaje_ok: str) -> bool:
        """Ejecuta un cambio de la cuenta y deja el mensaje de éxito o de error."""
        self._limpiar_mensajes_cuenta()
        if self._usuario_id is None:
            self.error_cuenta = "Tu sesión ha caducado. Vuelve a iniciar sesión."
            return False
        try:
            accion()
        except ValueError as error:
            self.error_cuenta = str(error)
            return False
        except SQLAlchemyError:
            logger.exception("No se pudo guardar el cambio de la cuenta.")
            self.error_cuenta = "No se pudo guardar. Inténtalo de nuevo."
            return False
        self.mensaje_cuenta = mensaje_ok
        return True

    @rx.event
    def abrir_cuenta(self, abierta: bool):
        self.cuenta_abierta = abierta
        self._limpiar_mensajes_cuenta()

    @rx.event
    def guardar_nombre(self, datos: dict[str, Any]):
        def accion():
            self.nombre_visible = cuentas.cambiar_nombre(self._usuario_id, datos.get("nombre", ""))

        self._guardar_cuenta(accion, "Nombre guardado.")

    @rx.event
    async def subir_foto(self, archivos: list[rx.UploadFile]):
        if not archivos:
            return
        archivo = archivos[0]
        # Se lee un byte de más para saber si pasa del límite sin cargar archivos enormes
        datos = await archivo.read(cuentas.TAMANO_MAXIMO_FOTO + 1)

        def accion():
            self.foto_perfil = cuentas.cambiar_foto(self._usuario_id, datos, archivo.content_type or "")

        self._guardar_cuenta(accion, "Foto de perfil actualizada.")

    @rx.event
    def borrar_foto(self):
        def accion():
            cuentas.quitar_foto(self._usuario_id)
            self.foto_perfil = ""

        self._guardar_cuenta(accion, "Foto quitada.")

    @rx.event
    def cambiar_password(self, datos: dict[str, Any]):
        nueva = datos.get("nueva", "")
        if nueva != datos.get("confirmar", ""):
            self._limpiar_mensajes_cuenta()
            self.error_cuenta = "Las contraseñas nuevas no coinciden."
            return
        self._guardar_cuenta(
            lambda: cuentas.cambiar_password(self._usuario_id, datos.get("actual", ""), nueva),
            "Contraseña cambiada.",
        )
