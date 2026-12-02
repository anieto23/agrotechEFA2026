"""Página de inicio de sesión y registro."""
import reflex as rx

from ..components import colors
from ..state.auth_state import AuthState


def campo_credencial(
    etiqueta: str,
    nombre: str,
    tipo: str,
    placeholder: str,
) -> rx.Component:
    return rx.vstack(
        rx.text(etiqueta, color=colors.TEXT, size="2", weight="medium"),
        rx.input(
            name=nombre,
            type=tipo,
            auto_complete=True,
            placeholder=placeholder,
            required=True,
            width="100%",
        ),
        spacing="2",
        align="start",
        width="100%",
    )


def formulario_inicio_sesion() -> rx.Component:
    return rx.form(
        rx.vstack(
            campo_credencial(
                "Nombre de usuario",
                "username",
                "text",
                "Tu usuario",
            ),
            campo_credencial(
                "Contraseña",
                "password",
                "password",
                "Tu contraseña",
            ),
            rx.button(
                "Iniciar sesión",
                type="submit",
                color_scheme="green",
                size="3",
                width="100%",
            ),
            spacing="4",
            width="100%",
        ),
        on_submit=AuthState.iniciar_sesion,
        width="100%",
    )


def formulario_registro() -> rx.Component:
    return rx.form(
        rx.vstack(
            campo_credencial(
                "Nombre de usuario",
                "username",
                "text",
                "Elige un usuario",
            ),
            campo_credencial(
                "Contraseña",
                "password",
                "password",
                "Mínimo 8 caracteres",
            ),
            campo_credencial(
                "Repite la contraseña",
                "confirmar_password",
                "password",
                "Escribe de nuevo la contraseña",
            ),
            rx.text(
                "Las cuentas nuevas se crean con el rol de agricultor.",
                color=colors.MUTED_TEXT,
                size="1",
            ),
            rx.button(
                "Crear cuenta",
                type="submit",
                color_scheme="green",
                size="3",
                width="100%",
            ),
            spacing="4",
            width="100%",
        ),
        on_submit=AuthState.crear_cuenta,
        width="100%",
    )


def pagina_login() -> rx.Component:
    return rx.center(
        rx.cond(
            AuthState.autenticado,
            rx.fragment(),
            rx.vstack(
                rx.hstack(
                    rx.image(
                        src="/logo.png",
                        alt="Logo de Agrotech",
                        width="64px",
                        height="64px",
                        object_fit="contain",
                    ),
                    rx.vstack(
                        rx.heading("Agrotech", size="6", color=colors.TEXT),
                        rx.text(
                            "AGRICULTURA INTELIGENTE",
                            color=colors.MUTED_TEXT,
                            size="1",
                            weight="bold",
                            letter_spacing="0.12em",
                        ),
                        spacing="1",
                        align="start",
                    ),
                    spacing="3",
                    align="center",
                ),
                rx.card(
                    rx.vstack(
                        rx.heading(
                            rx.cond(
                                AuthState.modo == "login",
                                "Bienvenido de nuevo",
                                "Crea tu cuenta",
                            ),
                            size="6",
                            color=colors.TEXT,
                            text_align="center",
                            width="100%",
                        ),
                        rx.text(
                            "Accede a tus parcelas y mediciones.",
                            color=colors.MUTED_TEXT,
                            size="2",
                            text_align="center",
                            width="100%",
                        ),
                        rx.hstack(
                            rx.button(
                                "Iniciar sesión",
                                type="button",
                                on_click=AuthState.cambiar_modo("login"),
                                variant=rx.cond(
                                    AuthState.modo == "login",
                                    "solid",
                                    "soft",
                                ),
                                color_scheme="green",
                                size="2",
                                style={"flex": "1"},
                            ),
                            rx.button(
                                "Registrarse",
                                type="button",
                                on_click=AuthState.cambiar_modo("registro"),
                                variant=rx.cond(
                                    AuthState.modo == "registro",
                                    "solid",
                                    "soft",
                                ),
                                color_scheme="green",
                                size="2",
                                style={"flex": "1"},
                            ),
                            spacing="2",
                            width="100%",
                        ),
                        rx.cond(
                            AuthState.error_autenticacion != "",
                            rx.callout(
                                AuthState.error_autenticacion,
                                icon="triangle_alert",
                                color_scheme="red",
                                width="100%",
                            ),
                            rx.fragment(),
                        ),
                        rx.cond(
                            AuthState.modo == "login",
                            formulario_inicio_sesion(),
                            formulario_registro(),
                        ),
                        spacing="4",
                        align="start",
                        width="100%",
                    ),
                    width="100%",
                    max_width="440px",
                    padding="6",
                    background=colors.SURFACE,
                    border=f"1px solid {colors.BORDER}",
                    border_radius="22px",
                    box_shadow="0 22px 52px rgba(0, 0, 0, 0.24)",
                ),
                spacing="6",
                align="center",
                width="100%",
                max_width="440px",
            ),
        ),
        width="100%",
        min_height="100vh",
        padding={"initial": "4", "sm": "6"},
        background=(
            "radial-gradient(ellipse at 16% 0%, #183522 0%, "
            f"{colors.DASHBOARD_BACKGROUND} 46%, #07110B 100%)"
        ),
    )
