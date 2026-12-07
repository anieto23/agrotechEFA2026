import reflex as rx

from . import colors
from ..state.dashboard_state import DashboardState


def icono_aviso(sector: dict[str, rx.Var], tamano: int) -> rx.Component:
    """Icono del aviso del sector (vacío si no tiene); la forma cambia, no solo el color."""
    return rx.cond(
        sector["alert_severity"] == "danger",
        rx.icon(tag="octagon-alert", size=tamano, color="#FF8A73"),
        rx.cond(
            sector["alert_severity"] == "warning",
            rx.icon(tag="triangle-alert", size=tamano, color=colors.ACCENT_GOLD),
            rx.fragment(),
        ),
    )


def etiqueta_completa(sector: dict[str, rx.Var]) -> rx.Component:
    return rx.vstack(
        rx.text(sector["name"], size="2", weight="bold"),
        rx.text(sector["crop_icon"], size="5"),
        rx.text(sector["crop"], size="1"),
        rx.cond(
            sector["alert_severity"] == "warning",
            rx.badge(
                rx.icon(tag="triangle-alert", size=14),
                rx.text("Aviso activo", size="1"),
                color_scheme="orange",
            ),
            rx.cond(
                sector["alert_severity"] == "danger",
                rx.badge(
                    rx.icon(tag="octagon-alert", size=14),
                    rx.text("Alerta activa", size="1"),
                    color_scheme="red",
                ),
                rx.fragment(),
            ),
        ),
        spacing="1",
        align="center",
        text_align="center",
    )


def etiqueta_compacta(sector: dict[str, rx.Var]) -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.text(sector["crop_icon"], size="3"),
            icono_aviso(sector, 14),
            spacing="1",
            align="center",
        ),
        rx.text(sector["name"], size="1", weight="bold", white_space="nowrap"),
        spacing="0",
        align="center",
    )


def etiqueta_mini(sector: dict[str, rx.Var]) -> rx.Component:
    """Solo un icono: el aviso si lo hay, si no el del cultivo. El nombre sale al abrirlo."""
    return rx.cond(
        sector["alert_severity"] != "",
        icono_aviso(sector, 14),
        rx.text(sector["crop_icon"], size="1", line_height="1"),
    )


def sector_cell(sector: dict[str, rx.Var]) -> rx.Component:
    """Sector rectangular o poligonal, ubicado en porcentajes del plano."""

    return rx.box(
        rx.box(
            rx.button(
                position="absolute",
                top="0",
                left="0",
                width="100%",
                height="100%",
                padding="2",
                border="0",
                border_radius="0",
                background=rx.cond(
                    sector["alert_severity"] == "danger",
                    "#623C2D",
                    rx.cond(
                        sector["alert_severity"] == "warning",
                        "#62542F",
                        "#31563A",
                    ),
                ),
                clip_path=rx.cond(
                    sector["outline"] != "",
                    sector["outline"],
                    "inset(0)",
                ),
                pointer_events="auto",
                class_name="ag-sector",
                on_click=DashboardState.abrir_sector(sector["id"]),
                aria_label=f"Abrir {sector['name']}, cultivo {sector['crop']}",
            ),
            rx.el.svg(
                rx.el.polygon(
                    points=sector["stroke_points"],
                    fill="none",
                    stroke=colors.ACCENT_GOLD,
                    stroke_width="2.5",
                    vector_effect="non-scaling-stroke",
                ),
                position="absolute",
                top="0",
                left="0",
                width="100%",
                height="100%",
                view_box="0 0 100 100",
                preserve_aspect_ratio="none",
                pointer_events="none",
            ),
            position="absolute",
            top="0",
            left="0",
            width="100%",
            height="100%",
        ),
        rx.box(
            # El tamaño depende del hueco del sector: en uno pequeño (junto a una
            # diagonal) la etiqueta completa se saldría, así que se resume
            rx.match(
                sector["label_size"],
                ("mini", etiqueta_mini(sector)),
                ("compacta", etiqueta_compacta(sector)),
                etiqueta_completa(sector),
            ),
            position="absolute",
            top=sector["label_y"] + "%",
            left=sector["label_x"] + "%",
            transform="translate(-50%, -50%)",
            max_width="90%",
            pointer_events="none",
            z_index="1",
        ),
        position="absolute",
        left=rx.cond(sector["outline"] != "", "0%", sector["left"] + "%"),
        top=rx.cond(sector["outline"] != "", "0%", sector["top"] + "%"),
        width=rx.cond(sector["outline"] != "", "100%", sector["width"] + "%"),
        height=rx.cond(sector["outline"] != "", "100%", sector["height"] + "%"),
        color=colors.TEXT,
        white_space="normal",
        pointer_events="none",
    )


