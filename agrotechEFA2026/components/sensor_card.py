import reflex as rx

from . import colors
from .estilo import tarjeta


def sensor_card(
    title: str,
    value: str,
    unit: str,
    description: str,
    icon: str,
    color: str,
    badge: str = "Simulado",
    *extra: rx.Component,
) -> rx.Component:
    """Tarjeta para mostrar la lectura de un sensor."""

    return tarjeta(
        rx.vstack(
            rx.hstack(
                rx.box(
                    rx.icon(
                        tag=icon,
                        size=24,
                        color=color,
                    ),
                    padding="10px",
                    border_radius="14px",
                    background=colors.ICON_BACKGROUND,
                    border=f"1px solid {colors.BORDER}",
                    class_name="ag-icono-sensor",
                ),
                rx.spacer(),
                rx.badge(badge, color_scheme="green", variant="soft", radius="full"),
                width="100%",
                align="center",
            ),
            rx.vstack(
                rx.text(
                    title,
                    color=colors.MUTED_TEXT,
                    size="1",
                    weight="bold",
                    letter_spacing="0.08em",
                    text_transform="uppercase",
                ),
                rx.hstack(
                    rx.heading(value, size="8", color=colors.TEXT, class_name="ag-cifra"),
                    rx.text(unit, color=colors.MUTED_TEXT, size="3", weight="medium"),
                    align="baseline",
                    spacing="1",
                ),
                rx.text(description, color=colors.MUTED_TEXT, size="1"),
                width="100%",
                align="start",
                spacing="2",
            ),
            *extra,
            width="100%",
            spacing="4",
            align="start",
        ),
        interactiva=True,
        clase="ag-sensor",
        height="100%",
        # El color del sensor pinta la línea de arriba y el halo del icono (ver agrotech.css)
        style={"--ag-color": color},
    )
