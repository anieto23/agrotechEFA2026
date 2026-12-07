"""Página de inicio de sesión y registro."""
import reflex as rx

from ..components import colors
from ..components.estilo import icono_destacado, tarjeta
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
            size="3",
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


def ventaja(icono: str, color: str, titulo: str, texto: str) -> rx.Component:
    return rx.hstack(
        icono_destacado(icono, color),
        rx.vstack(
            rx.text(titulo, color=colors.TEXT, size="3", weight="bold"),
            rx.text(texto, color=colors.MUTED_TEXT, size="2"),
            spacing="0",
            align="start",
        ),
        spacing="3",
        align="center",
        class_name="ag-ventaja",
    )


def marca(tamano_logo: str) -> rx.Component:
    """Logo y nombre de Agrotech."""
    return rx.hstack(
        rx.image(
            src="/logo.png",
            alt="Logo de Agrotech",
            width=tamano_logo,
            height=tamano_logo,
            object_fit="contain",
            class_name="ag-flota",
        ),
        rx.vstack(
            rx.heading("Agrotech", size="6", color=colors.TEXT),
            rx.text(
                "AGRICULTURA INTELIGENTE",
                color=colors.PARCEL_STATUS,
                size="1",
                weight="bold",
                letter_spacing="0.14em",
            ),
            spacing="1",
            align="start",
        ),
        spacing="3",
        align="center",
    )


def presentacion() -> rx.Component:
    """Lado izquierdo en pantallas grandes: qué es Agrotech en tres líneas."""
    return rx.box(
        rx.vstack(
            marca("64px"),
            rx.heading(
                "Tu cultivo, medido y vigilado en tiempo real.",
                size="9",
                line_height="1.05",
                max_width="520px",
                class_name="ag-titulo-degradado",
            ),
            rx.text(
                "Sensores en cada sector, avisos cuando algo se sale de lo normal "
                "y los rangos óptimos de cada cultivo en un solo panel.",
                color=colors.MUTED_TEXT,
                size="4",
                max_width="480px",
            ),
            rx.vstack(
                ventaja("activity", colors.ACCENT_WATER, "Lecturas al momento",
                        "Temperatura, humedad, luz y pH de cada sector."),
                ventaja("bell-ring", colors.ACCENT_GOLD, "Avisos claros",
                        "Te dice qué sector necesita atención y por qué."),
                ventaja("sprout", colors.PARCEL_STATUS, "Datos de la FAO",
                        "pH y temperatura óptimos de 100 cultivos, con su fuente."),
                spacing="4",
                align="start",
                padding_top="2",
            ),
            spacing="6",
            align="start",
            class_name="ag-entra",
        ),
        # En el móvil no cabe: allí solo se ve la marca encima del formulario
        display=rx.breakpoints(initial="none", md="block"),
    )


def selector_modo(modo: str, texto: str) -> rx.Component:
    return rx.button(
        texto,
        type="button",
        on_click=AuthState.cambiar_modo(modo),
        # "soft" y no "ghost": ghost tiene márgenes negativos y se monta sobre el otro botón
        variant=rx.cond(AuthState.modo == modo, "solid", "soft"),
        color_scheme=rx.cond(AuthState.modo == modo, "green", "gray"),
        size="2",
        radius="full",
        style={"flex": "1"},
    )


def pagina_login() -> rx.Component:
    return rx.center(
        rx.cond(
            AuthState.autenticado,
            rx.fragment(),
            rx.grid(
                presentacion(),
                rx.vstack(
                    rx.box(marca("52px"), display=rx.breakpoints(initial="block", md="none")),
                    tarjeta(
                        rx.vstack(
                            rx.heading(
                                rx.cond(
                                    AuthState.modo == "login",
                                    "Bienvenido de nuevo",
                                    "Crea tu cuenta",
                                ),
                                size="6",
                                color=colors.TEXT,
                            ),
                            rx.text(
                                "Accede a tus parcelas y mediciones.",
                                color=colors.MUTED_TEXT,
                                size="2",
                            ),
                            rx.hstack(
                                selector_modo("login", "Iniciar sesión"),
                                selector_modo("registro", "Registrarse"),
                                spacing="1",
                                width="100%",
                                padding="1",
                                border_radius="999px",
                                background="rgba(7, 17, 11, 0.55)",
                                border=f"1px solid {colors.BORDER}",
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
                        padding="6",
                    ),
                    rx.text(
                        "II Reto Agrotech Startup 2026 · EFA El Soto · Software libre (GPL v3)",
                        color=colors.MUTED_TEXT,
                        size="1",
                        text_align="center",
                        width="100%",
                    ),
                    spacing="5",
                    align="center",
                    width="100%",
                    max_width="440px",
                    justify_self="center",
                ),
                columns={"initial": "1", "md": "2"},
                spacing="9",
                align="center",
                width="100%",
                max_width="1100px",
            ),
        ),
        width="100%",
        min_height="100vh",
        padding={"initial": "4", "sm": "6"},
        class_name="ag-fondo",
    )
