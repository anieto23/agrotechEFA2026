"""Piezas de estilo comunes: tarjeta de cristal y título de sección.

Los efectos (cristal, animación al aparecer, brillo al pasar el ratón) están en
assets/agrotech.css con las clases «ag-…».
"""
import reflex as rx

from . import colors


def tarjeta(*hijos, interactiva: bool = False, clase: str = "", **props) -> rx.Component:
    """Tarjeta con el estilo de Agrotech. `interactiva` la eleva al pasar el ratón."""
    clases = ["ag-tarjeta", "ag-interactiva" if interactiva else "", clase]
    props.setdefault("width", "100%")
    return rx.card(*hijos, class_name=" ".join(c for c in clases if c), **props)


def icono_destacado(icono: str, color: str, tamano: int = 20) -> rx.Component:
    """Icono dentro de un cuadrado con un halo suave de su color."""
    return rx.box(
        rx.icon(tag=icono, size=tamano, color=color),
        display="flex",
        align_items="center",
        justify_content="center",
        padding="9px",
        border_radius="14px",
        background=colors.ICON_BACKGROUND,
        border=f"1px solid {colors.BORDER}",
        flex_shrink="0",
    )


def titulo_seccion(icono: str, titulo: str, color: str, subtitulo: str = "", tamano: str = "5") -> rx.Component:
    """Encabezado de una sección: icono, título y una línea de explicación opcional."""
    return rx.hstack(
        icono_destacado(icono, color, 18),
        rx.vstack(
            rx.heading(titulo, size=tamano, color=colors.TEXT),
            rx.text(subtitulo, color=colors.MUTED_TEXT, size="2") if subtitulo else rx.fragment(),
            spacing="0",
            align="start",
        ),
        align="center",
        spacing="3",
    )
