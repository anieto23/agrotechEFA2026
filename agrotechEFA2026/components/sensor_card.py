import reflex as rx

from . import colors


def sensor_card(
    title: str,
    value: str,
    unit: str,
    description: str,
    icon: str,
    color: str,
    badge: str = "Simulado",
) -> rx.Component:
    """Tarjeta para mostrar la lectura de un sensor."""

    return rx.card(
        rx.vstack(
            rx.hstack(
                rx.box(
                    rx.icon(
                        tag=icon,
                        size=26,
                        color=color,
                    ),
                    padding="10px",
                    border_radius="14px",
                    background=colors.ICON_BACKGROUND,
                    border=f"1px solid {colors.BORDER}",
                ),
                rx.spacer(),
                rx.badge(badge, color_scheme="green", variant="soft"),
                width="100%",
                align="center",
            ),
            rx.vstack(
                rx.text(title, color=colors.MUTED_TEXT, size="2", weight="medium"),
                rx.hstack(
                    rx.heading(value, size="7", color=colors.TEXT),
                    rx.text(unit, color=colors.MUTED_TEXT, size="2"),
                    align="baseline",
                    spacing="1",
                ),
                rx.text(description, color=colors.MUTED_TEXT, size="1"),
                width="100%",
                align="start",
                spacing="2",
            ),
            width="100%",
            spacing="4",
            align="start",
        ),
        width="100%",
        height="100%",
        background=colors.SURFACE,
        border=f"1px solid {colors.BORDER}",
        border_radius="20px",
        box_shadow="0 14px 34px rgba(0, 0, 0, 0.18)",
    )
