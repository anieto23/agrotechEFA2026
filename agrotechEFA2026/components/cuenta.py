"""Botón «Mi cuenta» de la cabecera: foto de perfil, nombre, contraseña y cerrar sesión."""
import reflex as rx

from ..db.usuarios import LONGITUD_MAXIMA_NOMBRE, TAMANO_MAXIMO_FOTO
from ..state.auth_state import AuthState
from . import colors

ID_SUBIDA_FOTO = "foto_perfil"
FORMATOS_FOTO = {"image/png": [".png"], "image/jpeg": [".jpg", ".jpeg"], "image/webp": [".webp"]}


def avatar(tamano: str = "3") -> rx.Component:
    """Foto del usuario o, si no tiene, sus iniciales."""
    return rx.avatar(
        src=AuthState.foto_perfil,
        fallback=AuthState.iniciales,
        size=tamano,
        radius="full",
        color_scheme="green",
        variant="solid",
    )


def boton_cuenta() -> rx.Component:
    return rx.menu.root(
        rx.menu.trigger(
            rx.button(
                avatar("2"),
                aria_label="Mi cuenta",
                title="Mi cuenta",
                variant="soft",
                color_scheme="gray",
                size="3",
                padding="0 6px",
            )
        ),
        rx.menu.content(
            rx.hstack(
                avatar("3"),
                rx.vstack(
                    rx.text(AuthState.nombre_visible, weight="bold", size="2", color=colors.TEXT),
                    rx.text("@", AuthState.usuario, " · ", AuthState.rol_visible, size="1", color=colors.MUTED_TEXT),
                    spacing="0",
                    align="start",
                ),
                spacing="3",
                align="center",
                padding="2",
            ),
            rx.menu.separator(),
            rx.menu.item(
                rx.icon(tag="user-round-cog", size=16),
                "Mi cuenta",
                on_click=AuthState.abrir_cuenta(True),
            ),
            rx.menu.item(
                rx.icon(tag="log-out", size=16),
                "Cerrar sesión",
                color="red",
                on_click=AuthState.cerrar_sesion,
            ),
            side="bottom",
            align="end",
            side_offset=8,
        ),
    )


def seccion(icono: str, titulo: str, *hijos) -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.icon(tag=icono, size=16, color=colors.ACCENT_GOLD),
            rx.text(titulo, weight="bold", size="3", color=colors.TEXT),
            spacing="2",
            align="center",
        ),
        *hijos,
        spacing="3",
        width="100%",
        align="start",
    )


def campo_password(nombre: str, etiqueta: str) -> rx.Component:
    return rx.vstack(
        rx.text(etiqueta, size="2", color=colors.MUTED_TEXT),
        rx.input(name=nombre, type="password", required=True, width="100%"),
        spacing="1",
        width="100%",
    )


def seccion_foto() -> rx.Component:
    return seccion(
        "image",
        "Foto de perfil",
        rx.hstack(
            avatar("6"),
            rx.vstack(
                rx.upload.root(
                    rx.button(rx.icon(tag="upload", size=15), "Cambiar foto", type="button", variant="soft"),
                    id=ID_SUBIDA_FOTO,
                    accept=FORMATOS_FOTO,
                    max_files=1,
                    multiple=False,
                    max_size=TAMANO_MAXIMO_FOTO,
                    no_drag=True,
                    on_drop=AuthState.subir_foto(rx.upload_files(upload_id=ID_SUBIDA_FOTO)),
                ),
                rx.cond(
                    AuthState.foto_perfil != "",
                    rx.button(
                        rx.icon(tag="trash-2", size=15),
                        "Quitar foto",
                        type="button",
                        variant="ghost",
                        color_scheme="red",
                        on_click=AuthState.borrar_foto,
                    ),
                    rx.fragment(),
                ),
                rx.text("PNG, JPG o WebP de hasta 300 KB.", size="1", color=colors.MUTED_TEXT),
                spacing="2",
                align="start",
            ),
            spacing="4",
            align="center",
        ),
    )


def seccion_nombre() -> rx.Component:
    return seccion(
        "id-card",
        "Nombre",
        rx.form(
            rx.hstack(
                rx.input(
                    name="nombre",
                    default_value=AuthState.nombre_visible,
                    placeholder=AuthState.usuario,
                    max_length=LONGITUD_MAXIMA_NOMBRE,
                    aria_label="Nombre que se ve en la web",
                    flex="1",
                ),
                rx.button("Guardar", type="submit"),
                spacing="2",
                width="100%",
            ),
            on_submit=AuthState.guardar_nombre,
            width="100%",
        ),
        rx.text(
            "Para entrar sigues usando tu usuario «", AuthState.usuario, "».",
            size="1",
            color=colors.MUTED_TEXT,
        ),
    )


def seccion_password() -> rx.Component:
    return seccion(
        "key-round",
        "Contraseña",
        rx.form(
            rx.vstack(
                campo_password("actual", "Contraseña actual"),
                campo_password("nueva", "Contraseña nueva (mínimo 8 caracteres)"),
                campo_password("confirmar", "Repite la contraseña nueva"),
                rx.button("Cambiar contraseña", type="submit"),
                spacing="3",
                width="100%",
                align="start",
            ),
            on_submit=AuthState.cambiar_password,
            reset_on_submit=True,
            width="100%",
        ),
    )


def dialogo_cuenta() -> rx.Component:
    return rx.dialog.root(
        rx.dialog.content(
            rx.vstack(
                rx.hstack(
                    rx.dialog.title("Mi cuenta", margin="0"),
                    rx.spacer(),
                    rx.dialog.close(
                        rx.button(rx.icon(tag="x", size=18), variant="ghost", color_scheme="gray", aria_label="Cerrar"),
                    ),
                    width="100%",
                    align="center",
                ),
                rx.cond(
                    AuthState.mensaje_cuenta != "",
                    rx.callout(AuthState.mensaje_cuenta, icon="circle_check", color_scheme="green", width="100%"),
                    rx.fragment(),
                ),
                rx.cond(
                    AuthState.error_cuenta != "",
                    rx.callout(AuthState.error_cuenta, icon="triangle_alert", color_scheme="red", width="100%", role="alert"),
                    rx.fragment(),
                ),
                seccion_foto(),
                rx.separator(),
                seccion_nombre(),
                rx.separator(),
                seccion_password(),
                rx.separator(),
                rx.button(
                    rx.icon(tag="log-out", size=16),
                    "Cerrar sesión",
                    on_click=AuthState.cerrar_sesion,
                    color_scheme="red",
                    variant="soft",
                    width="100%",
                ),
                spacing="4",
                width="100%",
            ),
            max_width="440px",
        ),
        open=AuthState.cuenta_abierta,
        on_open_change=AuthState.abrir_cuenta,
    )