def contorno_parcela_svg() -> rx.Component:
    """Dibuja el borde de la parcela seleccionada."""
    forma = DashboardState.parcela_seleccionada["shape"]
    puntos_contorno = rx.cond(
        forma == "dibujada",
        DashboardState.parcela_seleccionada["stroke_points"],
        rx.cond(
            forma == "cuadrado",
            "16,0 84,0 84,100 16,100",
            rx.cond(
                forma == "poligono",
                "18,0 83,8 100,42 76,100 15,92 0,35",
                "0,0 100,0 100,100 0,100",
            ),
        ),
    )

    return rx.el.svg(
        rx.cond(
            forma == "circulo",
            rx.el.ellipse(
                cx="50",
                cy="50",
                rx="49",
                ry="48",
                fill="none",
                stroke=colors.ACCENT_GOLD,
                stroke_width="2",
                vector_effect="non-scaling-stroke",
            ),
            rx.el.polygon(
                points=puntos_contorno,
                fill="none",
                stroke=colors.ACCENT_GOLD,
                stroke_width="2",
                vector_effect="non-scaling-stroke",
            ),
        ),
        position="absolute",
        top="0",
        left="0",
        width="100%",
        height="100%",
        view_box="0 0 100 100",
        preserve_aspect_ratio="none",
        pointer_events="none",
    )


def parcela_map() -> rx.Component:
    """Vista esquemática de la forma y los sectores de una parcela."""

    forma = DashboardState.parcela_seleccionada["shape"]
    recorte = rx.cond(
        forma == "dibujada",
        DashboardState.parcela_seleccionada["outline"],
        rx.cond(
            forma == "circulo",
            "ellipse(49% 48% at 50% 50%)",
            rx.cond(
                forma == "cuadrado",
                "inset(0 16%)",
                rx.cond(
                    forma == "poligono",
                    "polygon(18% 0, 83% 8%, 100% 42%, 76% 100%, 15% 92%, 0 35%)",
                    "inset(0)",
                ),
            ),
        ),
    )

    return rx.box(
        rx.box(
            rx.foreach(DashboardState.sectores_parcela, sector_cell),
            position="absolute",
            top="0",
            left="0",
            width="100%",
            height="100%",
            overflow="hidden",
            clip_path=recorte,
            background=(
                "repeating-linear-gradient(0deg, #173522 0px, #173522 18px, "
                "#1A3A25 18px, #1A3A25 20px)"
            ),
        ),
        contorno_parcela_svg(),
        position="relative",
        width="100%",
        max_width=rx.cond(forma == "circulo", "480px", "760px"),
        aspect_ratio=rx.cond(
            (forma == "circulo") | (forma == "dibujada"),
            "1 / 1",
            "3 / 2",
        ),
        overflow="visible",
        border=f"2px solid {colors.BORDER}",
        border_radius="20px",
        box_shadow="0 18px 42px rgba(0, 0, 0, 0.28)",
        class_name="ag-entra",
        role="group",
        aria_label="Plano de parcela dividido en sectores",
    )
