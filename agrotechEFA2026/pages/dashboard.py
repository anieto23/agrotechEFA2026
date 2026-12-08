import reflex as rx

from ..components import colors
from ..components.cuenta import boton_cuenta, dialogo_cuenta
from ..components.estilo import tarjeta, titulo_seccion
from ..components.parcel_map import contorno_parcela_svg, parcela_map
from ..components.sensor_card import sensor_card
from ..state.auth_state import AuthState
from ..state.dashboard_state import (
    ICONOS_CULTIVO_POR_PARCELA,
    OPCION_DIVIDIR_SECTORES,
    OPCION_SECTOR_UNICO,
    PASO_CONTORNO,
    PASO_DATOS,
    PASO_SECTORES,
    PASO_SUPERFICIE,
    PASO_TIPO,
    PUNTOS_CUADRICULA,
    SENSORES,
    TIPO_EXTERIOR,
    TIPO_INTERIOR,
    TOTAL_PASOS_CREACION,
    ZOOM_MAXIMO,
    ZOOM_MINIMO,
    DashboardState,
)


def tarjeta_notificacion(alerta: dict[str, rx.Var]) -> rx.Component:
    # Al pulsarlo lleva al sector y el aviso sale de la lista (ver DashboardState.abrir_aviso)
    return rx.popover.close(
        rx.el.button(
            rx.hstack(
                rx.box(
                    rx.cond(
                        alerta["severity"] == "danger",
                        rx.icon(
                            tag="octagon-alert",
                            size=20,
                            color="#FF8A78",
                        ),
                        rx.icon(
                            tag="triangle-alert",
                            size=20,
                            color=colors.ACCENT_GOLD,
                        ),
                    ),
                    padding="2",
                    border_radius="12px",
                    background=colors.ICON_BACKGROUND,
                ),
                rx.vstack(
                    rx.cond(
                        alerta["severity"] == "danger",
                        rx.badge(
                            alerta["message"],
                            color_scheme="red",
                            variant="soft",
                            white_space="normal",
                            text_align="left",
                        ),
                        rx.badge(
                            alerta["message"],
                            color_scheme="orange",
                            variant="soft",
                            white_space="normal",
                            text_align="left",
                        ),
                    ),
                    rx.text(
                        alerta["parcel_name"],
                        color=colors.TEXT,
                        size="2",
                        weight="bold",
                    ),
                    rx.text(
                        alerta["sector_name"],
                        color=colors.MUTED_TEXT,
                        size="1",
                    ),
                    spacing="1",
                    align="start",
                    width="100%",
                ),
                rx.spacer(),
                rx.icon(
                    tag="arrow-up-right",
                    size=16,
                    color=colors.MUTED_TEXT,
                ),
                align="center",
                width="100%",
                spacing="2",
            ),
            on_click=DashboardState.abrir_aviso(alerta["id"], alerta["url"]),
            type="button",
            aria_label="Ver el aviso de " + alerta["sector_name"] + ": " + alerta["message"],
            width="100%",
            padding="8px",
            border_radius="14px",
            border="0",
            background="transparent",
            color=colors.TEXT,
            text_align="left",
            cursor="pointer",
            _hover={"background": colors.SURFACE_HOVER},
        )
    )


def campana_notificaciones() -> rx.Component:
    return rx.popover.root(
        rx.popover.trigger(
            rx.button(
                rx.box(
                    rx.icon(tag="bell-ring", size=19),
                    rx.cond(
                        DashboardState.notificaciones.length() > 0,
                        rx.badge(
                            DashboardState.notificaciones.length(),
                            color_scheme="red",
                            variant="solid",
                            aria_label="Avisos activos",
                            class_name="ag-latido",
                            position="absolute",
                            top="-8px",
                            right="-10px",
                        ),
                        rx.fragment(),
                    ),
                    position="relative",
                    width="20px",
                    height="20px",
                ),
                aria_label="Abrir alertas y avisos",
                color_scheme="orange",
                variant="soft",
                size="3",
            )
        ),
        rx.popover.content(
            rx.vstack(
                rx.hstack(
                    rx.icon(
                        tag="bell-ring",
                        size=19,
                        color=colors.ACCENT_GOLD,
                    ),
                    rx.heading("Alertas y avisos", size="4", color=colors.TEXT),
                    rx.spacer(),
                    rx.popover.close(
                        rx.button(
                            rx.icon(tag="history", size=15),
                            "Historial",
                            on_click=DashboardState.abrir_historial(True),
                            variant="soft",
                            size="1",
                        ),
                    ),
                    align="center",
                    width="100%",
                ),
                rx.text(
                    DashboardState.notificaciones.length(),
                    " avisos activos",
                    color=colors.MUTED_TEXT,
                    size="2",
                ),
                rx.cond(
                    DashboardState.notificaciones.length() > 0,
                    rx.vstack(
                        rx.foreach(
                            DashboardState.notificaciones,
                            tarjeta_notificacion,
                        ),
                        spacing="2",
                        width="100%",
                    ),
                    rx.callout(
                        "No hay alertas activas.",
                        icon="circle_check",
                        color_scheme="green",
                        width="100%",
                    ),
                ),
                spacing="3",
                align="start",
                width="100%",
            ),
            side="bottom",
            align="end",
            side_offset=8,
            style={
                "width": "min(360px, calc(100vw - 32px))",
                "maxHeight": "70vh",
                "overflowY": "auto",
            },
        ),
    )


def estado_aviso_historial(aviso: dict[str, rx.Var]) -> rx.Component:
    """Etiqueta del estado con icono y texto (no solo color)."""
    return rx.match(
        aviso["state"],
        (
            "resuelto",
            rx.badge(rx.icon(tag="circle-check", size=12),
                     rx.cond(aviso["resolved_when"] != "", "Resuelto el " + aviso["resolved_when"], "Resuelto"),
                     color_scheme="green", variant="soft"),
        ),
        (
            "visto",
            rx.badge(rx.icon(tag="eye", size=12), aviso["state_text"], color_scheme="gray", variant="soft"),
        ),
        rx.badge(rx.icon(tag="bell-ring", size=12), aviso["state_text"],
                 color_scheme=rx.cond(aviso["severity"] == "danger", "red", "orange"), variant="soft"),
    )


def fila_historial(aviso: dict[str, rx.Var]) -> rx.Component:
    return rx.el.button(
        rx.hstack(
            rx.cond(
                aviso["severity"] == "danger",
                rx.icon(tag="octagon-alert", size=18, color="#FF8A78", flex_shrink="0"),
                rx.icon(tag="triangle-alert", size=18, color=colors.ACCENT_GOLD, flex_shrink="0"),
            ),
            rx.vstack(
                rx.text(aviso["message"], size="2", weight="medium", color=colors.TEXT),
                rx.text(
                    aviso["parcel_name"], " · ", aviso["sector_name"],
                    size="1", color=colors.MUTED_TEXT,
                ),
                rx.hstack(
                    rx.hstack(
                        rx.icon(tag="clock", size=12, color=colors.MUTED_TEXT),
                        rx.text(aviso["when"], size="1", color=colors.MUTED_TEXT),
                        spacing="1",
                        align="center",
                    ),
                    estado_aviso_historial(aviso),
                    spacing="2",
                    align="center",
                    wrap="wrap",
                ),
                spacing="1",
                align="start",
                width="100%",
            ),
            spacing="3",
            align="start",
            width="100%",
        ),
        on_click=DashboardState.ir_a_aviso_del_historial(aviso["url"]),
        type="button",
        aria_label="Ir al sector del aviso: " + aviso["message"],
        width="100%",
        padding="10px",
        border_radius="14px",
        border=f"1px solid {colors.BORDER}",
        background="transparent",
        color=colors.TEXT,
        text_align="left",
        cursor="pointer",
        _hover={"background": colors.SURFACE_HOVER},
    )


def dialogo_historial() -> rx.Component:
    return rx.dialog.root(
        rx.dialog.content(
            rx.vstack(
                rx.hstack(
                    rx.icon(tag="history", size=20, color=colors.ACCENT_GOLD),
                    rx.dialog.title("Historial de avisos", margin="0"),
                    rx.spacer(),
                    rx.dialog.close(
                        rx.button(rx.icon(tag="x", size=18), variant="ghost", color_scheme="gray", aria_label="Cerrar"),
                    ),
                    width="100%",
                    align="center",
                ),
                rx.dialog.description(
                    "Todos los avisos de tus parcelas, también los ya arreglados. Pulsa uno para ir a su sector.",
                    size="2",
                    color=colors.MUTED_TEXT,
                ),
                rx.cond(
                    DashboardState.historial_cargando,
                    rx.hstack(rx.spinner(), rx.text("Cargando historial…", size="2"), align="center"),
                    rx.cond(
                        DashboardState.error_historial != "",
                        rx.callout(DashboardState.error_historial, icon="triangle_alert", color_scheme="red", width="100%"),
                        rx.cond(
                            DashboardState.historial_avisos.length() > 0,
                            rx.vstack(
                                rx.foreach(DashboardState.historial_avisos, fila_historial),
                                spacing="2",
                                width="100%",
                            ),
                            rx.callout("Todavía no ha habido ningún aviso.", icon="circle_check",
                                       color_scheme="green", width="100%"),
                        ),
                    ),
                ),
                spacing="3",
                width="100%",
            ),
            max_width="560px",
            max_height="85vh",
            overflow_y="auto",
        ),
        open=DashboardState.historial_abierto,
        on_open_change=DashboardState.abrir_historial,
    )


def cabecera() -> rx.Component:
    return rx.hstack(
        rx.hstack(
            rx.box(
                rx.image(
                    src="/logo.png",
                    alt="Logo de Agrotech",
                    width="56px",
                    height="56px",
                    object_fit="contain",
                ),
                padding="2",
                border_radius="18px",
                background="linear-gradient(145deg, #254B30, #13291B)",
                border=f"1px solid {colors.BORDER}",
                box_shadow="0 8px 24px rgba(0, 0, 0, 0.24)",
                flex_shrink="0",
                class_name="ag-logo",
            ),
            rx.vstack(
                rx.heading("Agrotech", size="6", color=colors.TEXT),
                rx.text(
                    "AGRICULTURA INTELIGENTE",
                    color=colors.PARCEL_STATUS,
                    size="1",
                    weight="bold",
                    letter_spacing="0.12em",
                    # En el móvil choca con la campana: solo se ve en pantallas mayores
                    display=rx.breakpoints(initial="none", sm="block"),
                ),
                spacing="1",
                align="start",
            ),
            spacing="4",
            align="center",
            width={"initial": "60%", "sm": "75%"},
        ),
        rx.box(
            rx.hstack(
                campana_notificaciones(),
                boton_cuenta(),
                dialogo_cuenta(),
                dialogo_historial(),
                align="center",
                spacing="2",
            ),
            position="absolute",
            top="12px",
            right="12px",
            z_index="2",
        ),
        width="100%",
        align="center",
        justify="between",
        spacing="0",
        wrap="wrap",
        padding="3",
        position="relative",
        border_radius="22px",
        class_name="ag-cabecera",
    )


def ilustracion_cultivo(parcela: dict[str, rx.Var]) -> rx.Component:
    return rx.box(
        rx.box(
            rx.tooltip(
                rx.cond(
                    parcela["weather_icon"] != "",
                    rx.text(
                        parcela["weather_icon"],
                        font_size="24px",
                        line_height="1",
                    ),
                    rx.icon(
                        tag="cloud-alert",
                        size=24,
                        color=colors.MUTED_TEXT,
                    ),
                ),
                content=parcela["weather_condition"],
                aria_label=parcela["weather_condition"],
            ),
            position="absolute",
            right="16px",
            top="14px",
        ),
        rx.grid(
            *[
                rx.box(
                    rx.cond(
                        parcela[f"crop_icon_{indice}"] == "",
                        rx.icon(
                            tag="sprout",
                            size=21,
                            color=colors.PARCEL_STATUS,
                        ),
                        rx.text(
                            parcela[f"crop_icon_{indice}"],
                            font_size="22px",
                            line_height="1",
                        ),
                    ),
                    display="flex",
                    align_items="center",
                    justify_content="center",
                    min_height="34px",
                    border_radius="10px",
                    background="rgba(11, 27, 16, 0.36)",
                )
                for indice in range(ICONOS_CULTIVO_POR_PARCELA)
            ],
            columns="3",
            spacing="2",
            position="absolute",
            left="12px",
            bottom="12px",
            width="58%",
        ),
        width="100%",
        height="108px",
        position="relative",
        overflow="hidden",
        class_name="ag-campo",
        border_radius="16px",
        background=(
            "linear-gradient(145deg, rgba(64, 113, 56, 0.82), rgba(17, 47, 28, 0.96)), "
            "repeating-linear-gradient(135deg, #315B36 0px, #315B36 10px, #244A2D 10px, #244A2D 20px)"
        ),
        border=f"1px solid {colors.BORDER}",
    )


def ilustracion_opcion_sector(dividida: bool) -> rx.Component:
    if dividida:
        dibujo = rx.grid(
            *[
                rx.box(
                    rx.icon(tag="sprout", size=22, color=colors.PARCEL_STATUS),
                    display="flex",
                    align_items="center",
                    justify_content="center",
                    min_height="34px",
                    border_radius="8px",
                    background="#285034",
                    border="1px solid #47724A",
                )
                for _ in range(4)
            ],
            columns="2",
            spacing="2",
            width="88px",
        )
    else:
        dibujo = rx.vstack(
            rx.hstack(
                rx.icon(tag="sprout", size=22, color=colors.PARCEL_STATUS),
                rx.icon(tag="sprout", size=22, color=colors.PARCEL_STATUS),
                rx.icon(tag="sprout", size=22, color=colors.PARCEL_STATUS),
                spacing="4",
            ),
            rx.text(
                "UNA ZONA CONTINUA",
                color=colors.MUTED_TEXT,
                size="1",
                weight="bold",
                letter_spacing="0.1em",
            ),
            spacing="1",
            align="center",
        )

    return rx.box(
        dibujo,
        width="100%",
        min_height="92px",
        display="flex",
        align_items="center",
        justify_content="center",
        border_radius="15px",
        background="linear-gradient(145deg, #24452D, #142B1D)",
        border=f"1px solid {colors.BORDER}",
    )


def tarjeta_parcela(parcela: dict[str, rx.Var]) -> rx.Component:
    return tarjeta(
        rx.vstack(
            ilustracion_cultivo(parcela),
            rx.hstack(
                rx.badge(
                    rx.icon(tag="map", size=14),
                    rx.text("Parcela"),
                    color_scheme="green",
                    variant="soft",
                ),
                rx.cond(
                    parcela["alert_severity"] == "warning",
                    rx.badge(
                        rx.icon(tag="triangle-alert", size=16),
                        rx.text("Aviso activo"),
                        color_scheme="orange",
                    ),
                    rx.cond(
                        parcela["alert_severity"] == "danger",
                        rx.badge(
                            rx.icon(tag="octagon-alert", size=16),
                            rx.text("Alerta activa"),
                            color_scheme="red",
                        ),
                        rx.fragment(),
                    ),
                ),
                rx.spacer(),
                rx.cond(
                    AuthState.puede_editar,
                    rx.button(
                        rx.icon(tag="trash-2", size=16, color="var(--red-9)"),
                        on_click=DashboardState.solicitar_eliminacion_parcela(
                            parcela["id"]
                        ),
                        variant="ghost",
                        color_scheme="red",
                        size="2",
                        padding="1",
                        aria_label=f"Eliminar parcela {parcela['name']}",
                    ),
                    rx.fragment(),
                ),
                width="100%",
                align="center",
            ),
            rx.heading(parcela["name"], size="5", color=colors.TEXT),
            rx.hstack(
                rx.icon(tag="ruler", size=16, color=colors.ACCENT_GOLD),
                rx.text(
                    parcela["area_m2"],
                    " m²",
                    color=colors.MUTED_TEXT,
                    size="3",
                ),
                rx.text(
                    rx.cond(
                        parcela["kind"] == "indoor",
                        "Interior · invernadero",
                        "Exterior · campo",
                    ),
                    color=colors.MUTED_TEXT,
                    size="2",
                ),
                align="center",
                spacing="2",
            ),
            rx.text(
                "Abre la parcela para consultar sus sectores y mediciones.",
                color=colors.MUTED_TEXT,
                size="2",
            ),
            rx.button(
                rx.icon(tag="arrow-up-right", size=16),
                "Abrir parcela",
                on_click=DashboardState.abrir_parcela(parcela["id"]),
                width="100%",
                color_scheme="green",
                size="3",
            ),
            rx.cond(
                AuthState.puede_editar
                & (DashboardState.parcela_id_pendiente_eliminar == parcela["id"]),
                rx.vstack(
                    rx.text(
                        "¿Eliminar esta parcela y todos sus sectores?",
                        color=colors.TEXT,
                        size="2",
                    ),
                    rx.hstack(
                        rx.button(
                            "Cancelar",
                            on_click=DashboardState.cancelar_eliminacion_parcela,
                            variant="soft",
                            width="100%",
                        ),
                        rx.button(
                            "Confirmar eliminación",
                            on_click=DashboardState.confirmar_eliminacion_parcela,
                            color_scheme="red",
                            width="100%",
                        ),
                        width="100%",
                        wrap="wrap",
                    ),
                    spacing="2",
                    width="100%",
                ),
                rx.fragment(),
            ),
            spacing="3",
            align="start",
            width="100%",
        ),
        width="100%",
        height="100%",
        interactiva=True,
    )


def punto_contorno(punto: dict[str, rx.Var]) -> rx.Component:
    return rx.box(
        position="absolute",
        left=punto["x"] + "%",
        top=punto["y"] + "%",
        transform="translate(-50%, -50%)",
        width="16px",
        height="16px",
        border_radius="50%",
        background=colors.ACCENT_GOLD,
        border=f"3px solid {colors.DASHBOARD_BACKGROUND}",
        box_shadow=f"0 0 0 2px {colors.TEXT}",
        pointer_events="none",
        z_index="2",
    )


def punto_disponible() -> rx.Component:
    return rx.box(
        width="10px",
        height="10px",
        border=f"2px solid {colors.ACCENT_GOLD}",
        border_radius="50%",
        background=colors.DASHBOARD_BACKGROUND,
        pointer_events="none",
    )


def controles_zoom() -> rx.Component:
    return rx.hstack(
        rx.hstack(
            rx.icon(tag="scan-search", size=16, color=colors.ACCENT_WATER),
            rx.text("Zoom", color=colors.MUTED_TEXT, size="2"),
            align="center",
            spacing="1",
        ),
        rx.button(
            rx.icon(tag="minus", size=16),
            on_click=DashboardState.alejar_lienzo,
            disabled=DashboardState.zoom_porcentaje <= ZOOM_MINIMO,
            variant="soft",
            aria_label="Alejar cuadrícula",
        ),
        rx.text(
            DashboardState.zoom_porcentaje,
            "%",
            color=colors.TEXT,
            size="2",
            aria_live="polite",
        ),
        rx.button(
            rx.icon(tag="plus", size=16),
            on_click=DashboardState.acercar_lienzo,
            disabled=DashboardState.zoom_porcentaje >= ZOOM_MAXIMO,
            variant="soft",
            aria_label="Acercar cuadrícula",
        ),
        rx.button(
            rx.icon(tag="maximize", size=15),
            "Restablecer",
            on_click=DashboardState.restablecer_zoom_lienzo,
            variant="soft",
            aria_label="Restablecer zoom de la cuadrícula",
        ),
        width="100%",
        wrap="wrap",
        align="center",
        spacing="2",
    )


def lienzo_zoom(contenido: rx.Component, etiqueta: str) -> rx.Component:
    return rx.box(
        rx.box(
            contenido,
            position="relative",
            width=DashboardState.ancho_lienzo_zoom,
            aspect_ratio="1 / 1",
            background=colors.DASHBOARD_BACKGROUND,
        ),
        width="100%",
        max_width="480px",
        aspect_ratio="1 / 1",
        overflow="auto",
        border=f"1px solid {colors.BORDER}",
        border_radius="18px",
        role="group",
        aria_label=etiqueta,
    )


def lineas_cuadricula() -> list[rx.Component]:
    return [
        *[
            rx.box(
                position="absolute",
                top="0",
                bottom="0",
                left=f"{x}%",
                width="1px",
                background="#46614A",
                pointer_events="none",
            )
            for x in PUNTOS_CUADRICULA
        ],
        *[
            rx.box(
                position="absolute",
                left="0",
                right="0",
                top=f"{y}%",
                height="1px",
                background="#46614A",
                pointer_events="none",
            )
            for y in PUNTOS_CUADRICULA
        ],
    ]


def formulario_dibujo() -> rx.Component:
    celdas = [
        rx.button(
            punto_disponible(),
            on_click=DashboardState.agregar_vertice(x, y),
            aria_label=f"Añadir vértice en {x}%, {y}%",
            position="absolute",
            left=f"{x}%",
            top=f"{y}%",
            transform="translate(-50%, -50%)",
            width="28px",
            height="28px",
            padding="0",
            border="0",
            border_radius="50%",
            background="transparent",
            z_index="1",
            _hover={"background": colors.SURFACE_HOVER},
            class_name="ag-punto-cuadricula",
        )
        for y in PUNTOS_CUADRICULA
        for x in PUNTOS_CUADRICULA
    ]

    return rx.vstack(
        rx.text(
            "Toca un punto vacío para elegirlo; los puntos dorados grandes ya están "
            "seleccionados. Usa el zoom y desplázate por la cuadrícula ampliada.",
            color=colors.TEXT,
            size="2",
        ),
        controles_zoom(),
        lienzo_zoom(
            rx.box(
                *lineas_cuadricula(),
                *celdas,
                rx.cond(
                    DashboardState.vertices_nueva_parcela.length() >= 3,
                    rx.box(
                        position="absolute",
                        top="0",
                        right="0",
                        bottom="0",
                        left="0",
                        background=colors.SURFACE_HOVER,
                        opacity="0.6",
                        clip_path=DashboardState.contorno_previsualizacion,
                        pointer_events="none",
                    ),
                    rx.fragment(),
                ),
                rx.foreach(DashboardState.vertices_nueva_parcela, punto_contorno),
            ),
            "Cuadrícula para dibujar el contorno de la parcela",
        ),
        rx.text(
            "Vértices marcados: ",
            DashboardState.vertices_nueva_parcela.length(),
            color=colors.MUTED_TEXT,
            size="2",
        ),
        rx.badge(
            rx.icon(tag="pencil", size=13),
            rx.text("Contorno en edición"),
            color_scheme="green",
            variant="soft",
        ),
        rx.hstack(
            rx.button(
                rx.icon(tag="undo-2", size=15),
                "Deshacer último",
                on_click=DashboardState.deshacer_vertice,
                variant="soft",
                disabled=DashboardState.vertices_nueva_parcela.length() == 0,
            ),
            rx.button(
                rx.icon(tag="eraser", size=15),
                "Borrar puntos",
                on_click=DashboardState.limpiar_contorno,
                variant="soft",
                disabled=DashboardState.vertices_nueva_parcela.length() == 0,
            ),
            width="100%",
            wrap="wrap",
        ),
        spacing="2",
        align="start",
        width="100%",
    )


PASOS_ASISTENTE = (
    (PASO_TIPO, "Tipo", "sprout"),
    (PASO_DATOS, "Ubicación", "map-pin"),
    (PASO_SUPERFICIE, "Superficie", "ruler"),
    (PASO_CONTORNO, "Contorno", "pencil-ruler"),
    (PASO_SECTORES, "Sectores", "layout-dashboard"),
)
SUPERFICIES_RAPIDAS = (("100 m²", "100"), ("500 m²", "500"), ("1.000 m²", "1000"), ("1 ha", "10000"))


def indicador_pasos() -> rx.Component:
    """Fila de pasos: hecho (check), actual (resaltado) o pendiente; el texto no depende solo del color."""

    def paso(numero: int, nombre: str, icono: str) -> rx.Component:
        actual = DashboardState.paso_creacion_parcela
        return rx.vstack(
            rx.box(
                rx.cond(
                    actual > numero,
                    rx.icon(tag="check", size=18),
                    rx.icon(tag=icono, size=18),
                ),
                display="flex",
                align_items="center",
                justify_content="center",
                width="38px",
                height="38px",
                border_radius="50%",
                color=rx.cond(actual >= numero, colors.DASHBOARD_BACKGROUND, colors.MUTED_TEXT),
                background=rx.cond(actual >= numero, colors.PARCEL_STATUS, "transparent"),
                border=rx.cond(
                    actual == numero,
                    f"3px solid {colors.ACCENT_GOLD}",
                    f"2px solid {colors.BORDER}",
                ),
            ),
            rx.text(
                nombre,
                size="1",
                weight=rx.cond(actual == numero, "bold", "regular"),
                color=rx.cond(actual == numero, colors.TEXT, colors.MUTED_TEXT),
                display=rx.breakpoints(initial="none", sm="block"),
            ),
            align="center",
            spacing="1",
            aria_current=rx.cond(actual == numero, "step", ""),
        )

    return rx.vstack(
        rx.hstack(
            *[paso(numero, nombre, icono) for numero, nombre, icono in PASOS_ASISTENTE],
            justify="between",
            width="100%",
        ),
        rx.text(
            "Paso ",
            DashboardState.paso_creacion_parcela,
            f" de {TOTAL_PASOS_CREACION}",
            color=colors.PARCEL_STATUS,
            size="2",
            weight="bold",
        ),
        spacing="2",
        width="100%",
    )


def titulo_paso(icono: str, titulo: str, explicacion: str, color: str) -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.icon(tag=icono, size=20, color=color),
            rx.heading(titulo, size="4", color=colors.TEXT),
            align="center",
            spacing="2",
        ),
        rx.text(explicacion, color=colors.MUTED_TEXT, size="2"),
        spacing="1",
        align="start",
        width="100%",
    )


def tarjeta_opcion(
    ilustracion: rx.Component,
    titulo: str,
    descripcion: str,
    on_click,
    aria_label: str,
    elegida: rx.Var | bool = False,
) -> rx.Component:
    """Tarjeta grande que se pulsa para elegir una opción del asistente."""
    return rx.button(
        rx.vstack(
            ilustracion,
            rx.text(titulo, color=colors.TEXT, size="4", weight="bold", text_align="center"),
            rx.text(descripcion, color=colors.MUTED_TEXT, size="2", text_align="center"),
            rx.cond(
                elegida,
                rx.badge(rx.icon(tag="circle-check", size=14), "Elegido", color_scheme="green"),
                rx.hstack(
                    rx.text("Elegir", size="2"),
                    rx.icon(tag="arrow-right", size=16),
                    align="center",
                    spacing="2",
                ),
            ),
            spacing="3",
            align="center",
            width="100%",
        ),
        on_click=on_click,
        aria_label=aria_label,
        aria_pressed=elegida,
        color_scheme="green",
        variant="soft",
        width="100%",
        height="auto",
        min_height="240px",
        padding="4",
        white_space="normal",
        background=colors.SURFACE_ELEVATED,
        border=rx.cond(
            elegida,
            f"2px solid {colors.PARCEL_STATUS}",
            f"1px solid {colors.BORDER}",
        ),
        border_radius="20px",
        _hover={"background": colors.SURFACE_HOVER, "border_color": colors.PARCEL_STATUS},
    )


def ilustracion_tipo(interior: bool) -> rx.Component:
    if interior:
        iconos = ("warehouse", "thermometer", "wind")
        fondo = "linear-gradient(145deg, #2C4A3A, #17301F)"
    else:
        iconos = ("sun", "tree-deciduous", "droplets")
        fondo = "linear-gradient(145deg, #4A4424, #1F3018)"
    principal, *secundarios = iconos
    return rx.hstack(
        rx.icon(tag=principal, size=44, color=colors.PARCEL_STATUS),
        rx.vstack(
            *[rx.icon(tag=icono, size=20, color=colors.ACCENT_GOLD) for icono in secundarios],
            spacing="2",
        ),
        align="center",
        justify="center",
        spacing="4",
        width="100%",
        min_height="96px",
        border_radius="15px",
        background=fondo,
        border=f"1px solid {colors.BORDER}",
    )


def paso_tipo() -> rx.Component:
    return rx.vstack(
        titulo_paso(
            "sprout",
            "¿Dónde está tu cultivo?",
            "Según el tipo, la app te enseñará solo las acciones que tienen sentido.",
            colors.PARCEL_STATUS,
        ),
        rx.grid(
            tarjeta_opcion(
                ilustracion_tipo(True),
                "Interior",
                "Invernadero o bajo cubierta: riego, calefacción, ventilación, "
                "nebulización, luces y sombreo.",
                DashboardState.elegir_tipo_parcela(TIPO_INTERIOR),
                "Parcela interior (invernadero)",
                DashboardState.tipo_parcela_nueva == TIPO_INTERIOR,
            ),
            tarjeta_opcion(
                ilustracion_tipo(False),
                "Exterior",
                "Campo abierto: solo se puede regar y sombrear; la temperatura "
                "no se controla.",
                DashboardState.elegir_tipo_parcela(TIPO_EXTERIOR),
                "Parcela exterior (campo)",
                DashboardState.tipo_parcela_nueva == TIPO_EXTERIOR,
            ),
            columns={"initial": "1", "sm": "2"},
            spacing="3",
            width="100%",
        ),
        spacing="3",
        align="start",
        width="100%",
    )


def campo(etiqueta: str, control: rx.Component) -> rx.Component:
    return rx.vstack(
        rx.text(etiqueta, color=colors.TEXT, size="2", weight="medium"),
        control,
        spacing="1",
        align="start",
        width="100%",
    )


def paso_datos() -> rx.Component:
    return rx.vstack(
        titulo_paso(
            "map-pin",
            "Nombre y ubicación",
            "Con el municipio exacto, el tiempo del panel es el de tu parcela.",
            colors.PARCEL_STATUS,
        ),
        campo(
            "Nombre de la parcela",
            rx.input(
                placeholder="Por ejemplo: Invernadero norte",
                value=DashboardState.nuevo_nombre,
                on_change=DashboardState.actualizar_nombre,
                max_length=80,
                width="100%",
                aria_label="Nombre de la parcela",
            ),
        ),
        rx.grid(
            campo(
                "Provincia",
                rx.select(
                    DashboardState.provincias_disponibles,
                    value=DashboardState.nueva_provincia,
                    on_change=DashboardState.actualizar_provincia,
                    placeholder="Elige la provincia",
                    width="100%",
                    aria_label="Provincia de la parcela",
                ),
            ),
            campo(
                "Municipio",
                rx.box(
                    # Campo con sugerencias: se escribe y se elige de los municipios de la provincia
                    rx.input(
                        placeholder=rx.cond(
                            DashboardState.nueva_provincia == "",
                            "Primero elige la provincia",
                            "Escribe y elige de la lista",
                        ),
                        value=DashboardState.nuevo_municipio,
                        on_change=DashboardState.actualizar_municipio,
                        disabled=DashboardState.nueva_provincia == "",
                        max_length=80,
                        width="100%",
                        aria_label="Municipio de la parcela",
                        custom_attrs={"list": "municipios-provincia", "autoComplete": "off"},
                    ),
                    rx.el.datalist(
                        rx.foreach(
                            DashboardState.municipios_disponibles,
                            lambda municipio: rx.el.option(value=municipio),
                        ),
                        id="municipios-provincia",
                    ),
                    width="100%",
                ),
            ),
            columns={"initial": "1", "sm": "2"},
            spacing="3",
            width="100%",
        ),
        rx.cond(
            DashboardState.nueva_provincia != "",
            rx.text(
                DashboardState.municipios_disponibles.length(),
                " municipios en ",
                DashboardState.nueva_provincia,
                " (lista oficial del INE).",
                color=colors.MUTED_TEXT,
                size="1",
            ),
            rx.fragment(),
        ),
        spacing="3",
        align="start",
        width="100%",
    )


def paso_superficie() -> rx.Component:
    return rx.vstack(
        titulo_paso(
            "ruler",
            "Superficie",
            "Indica el tamaño total de la parcela en metros cuadrados.",
            colors.ACCENT_GOLD,
        ),
        rx.input(
            placeholder="Superficie en m²",
            type="number",
            min="0.01",
            step="any",
            value=DashboardState.nueva_area,
            on_change=DashboardState.actualizar_area,
            width="100%",
            size="3",
            aria_label="Superficie de la parcela en metros cuadrados",
        ),
        rx.text("Tamaños habituales:", color=colors.MUTED_TEXT, size="2"),
        rx.hstack(
            *[
                rx.button(
                    texto,
                    on_click=DashboardState.actualizar_area(valor),
                    variant=rx.cond(DashboardState.nueva_area == valor, "solid", "soft"),
                    color_scheme="green",
                    aria_label=f"Usar {texto}",
                )
                for texto, valor in SUPERFICIES_RAPIDAS
            ],
            spacing="2",
            wrap="wrap",
        ),
        spacing="3",
        align="start",
        width="100%",
    )


def paso_contorno() -> rx.Component:
    return rx.vstack(
        titulo_paso(
            "pencil-ruler",
            "Dibuja el contorno",
            "Marca al menos tres vértices para cerrar el contorno.",
            colors.ACCENT_WATER,
        ),
        formulario_dibujo(),
        spacing="3",
        align="start",
        width="100%",
    )


def paso_sectores() -> rx.Component:
    return rx.vstack(
        titulo_paso(
            "layout-dashboard",
            "Organiza los sectores",
            "Elige si quieres mantener la parcela como una sola zona o dibujar varios sectores.",
            colors.PARCEL_STATUS,
        ),
        rx.grid(
            tarjeta_opcion(
                ilustracion_opcion_sector(False),
                "Un sector para toda la parcela",
                "Una zona continua para empezar a medir.",
                DashboardState.crear_parcela(OPCION_SECTOR_UNICO),
                "Añadir parcela con un solo sector",
            ),
            tarjeta_opcion(
                ilustracion_opcion_sector(True),
                "Dividir y dibujar sectores",
                "Diseña zonas distintas para cada cultivo.",
                DashboardState.crear_parcela(OPCION_DIVIDIR_SECTORES),
                "Añadir parcela y dibujar sectores",
            ),
            columns={"initial": "1", "sm": "2"},
            spacing="3",
            width="100%",
        ),
        spacing="3",
        align="start",
        width="100%",
    )


def formulario_parcela() -> rx.Component:
    return tarjeta(
        rx.vstack(
            indicador_pasos(),
            rx.match(
                DashboardState.paso_creacion_parcela,
                (PASO_TIPO, paso_tipo()),
                (PASO_DATOS, paso_datos()),
                (PASO_SUPERFICIE, paso_superficie()),
                (PASO_CONTORNO, paso_contorno()),
                paso_sectores(),
            ),
            rx.cond(
                DashboardState.error_formulario != "",
                rx.callout(
                    DashboardState.error_formulario,
                    icon="triangle_alert",
                    color_scheme="red",
                    width="100%",
                ),
                rx.fragment(),
            ),
            rx.cond(
                DashboardState.mensaje_formulario != "",
                rx.callout(
                    DashboardState.mensaje_formulario,
                    icon="circle_check",
                    color_scheme="green",
                    width="100%",
                ),
                rx.fragment(),
            ),
            rx.hstack(
                rx.button(
                    rx.icon(tag="arrow-left", size=16),
                    "Anterior",
                    on_click=DashboardState.retroceder_paso_creacion_parcela,
                    variant="soft",
                    disabled=DashboardState.paso_creacion_parcela == PASO_TIPO,
                ),
                rx.spacer(),
                rx.cond(
                    DashboardState.paso_creacion_parcela < TOTAL_PASOS_CREACION,
                    rx.button(
                        "Continuar",
                        rx.icon(tag="arrow-right", size=16),
                        on_click=DashboardState.avanzar_paso_creacion_parcela,
                        color_scheme="green",
                    ),
                    rx.fragment(),
                ),
                width="100%",
                align="center",
            ),
            spacing="4",
            align="start",
            width="100%",
        ),
        width="100%",
    )


def pantalla_creacion_parcela() -> rx.Component:
    return rx.vstack(
        rx.button(
            rx.icon(tag="arrow-left", size=16),
            "Volver al panel",
            on_click=DashboardState.volver_a_lista_parcelas,
            variant="soft",
            align_self="start",
        ),
        rx.vstack(
            rx.badge(
                rx.icon(tag="sprout", size=14),
                rx.text("NUEVA PARCELA"),
                color_scheme="green",
                variant="soft",
            ),
            rx.heading("Dale forma a tu parcela", size="8", color=colors.TEXT),
            rx.text(
                "Unos pocos pasos para empezar a visualizar tu cultivo.",
                color=colors.MUTED_TEXT,
                size="3",
            ),
            spacing="2",
            align="start",
        ),
        formulario_parcela(),
        spacing="4",
        align="start",
        width="100%",
    )


def tarjeta_media(media: dict[str, rx.Var]) -> rx.Component:
    return sensor_card(
        media["name"],
        rx.cond(media["value"] != "", media["value"], "—"),
        media["unit"],
        rx.cond(
            media["sector_count"] != "0",
            "Media de " + media["sector_count"] + " sectores con lectura",
            "Sin lecturas disponibles",
        ),
        media["icon"],
        media["color"],
        badge="Media",
    )


def dato_meteorologico(etiqueta: str, valor: rx.Var, unidad: str) -> rx.Component:
    return rx.card(
        rx.vstack(
            rx.text(etiqueta, color=colors.TEXT, size="2"),
            rx.text(valor, " ", unidad, color=colors.TEXT, size="4", weight="bold"),
            spacing="1",
            align="start",
        ),
        width="100%",
        background=colors.SURFACE_ELEVATED,
        border=f"1px solid {colors.BORDER}",
        border_radius="16px",
    )


def widget_meteorologico() -> rx.Component:
    actual = DashboardState.meteorologia_actual
    return tarjeta(
        rx.vstack(
            rx.hstack(
                rx.hstack(
                    rx.box(
                        rx.icon(tag="cloud-sun", size=22, color=colors.ACCENT_GOLD),
                        padding="2",
                        border_radius="14px",
                        background=colors.ICON_BACKGROUND,
                    ),
                    rx.vstack(
                        rx.heading("Meteorología actual", size="5", color=colors.TEXT),
                        rx.text(
                            DashboardState.parcela_seleccionada["municipality"],
                            ", ",
                            DashboardState.parcela_seleccionada["province"],
                            color=colors.MUTED_TEXT,
                            size="2",
                        ),
                        spacing="0",
                        align="start",
                    ),
                    spacing="3",
                    align="center",
                ),
                rx.spacer(),
                rx.button(
                    rx.icon(tag="refresh-cw", size=15),
                    "Actualizar",
                    on_click=DashboardState.cargar_meteorologia(
                        DashboardState.parcela_id_seleccionada
                    ),
                    disabled=DashboardState.meteorologia_cargando,
                    variant="soft",
                ),
                width="100%",
                align="center",
                wrap="wrap",
            ),
            rx.cond(
                DashboardState.meteorologia_cargando,
                rx.text(
                    "Consultando las condiciones actuales…",
                    color=colors.TEXT,
                    size="3",
                    aria_live="polite",
                ),
                rx.cond(
                    DashboardState.error_meteorologia != "",
                    rx.callout(
                        DashboardState.error_meteorologia,
                        icon="triangle_alert",
                        color_scheme="red",
                        width="100%",
                    ),
                    rx.cond(
                        actual["actualizado"] != "",
                        rx.vstack(
                            rx.hstack(
                                rx.text(actual["icono"], size="7"),
                                rx.vstack(
                                    rx.heading(
                                        actual["temperatura"],
                                        " °C",
                                        size="7",
                                        color=colors.TEXT,
                                    ),
                                    rx.text(
                                        actual["condicion"],
                                        color=colors.TEXT,
                                        size="3",
                                    ),
                                    spacing="1",
                                    align="start",
                                ),
                                spacing="3",
                                align="center",
                            ),
                            rx.grid(
                                dato_meteorologico(
                                    "Sensación térmica",
                                    actual["sensacion"],
                                    "°C",
                                ),
                                dato_meteorologico(
                                    "Humedad",
                                    actual["humedad"],
                                    "%",
                                ),
                                dato_meteorologico(
                                    "Precipitación",
                                    actual["precipitacion"],
                                    "mm",
                                ),
                                dato_meteorologico(
                                    "Viento",
                                    actual["viento"],
                                    "km/h",
                                ),
                                columns={"initial": "2", "sm": "4"},
                                spacing="2",
                                width="100%",
                            ),
                            rx.text(
                                "Actualizado: ",
                                actual["actualizado"],
                                color=colors.TEXT,
                                size="1",
                            ),
                            rx.cond(
                                actual["nota"] != "",
                                rx.hstack(
                                    rx.icon(tag="info", size=14, color=colors.ACCENT_GOLD),
                                    rx.text(actual["nota"], color=colors.TEXT, size="1"),
                                    spacing="1",
                                    align="center",
                                ),
                                rx.fragment(),
                            ),
                            spacing="3",
                            align="start",
                            width="100%",
                        ),
                        rx.text(
                            "Todavía no hay datos meteorológicos.",
                            color=colors.TEXT,
                            size="3",
                        ),
                    ),
                ),
            ),
            rx.text(
                "Datos de ",
                rx.link(
                    "Open-Meteo",
                    href="https://open-meteo.com/",
                    is_external=True,
                ),
                " · ",
                rx.link(
                    "CC BY 4.0",
                    href="https://creativecommons.org/licenses/by/4.0/",
                    is_external=True,
                ),
                color=colors.TEXT,
                size="1",
            ),
            spacing="3",
            align="start",
            width="100%",
        ),
        width="100%",
    )


def sector_dibujado(sector: dict[str, rx.Var]) -> rx.Component:
    return rx.box(
        rx.box(
            position="absolute",
            left=rx.cond(sector["outline"] != "", "0%", sector["left"] + "%"),
            top=rx.cond(sector["outline"] != "", "0%", sector["top"] + "%"),
            width=rx.cond(sector["outline"] != "", "100%", sector["width"] + "%"),
            height=rx.cond(
                sector["outline"] != "", "100%", sector["height"] + "%"
            ),
            background=colors.SURFACE_HOVER,
            opacity="0.85",
            clip_path=rx.cond(
                sector["outline"] != "", sector["outline"], "inset(0)"
            ),
        ),
        rx.text(
            sector["name"],
            position="absolute",
            top=sector["label_y"] + "%",
            left=sector["label_x"] + "%",
            transform="translate(-50%, -50%)",
            text_align="center",
            # En un sector pequeño el nombre se encoge para no salirse (ver _tamano_etiqueta)
            font_size=rx.match(sector["label_size"], ("mini", "9px"), ("compacta", "11px"), "12px"),
            white_space="nowrap",
            font_weight="bold",
            color=colors.TEXT,
        ),
        position="absolute",
        top="0",
        right="0",
        bottom="0",
        left="0",
        pointer_events="none",
    )


def formulario_dibujo_sectores() -> rx.Component:
    botones = [
        rx.button(
            punto_disponible(),
            on_click=DashboardState.agregar_vertice_sector(x, y),
            aria_label=f"Añadir vértice de sector en {x}%, {y}%",
            position="absolute",
            left=f"{x}%",
            top=f"{y}%",
            transform="translate(-50%, -50%)",
            width="28px",
            height="28px",
            padding="0",
            border="0",
            border_radius="50%",
            background="transparent",
            z_index="1",
            _hover={"background": colors.SURFACE_HOVER},
            class_name="ag-punto-cuadricula",
        )
        for y in PUNTOS_CUADRICULA
        for x in PUNTOS_CUADRICULA
    ]

    return rx.vstack(
        rx.cond(
            DashboardState.sector_id_redimensionar != "",
            rx.text(
                "Dibuja el nuevo contorno del sector seleccionado. Al aplicarlo, "
                "se conservarán su cultivo, sensores y lecturas.",
                color=colors.TEXT,
                size="2",
            ),
            rx.text(
                "Los sectores existentes se conservan. Puedes marcar puntos fuera de la "
                "parcela o encima de otro sector: solo se guarda la parte libre de dentro "
                "(la de color más fuerte).",
                color=colors.TEXT,
                size="2",
            ),
        ),
        controles_zoom(),
        lienzo_zoom(
            rx.box(
                rx.box(
                    position="absolute",
                    top="0",
                    right="0",
                    bottom="0",
                    left="0",
                    clip_path=DashboardState.contorno_parcela_css,
                    background=colors.DASHBOARD_BACKGROUND,
                    pointer_events="none",
                ),
                *lineas_cuadricula(),
                *botones,
                rx.foreach(
                    DashboardState.sectores_visibles_en_dibujo,
                    sector_dibujado,
                ),
                rx.foreach(
                    DashboardState.sectores_dibujados_temporales,
                    sector_dibujado,
                ),
                rx.cond(
                    DashboardState.vertices_sector_en_edicion.length() >= 3,
                    rx.fragment(
                        # Todo el dibujo, tenue; encima, fuerte, la parte que se guardará
                        rx.box(
                            position="absolute",
                            inset="0",
                            background=colors.ACCENT_GOLD,
                            opacity="0.18",
                            clip_path=DashboardState.contorno_sector_previsualizacion,
                            pointer_events="none",
                        ),
                        rx.box(
                            position="absolute",
                            inset="0",
                            background=colors.ACCENT_GOLD,
                            opacity="0.6",
                            clip_path=DashboardState.contorno_sector_recortado,
                            pointer_events="none",
                        ),
                    ),
                    rx.fragment(),
                ),
                rx.foreach(DashboardState.vertices_sector_en_edicion, punto_contorno),
                contorno_parcela_svg(),
            ),
            "Cuadrícula para añadir o redimensionar sectores",
        ),
        rx.cond(
            DashboardState.sector_id_redimensionar != "",
            rx.text(
                "Vértices del nuevo contorno: ",
                DashboardState.vertices_sector_en_edicion.length(),
                color=colors.TEXT,
                size="2",
            ),
            rx.text(
                "Vértices del sector nuevo: ",
                DashboardState.vertices_sector_en_edicion.length(),
                " · Sectores nuevos dibujados: ",
                DashboardState.sectores_dibujados_temporales.length(),
                color=colors.TEXT,
                size="2",
            ),
        ),
        rx.cond(
            DashboardState.error_dibujo_sector != "",
            rx.callout(
                DashboardState.error_dibujo_sector,
                icon="triangle_alert",
                color_scheme="red",
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.cond(
            DashboardState.mensaje_dibujo_sector != "",
            rx.callout(
                DashboardState.mensaje_dibujo_sector,
                icon="circle_check",
                color_scheme="green",
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.hstack(
            rx.button(
                rx.cond(
                    DashboardState.sector_id_redimensionar != "",
                    rx.icon(tag="check", size=16),
                    rx.icon(tag="plus", size=16),
                ),
                rx.cond(
                    DashboardState.sector_id_redimensionar != "",
                    "Aplicar nuevo contorno",
                    "Añadir sector",
                ),
                on_click=DashboardState.crear_sector_dibujado,
                color_scheme="green",
                disabled=DashboardState.vertices_sector_en_edicion.length() < 3,
            ),
            rx.button(
                rx.icon(tag="undo-2", size=15),
                "Deshacer último",
                on_click=DashboardState.deshacer_vertice_sector,
                variant="soft",
                disabled=DashboardState.vertices_sector_en_edicion.length() == 0,
            ),
            rx.button(
                rx.icon(tag="eraser", size=15),
                "Borrar puntos",
                on_click=DashboardState.limpiar_contorno_sector,
                variant="soft",
                disabled=DashboardState.vertices_sector_en_edicion.length() == 0,
            ),
            width="100%",
            wrap="wrap",
        ),
        rx.hstack(
            rx.cond(
                DashboardState.sector_id_redimensionar == "",
                rx.button(
                    rx.icon(tag="check-check", size=16),
                    "Terminar distribución",
                    on_click=DashboardState.terminar_dibujo_sectores,
                    color_scheme="green",
                    disabled=DashboardState.sectores_dibujados_temporales.length()
                    == 0,
                ),
                rx.fragment(),
            ),
            width="100%",
            wrap="wrap",
        ),
        spacing="3",
        align="start",
        width="100%",
    )


def detalle_parcela() -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.button(
                rx.icon(tag="arrow-left", size=16),
                "Parcelas",
                on_click=DashboardState.volver_al_panel,
                variant="soft",
            ),
            rx.spacer(),
            align="center",
            width="100%",
            wrap="wrap",
        ),
        tarjeta(
            rx.hstack(
                rx.box(
                    rx.icon(tag="map-pinned", size=30, color=colors.PARCEL_STATUS),
                    padding="3",
                    border_radius="18px",
                    background=colors.ICON_BACKGROUND,
                    border=f"1px solid {colors.BORDER}",
                    class_name="ag-icono-sensor",
                ),
                rx.vstack(
                    rx.heading(
                        DashboardState.parcela_seleccionada["name"],
                        size="7",
                        color=colors.TEXT,
                    ),
                    rx.text(
                        DashboardState.parcela_seleccionada["area_m2"],
                        " m²",
                        color=colors.TEXT,
                        size="2",
                    ),
                    rx.text(
                        rx.cond(
                            DashboardState.parcela_seleccionada["kind"] == "indoor",
                            "Interior · invernadero",
                            "Exterior · campo",
                        ),
                        color=colors.TEXT,
                        size="2",
                    ),
                    rx.text(
                        DashboardState.parcela_seleccionada["municipality"],
                        ", ",
                        DashboardState.parcela_seleccionada["province"],
                        color=colors.TEXT,
                        size="2",
                    ),
                    spacing="1",
                    align="start",
                ),
                spacing="3",
                align="center",
            ),
            width="100%",
        ),
        widget_meteorologico(),
        rx.vstack(
            titulo_seccion(
                "chart-no-axes-combined",
                "Media de la parcela",
                colors.ACCENT_WATER,
                "Media aritmética de los sectores que tienen una lectura para cada magnitud.",
            ),
            rx.grid(
                rx.foreach(DashboardState.medias_parcela, tarjeta_media),
                columns={"initial": "1", "sm": "2", "lg": "4"},
                spacing="3",
                class_name="ag-rejilla",
                width="100%",
            ),
            spacing="3",
            align="start",
            width="100%",
        ),
        rx.vstack(
            titulo_seccion(
                "layout-dashboard",
                "Sectores",
                colors.PARCEL_STATUS,
                "Pulsa un sector para abrir sus mediciones.",
            ),
            rx.vstack(
                rx.cond(
                    AuthState.puede_editar,
                    rx.button(
                        rx.icon(tag="shapes", size=16),
                        "Añadir sectores",
                        on_click=DashboardState.iniciar_dibujo_sectores,
                        color_scheme="green",
                        variant="soft",
                    ),
                    rx.fragment(),
                ),
                parcela_map(),
                rx.text(
                    "Los sectores se dibujan dentro del contorno de la parcela. "
                    "Se permiten huecos, pero no solapamientos.",
                    color=colors.MUTED_TEXT,
                    size="2",
                ),
                spacing="3",
                align="start",
                width="100%",
            ),
            spacing="3",
            align="start",
            width="100%",
        ),
        spacing="6",
        width="100%",
    )


PASOS_DIBUJO_SECTORES = (
    (1, "mouse-pointer-click", "Marca los puntos", "Pulsa al menos 3 puntos. Pueden salirse de la parcela."),
    (2, "square-plus", "Añade el sector", "Se guarda la parte libre de dentro (color fuerte)."),
    (3, "check-check", "Otro o terminar", "Dibuja más sectores o pulsa «Terminar distribución»."),
)


def guia_dibujo_sectores() -> rx.Component:
    """Tres pasos con icono; el actual se resalta y los hechos llevan check (no solo color)."""

    def paso(numero: int, icono: str, titulo: str, texto: str) -> rx.Component:
        actual = DashboardState.paso_dibujo_sectores
        return rx.hstack(
            rx.box(
                rx.cond(actual > numero, rx.icon(tag="check", size=18), rx.icon(tag=icono, size=18)),
                display="flex",
                align_items="center",
                justify_content="center",
                min_width="38px",
                height="38px",
                border_radius="50%",
                color=rx.cond(actual >= numero, colors.DASHBOARD_BACKGROUND, colors.MUTED_TEXT),
                background=rx.cond(actual >= numero, colors.PARCEL_STATUS, "transparent"),
                border=rx.cond(actual == numero, f"3px solid {colors.ACCENT_GOLD}", f"2px solid {colors.BORDER}"),
            ),
            rx.vstack(
                rx.text(f"{numero}. {titulo}", color=colors.TEXT, size="2", weight="bold"),
                rx.text(texto, color=colors.MUTED_TEXT, size="1"),
                spacing="0",
                align="start",
            ),
            spacing="3",
            align="center",
            padding="10px",
            border_radius="14px",
            border=rx.cond(actual == numero, f"1px solid {colors.PARCEL_STATUS}", f"1px solid {colors.BORDER}"),
            background=rx.cond(actual == numero, colors.SURFACE_HOVER, "transparent"),
            aria_current=rx.cond(actual == numero, "step", ""),
            width="100%",
        )

    return rx.grid(
        *[paso(*datos) for datos in PASOS_DIBUJO_SECTORES],
        columns={"initial": "1", "md": "3"},
        spacing="2",
        width="100%",
    )


def leyenda_dibujo() -> rx.Component:
    def muestra(color: str, opacidad: str, texto: str) -> rx.Component:
        return rx.hstack(
            rx.box(width="18px", height="12px", border_radius="4px", background=color, opacity=opacidad),
            rx.text(texto, color=colors.MUTED_TEXT, size="1"),
            spacing="1",
            align="center",
        )

    return rx.hstack(
        muestra(colors.ACCENT_GOLD, "0.6", "Se guarda"),
        muestra(colors.ACCENT_GOLD, "0.2", "Fuera de la parcela o encima de otro sector"),
        muestra(colors.PARCEL_STATUS, "0.5", "Sectores ya dibujados"),
        spacing="4",
        wrap="wrap",
    )


def chip_sector_nuevo(sector: dict[str, rx.Var]) -> rx.Component:
    return rx.badge(rx.icon(tag="square-dashed", size=12), sector["name"], color_scheme="green", size="2")


def pantalla_dibujo_sectores() -> rx.Component:
    primera_vez = (DashboardState.sector_id_redimensionar == "") & (DashboardState.sectores_parcela.length() == 0)
    return rx.vstack(
        rx.button(
            rx.icon(tag="arrow-left", size=16),
            "Volver a la parcela",
            on_click=DashboardState.cancelar_dibujo_sectores,
            variant="soft",
            align_self="start",
        ),
        rx.cond(
            primera_vez,
            rx.badge(rx.icon(tag="layout-dashboard", size=14), "ÚLTIMO PASO", color_scheme="green", variant="soft"),
            rx.fragment(),
        ),
        rx.heading(
            rx.cond(
                DashboardState.sector_id_redimensionar != "",
                "Redimensionar sector",
                rx.cond(primera_vez, "Divide tu parcela en sectores", "Distribuir sectores"),
            ),
            size="7",
            color=colors.TEXT,
        ),
        rx.cond(
            primera_vez,
            rx.text(
                "Cada sector puede tener su cultivo, sus sensores y su automatización.",
                color=colors.MUTED_TEXT,
                size="3",
            ),
            rx.fragment(),
        ),
        tarjeta(
            rx.vstack(
                rx.hstack(
                    rx.icon(tag="map", size=20, color=colors.PARCEL_STATUS),
                    rx.heading(
                        DashboardState.parcela_seleccionada["name"],
                        size="4",
                        color=colors.TEXT,
                    ),
                    align="center",
                    spacing="2",
                ),
                rx.cond(
                    DashboardState.sector_id_redimensionar == "",
                    guia_dibujo_sectores(),
                    rx.text(
                        "Marca los vértices del nuevo contorno y pulsa «Aplicar nuevo contorno».",
                        color=colors.TEXT,
                        size="2",
                    ),
                ),
                leyenda_dibujo(),
                rx.cond(
                    DashboardState.sectores_dibujados_temporales.length() > 0,
                    rx.hstack(
                        rx.text("Nuevos:", color=colors.MUTED_TEXT, size="2"),
                        rx.foreach(DashboardState.sectores_dibujados_temporales, chip_sector_nuevo),
                        spacing="2",
                        wrap="wrap",
                        align="center",
                    ),
                    rx.fragment(),
                ),
                formulario_dibujo_sectores(),
                spacing="3",
                align="start",
                width="100%",
            ),
            width="100%",
        ),
        spacing="4",
        align="start",
        width="100%",
    )


def barra_medida(lectura: dict[str, rx.Var]) -> rx.Component:
    """Barra que se llena o vacía con suavidad cuando llegan medidas nuevas (ver agrotech.css)."""
    return rx.vstack(
        rx.box(
            rx.box(
                class_name=rx.cond(lectura["trend"] != "", "ag-barra-relleno ag-barra-viva", "ag-barra-relleno"),
                width=lectura["percent"] + "%",
                background=lectura["color"],
            ),
            class_name="ag-barra",
            role="progressbar",
            aria_label=lectura["name"],
            aria_valuenow=lectura["percent"],
            aria_valuemin="0",
            aria_valuemax="100",
        ),
        rx.match(
            lectura["trend"],
            ("up", rx.badge(rx.icon(tag="arrow-up", size=12), "Subiendo", color_scheme="green", class_name="ag-latido")),
            ("down", rx.badge(rx.icon(tag="arrow-down", size=12), "Bajando", color_scheme="blue", class_name="ag-latido")),
            rx.fragment(),
        ),
        spacing="2",
        width="100%",
    )


def boton_control(control: dict[str, rx.Var], medida: rx.Var) -> rx.Component:
    return rx.cond(
        control["measure"] == medida,
        rx.button(
            # Candado si hay una orden contraria en marcha: así no depende solo del color
            rx.cond(
                control["blocked"] == "yes",
                rx.icon(tag="lock", size=15),
                rx.icon(tag=control["icon"], size=15, class_name=rx.cond(control["active"] == "yes", "ag-girando", "")),
            ),
            rx.cond(control["active"] == "yes", control["doing"] + "…", control["label"]),
            on_click=DashboardState.enviar_orden(control["action"]),
            disabled=(control["active"] == "yes") | (control["blocked"] == "yes"),
            size="1",
            variant=rx.cond(control["active"] == "yes", "solid", "soft"),
            color_scheme="green",
            aria_label=rx.cond(
                control["blocked"] == "yes",
                control["label"] + " (no disponible: hay una orden contraria)",
                control["label"],
            ),
        ),
        rx.fragment(),
    )


def tarjeta_lectura(lectura: dict[str, rx.Var]) -> rx.Component:
    return sensor_card(
        lectura["name"],
        rx.cond(lectura["value"] != "", lectura["value"], "Sin lectura"),
        lectura["unit"],
        lectura["limits"],
        lectura["icon"],
        lectura["color"],
        "Simulado",
        rx.cond(lectura["value"] != "", barra_medida(lectura), rx.fragment()),
        rx.cond(
            AuthState.puede_editar,
            rx.hstack(
                rx.foreach(DashboardState.controles_sector, lambda control: boton_control(control, lectura["type"])),
                spacing="2",
                wrap="wrap",
            ),
            rx.fragment(),
        ),
    )


def fila_orden(orden: dict[str, rx.Var]) -> rx.Component:
    return rx.hstack(
        rx.icon(
            tag=orden["icon"],
            size=18,
            color=colors.ACCENT_WATER,
            class_name=rx.cond(orden["status"] == "running", "ag-girando", ""),
        ),
        rx.vstack(
            rx.text(orden["name"], " · ", orden["minutes"], " min", color=colors.TEXT, size="2", weight="medium"),
            rx.text(orden["when"], color=colors.MUTED_TEXT, size="1"),
            spacing="0",
            align="start",
        ),
        rx.spacer(),
        rx.badge(orden["origin"], color_scheme=rx.cond(orden["origin"] == "Automática", "purple", "gray")),
        rx.badge(
            rx.match(
                orden["status"],
                ("pending", rx.icon(tag="hourglass", size=12)),
                ("running", rx.icon(tag="loader", size=12, class_name="ag-girando")),
                ("done", rx.icon(tag="circle-check", size=12)),
                ("cancelled", rx.icon(tag="ban", size=12)),
                ("expired", rx.icon(tag="timer-off", size=12)),
                rx.icon(tag="circle-x", size=12),
            ),
            orden["status_text"],
            color_scheme=rx.match(
                orden["status"],
                ("pending", "amber"),
                ("running", "blue"),
                ("done", "green"),
                ("cancelled", "gray"),
                ("expired", "orange"),
                "red",
            ),
        ),
        rx.cond(
            AuthState.puede_editar & ((orden["status"] == "pending") | (orden["status"] == "running")),
            rx.button(
                rx.icon(tag="x", size=12),
                "Cancelar",
                on_click=DashboardState.cancelar_orden(orden["id"]),
                size="1",
                variant="soft",
                color_scheme="red",
                aria_label="Cancelar la orden " + orden["name"],
            ),
            rx.fragment(),
        ),
        width="100%",
        align="center",
        spacing="2",
        wrap="wrap",
    )


def regla_automatizacion(regla: dict[str, rx.Var]) -> rx.Component:
    return rx.hstack(
        rx.text(regla["when"], color=colors.TEXT, size="2"),
        rx.icon(tag="arrow-right", size=14, color=colors.MUTED_TEXT),
        rx.icon(tag=regla["icon"], size=14, color=colors.ACCENT_WATER),
        rx.text(regla["do"], color=colors.TEXT, size="2", weight="medium"),
        align="center",
        spacing="2",
    )


def estado_sensor() -> rx.Component:
    """Si el sensor del sector está hablando con la app; sin él, las órdenes no se pueden cumplir."""
    return rx.cond(
        DashboardState.sensor_conectado_sector,
        rx.badge(rx.icon(tag="wifi", size=14), "Sensor conectado", color_scheme="green", size="2"),
        rx.vstack(
            rx.badge(rx.icon(tag="wifi-off", size=14), "Sensor sin conexión", color_scheme="gray", size="2"),
            rx.text(
                "Para enviar órdenes, enciende el sensor del sector (o abre el sensor manual y pulsa "
                "«Comprobar») y conéctalo abajo, en «Conectar sensor».",
                color=colors.MUTED_TEXT,
                size="2",
            ),
            spacing="1",
            align="start",
        ),
    )


def tarjeta_control() -> rx.Component:
    """Automatización del sector y últimas órdenes (manuales y automáticas)."""
    return tarjeta(
        rx.vstack(
            titulo_seccion("bot", "Control a distancia", colors.ACCENT_WATER, tamano="4"),
            estado_sensor(),
            rx.text(
                rx.cond(
                    DashboardState.parcela_seleccionada["kind"] == "indoor",
                    "Invernadero: se puede regar, calentar, ventilar, nebulizar, encender luces y sombrear. "
                    "El pH no se controla a distancia.",
                    "Exterior: solo se puede regar y sombrear; la temperatura del campo no se controla.",
                ),
                color=colors.MUTED_TEXT,
                size="2",
            ),
            rx.cond(
                AuthState.puede_editar,
                rx.vstack(
                    rx.hstack(
                        rx.switch(
                            checked=DashboardState.automatizacion_activa,
                            on_change=DashboardState.cambiar_automatizacion,
                            color_scheme="green",
                            aria_label="Automatización del sector",
                        ),
                        rx.text(
                            "Automatización ",
                            rx.cond(DashboardState.automatizacion_activa, "activada", "desactivada"),
                            color=colors.TEXT,
                            size="3",
                            weight="bold",
                        ),
                        align="center",
                        spacing="3",
                    ),
                    rx.text(
                        "Cuando llegue un aviso, la app enviará sola la orden que lo corrige. "
                        "El aviso se guarda igual en el historial.",
                        color=colors.MUTED_TEXT,
                        size="2",
                    ),
                    rx.cond(
                        DashboardState.reglas_automatizacion_sector.length() > 0,
                        rx.vstack(
                            rx.foreach(DashboardState.reglas_automatizacion_sector, regla_automatizacion),
                            spacing="1",
                            padding="10px",
                            border_radius="12px",
                            border=f"1px solid {colors.BORDER}",
                            width="100%",
                            opacity=rx.cond(DashboardState.automatizacion_activa, "1", "0.6"),
                        ),
                        rx.text("Añade sensores para que haya algo que automatizar.", color=colors.MUTED_TEXT, size="2"),
                    ),
                    rx.text(
                        "La tierra encharcada no se puede corregir: solo se deja de regar y se espera. "
                        "Las órdenes contrarias (calentar y ventilar, nebulizar y ventilar, luces y sombreo) "
                        "no van a la vez: el botón sale con candado hasta que acabe o canceles la otra.",
                        color=colors.MUTED_TEXT,
                        size="1",
                    ),
                    spacing="2",
                    align="start",
                    width="100%",
                ),
                rx.fragment(),
            ),
            rx.cond(
                DashboardState.error_orden != "",
                rx.callout(DashboardState.error_orden, icon="triangle_alert", color_scheme="red", width="100%"),
                rx.fragment(),
            ),
            rx.heading("Órdenes recientes", size="3", color=colors.TEXT),
            rx.cond(
                DashboardState.ordenes_sector.length() > 0,
                rx.vstack(rx.foreach(DashboardState.ordenes_sector, fila_orden), spacing="3", width="100%"),
                rx.text(
                    "Todavía no hay órdenes. Usa los botones de cada medida (Regar, Ventilar...).",
                    color=colors.MUTED_TEXT,
                    size="2",
                ),
            ),
            rx.cond(
                DashboardState.ordenes_sector.length() > 0,
                rx.text(
                    "Una orden «Esperando al sensor» se cumple cuando el sensor del sector la recoge "
                    "(p. ej. el sensor manual de prueba). Si en 2 minutos no la recoge, pasa a "
                    "«Sin respuesta»; antes, puedes cancelarla.",
                    color=colors.MUTED_TEXT,
                    size="1",
                ),
                rx.fragment(),
            ),
            spacing="3",
            align="start",
            width="100%",
        ),
        width="100%",
    )


def formulario_cultivo_propio() -> rx.Component:
    """Para un cultivo que no está en la lista: el agricultor escribe su nombre."""
    return rx.form(
        rx.vstack(
            rx.text(
                "Escribe el cultivo. Como no tenemos sus datos, pon tú sus límites de aviso.",
                color=colors.MUTED_TEXT,
                size="1",
            ),
            rx.hstack(
                rx.input(
                    name="cultivo",
                    placeholder="Ej.: Pitaya",
                    max_length=40,
                    required=True,
                    auto_focus=True,
                    aria_label="Nombre del cultivo",
                    flex="1",
                ),
                rx.button("Guardar", type="submit"),
                rx.button(
                    "Cancelar",
                    type="button",
                    variant="soft",
                    color_scheme="gray",
                    on_click=DashboardState.cancelar_cultivo_propio,
                ),
                spacing="2",
                width="100%",
                wrap="wrap",
            ),
            spacing="2",
            width="100%",
        ),
        on_submit=DashboardState.guardar_cultivo_propio,
        reset_on_submit=True,
        width="100%",
    )


def tarjeta_limites_aviso() -> rx.Component:
    """El agricultor elige cuándo avisar de cada medida (sobre todo la humedad, que depende de su tierra)."""
    return tarjeta(
        rx.vstack(
            titulo_seccion("bell-ring", "Límites de aviso", colors.ACCENT_WATER, tamano="4"),
            rx.text(
                "La humedad buena depende de tu tierra: pon aquí cuándo quieres que te avise. "
                "Si dejas un límite vacío se usa el del cultivo (temperatura y pH, de la FAO).",
                color=colors.TEXT,
                size="2",
            ),
            rx.select(
                DashboardState.opciones_limite,
                value=DashboardState.medida_limite,
                on_change=DashboardState.elegir_medida_limite,
                placeholder="Elige la medida",
                width="100%",
            ),
            rx.hstack(
                rx.input(
                    placeholder="Avisar por debajo de…",
                    value=DashboardState.limite_bajo,
                    on_change=DashboardState.actualizar_limite_bajo,
                    aria_label="Avisar por debajo de",
                    input_mode="decimal",
                    flex="1",
                    min_width="10rem",
                ),
                rx.input(
                    placeholder="Avisar por encima de…",
                    value=DashboardState.limite_alto,
                    on_change=DashboardState.actualizar_limite_alto,
                    aria_label="Avisar por encima de",
                    input_mode="decimal",
                    flex="1",
                    min_width="10rem",
                ),
                rx.button(
                    rx.icon(tag="save", size=16),
                    "Guardar",
                    on_click=DashboardState.guardar_limites,
                    color_scheme="green",
                ),
                width="100%",
                wrap="wrap",
            ),
            rx.cond(
                DashboardState.mensaje_limite != "",
                rx.text(DashboardState.mensaje_limite, color=colors.TEXT, size="2"),
                rx.fragment(),
            ),
            spacing="3",
            align="start",
            width="100%",
        ),
        width="100%",
    )


def tarjeta_conectar_aparato() -> rx.Component:
    """Pegar la clave que muestra el sensor (o scripts/sensor_manual.py) para conectarlo al sector."""
    return tarjeta(
        rx.vstack(
            titulo_seccion("link", "Conectar sensor", colors.ACCENT_WATER, tamano="4"),
            rx.text(
                "Pega la clave que muestra tu sensor o el programa del sensor manual. "
                "Enviará las medidas de este sector y recogerá sus órdenes.",
                color=colors.TEXT,
                size="2",
            ),
            rx.hstack(
                rx.input(
                    placeholder="Clave del sensor",
                    value=DashboardState.clave_aparato,
                    on_change=DashboardState.actualizar_clave_aparato,
                    type="password",
                    aria_label="Clave del sensor",
                    flex="1",
                    min_width="12rem",
                ),
                rx.button(
                    rx.icon(tag="link", size=16),
                    "Conectar",
                    on_click=DashboardState.conectar_aparato,
                    color_scheme="green",
                ),
                width="100%",
                wrap="wrap",
            ),
            rx.cond(
                DashboardState.mensaje_aparato != "",
                rx.text(DashboardState.mensaje_aparato, color=colors.TEXT, size="2"),
                rx.fragment(),
            ),
            spacing="3",
            align="start",
            width="100%",
        ),
        width="100%",
    )


def detalle_sector() -> rx.Component:
    return rx.vstack(
        rx.button(
            rx.icon(tag="arrow-left", size=16),
            "Volver a la parcela",
            on_click=DashboardState.volver_a_parcela,
            variant="soft",
            align_self="start",
        ),
        tarjeta(
            rx.vstack(
                rx.hstack(
                    rx.text(
                        DashboardState.sector_seleccionado["crop_icon"],
                        size="8",
                    ),
                    rx.vstack(
                        rx.heading(
                            DashboardState.sector_seleccionado["name"],
                            size="7",
                            color=colors.TEXT,
                        ),
                        rx.text(
                            DashboardState.parcela_seleccionada["name"],
                            color=colors.TEXT,
                            size="2",
                        ),
                        rx.text(
                            "Superficie estimada: ",
                            DashboardState.superficie_sector_m2,
                            " m²",
                            color=colors.TEXT,
                            size="2",
                        ),
                        spacing="1",
                        align="start",
                    ),
                    spacing="3",
                    align="center",
                ),
                rx.cond(
                    DashboardState.sector_seleccionado["alert_severity"] == "danger",
                    rx.callout(
                        DashboardState.sector_seleccionado["alert_message"],
                        icon="octagon_alert",
                        color_scheme="red",
                        width="100%",
                    ),
                    rx.cond(
                        DashboardState.sector_seleccionado["alert_severity"]
                        == "warning",
                        rx.callout(
                            DashboardState.sector_seleccionado["alert_message"],
                            icon="triangle_alert",
                            color_scheme="orange",
                            width="100%",
                        ),
                        rx.fragment(),
                    ),
                ),
                rx.text("Cultivo del sector", color=colors.TEXT, size="2"),
                rx.cond(
                    AuthState.puede_editar,
                    rx.select(
                        DashboardState.opciones_cultivo,
                        value=DashboardState.sector_seleccionado["crop"],
                        on_change=DashboardState.cambiar_cultivo,
                        width="100%",
                        aria_label="Cultivo del sector",
                    ),
                    rx.text(
                        DashboardState.sector_seleccionado["crop"],
                        color=colors.TEXT,
                        size="2",
                    ),
                ),
                rx.cond(
                    AuthState.puede_editar & DashboardState.escribiendo_cultivo_propio,
                    formulario_cultivo_propio(),
                    rx.fragment(),
                ),
                rx.cond(
                    (DashboardState.sector_seleccionado["crop_id"] == "")
                    & (DashboardState.sector_seleccionado["crop"] != "Sin cultivo"),
                    rx.text(
                        "Cultivo propio, sin datos de la FAO: los avisos usan los límites que "
                        "pongas en «Límites de aviso».",
                        color=colors.MUTED_TEXT,
                        size="1",
                    ),
                    rx.fragment(),
                ),
                rx.cond(
                    AuthState.puede_editar,
                    rx.button(
                        rx.icon(tag="maximize-2", size=16),
                        "Redimensionar sector",
                        on_click=DashboardState.iniciar_redimension_sector,
                        variant="soft",
                    ),
                    rx.fragment(),
                ),
                rx.cond(
                    AuthState.puede_editar,
                    rx.button(
                        rx.icon(tag="trash-2", size=16),
                        "Eliminar sector",
                        on_click=DashboardState.solicitar_eliminacion_sector(
                            DashboardState.sector_seleccionado["id"]
                        ),
                        color_scheme="red",
                        variant="soft",
                    ),
                    rx.fragment(),
                ),
                rx.cond(
                    AuthState.puede_editar
                    & (
                        DashboardState.sector_id_pendiente_eliminar
                        == DashboardState.sector_seleccionado["id"]
                    ),
                    rx.callout(
                        rx.vstack(
                            rx.text(
                                "¿Eliminar este sector y sus sensores y lecturas "
                                "asociados? Esta acción no se puede deshacer.",
                                color=colors.TEXT,
                                size="2",
                            ),
                            rx.hstack(
                                rx.button(
                                    "Cancelar",
                                    on_click=DashboardState.cancelar_eliminacion_sector,
                                    variant="soft",
                                    width="100%",
                                ),
                                rx.button(
                                    "Confirmar eliminación",
                                    on_click=DashboardState.confirmar_eliminacion_sector,
                                    color_scheme="red",
                                    width="100%",
                                ),
                                width="100%",
                                wrap="wrap",
                            ),
                            spacing="2",
                            align="start",
                            width="100%",
                        ),
                        icon="triangle_alert",
                        color_scheme="orange",
                        width="100%",
                    ),
                    rx.fragment(),
                ),
                spacing="3",
                align="start",
                width="100%",
            ),
            width="100%",
        ),
        rx.vstack(
            titulo_seccion("activity", "Mediciones del sector", colors.ACCENT_WATER),
            rx.cond(
                DashboardState.lecturas_sector.length() > 0,
                rx.grid(
                    rx.foreach(DashboardState.lecturas_sector, tarjeta_lectura),
                    columns={"initial": "1", "sm": "2", "lg": "4"},
                    spacing="4",
                    class_name="ag-rejilla",
                    width="100%",
                ),
                rx.callout(
                    "Este sector todavía no tiene sensores.",
                    icon="radio",
                    color_scheme="green",
                    width="100%",
                ),
            ),
            spacing="3",
            align="start",
            width="100%",
        ),
        rx.cond(
            AuthState.puede_editar,
            tarjeta(
                rx.vstack(
                titulo_seccion("radio", "Añadir sensor", colors.ACCENT_WATER, tamano="4"),
                rx.hstack(
                    rx.select(
                        [sensor[1] for sensor in SENSORES],
                        value=DashboardState.tipo_sensor_nuevo,
                        on_change=DashboardState.actualizar_tipo_sensor,
                        width="100%",
                    ),
                    rx.button(
                        rx.icon(tag="plus", size=16),
                        "Añadir",
                        on_click=DashboardState.agregar_sensor(
                            DashboardState.tipo_sensor_nuevo
                        ),
                        color_scheme="green",
                    ),
                    width="100%",
                    wrap="wrap",
                ),
                rx.cond(
                    DashboardState.mensaje_sensor != "",
                    rx.text(
                        DashboardState.mensaje_sensor,
                        color=colors.TEXT,
                        size="2",
                    ),
                    rx.fragment(),
                ),
                spacing="3",
                align="start",
                width="100%",
                ),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.cond(DashboardState.lecturas_sector.length() > 0, tarjeta_control(), rx.fragment()),
        rx.cond(
            AuthState.puede_editar & (DashboardState.lecturas_sector.length() > 0),
            tarjeta_limites_aviso(),
            rx.fragment(),
        ),
        rx.cond(AuthState.puede_editar, tarjeta_conectar_aparato(), rx.fragment()),
        spacing="5",
        width="100%",
    )


def bienvenida_panel() -> rx.Component:
    return tarjeta(
        rx.grid(
            rx.vstack(
                rx.badge(
                    rx.icon(tag="sparkles", size=14),
                    rx.text("AGROTECH · CAMPO INTELIGENTE"),
                    color_scheme="green",
                    variant="soft",
                ),
                rx.heading(
                    "Cultiva con datos. Decide con confianza.",
                    size="8",
                    class_name="ag-titulo-degradado",
                    font_size={"initial": "34px", "md": "50px"},
                    line_height="1.05",
                    max_width="650px",
                ),
                rx.text(
                    "Parcelas, sectores y mediciones reunidos en un panel visual.",
                    color=colors.MUTED_TEXT,
                    size="3",
                    max_width="560px",
                ),
                spacing="4",
                align="start",
                width="100%",
            ),
            rx.vstack(
                rx.grid(
                    rx.vstack(
                        rx.text(
                            "PARCELAS",
                            color=colors.MUTED_TEXT,
                            size="1",
                            weight="bold",
                            letter_spacing="0.1em",
                            text_align="center",
                        ),
                        rx.heading(
                            DashboardState.parcelas.length(),
                            size="9",
                            color=colors.ACCENT_GOLD,
                            font_size={"initial": "48px", "md": "64px"},
                            class_name="ag-cifra",
                            line_height="0.9",
                        ),
                        rx.text(
                            "en tu panel",
                            color=colors.MUTED_TEXT,
                            size="1",
                            text_align="center",
                        ),
                        spacing="2",
                        align="center",
                        justify="center",
                        width="100%",
                        min_height="142px",
                        padding="3",
                        class_name="ag-kpi",
                        border=f"1px solid {colors.BORDER}",
                        border_radius="18px",
                        background="rgba(8, 20, 12, 0.48)",
                    ),
                    rx.vstack(
                        rx.hstack(
                            rx.icon(
                                tag="triangle-alert",
                                size=15,
                                color="#FF9B80",
                            ),
                            rx.text(
                                "AVISOS ACTIVOS",
                                color=colors.TEXT,
                                size="1",
                                weight="bold",
                                letter_spacing="0.06em",
                            ),
                            spacing="1",
                            align="center",
                        ),
                        rx.heading(
                            DashboardState.notificaciones.length(),
                            size="9",
                            color="#FFAA85",
                            font_size={"initial": "48px", "md": "64px"},
                            class_name="ag-cifra",
                            line_height="0.9",
                        ),
                        rx.text(
                            rx.cond(
                                DashboardState.notificaciones.length() > 0,
                                "Requieren atención",
                                "Todo en orden",
                            ),
                            color=colors.TEXT,
                            size="1",
                            text_align="center",
                        ),
                        spacing="2",
                        align="center",
                        justify="center",
                        width="100%",
                        min_height="142px",
                        padding="3",
                        class_name="ag-kpi",
                        border="1px solid rgba(255, 138, 120, 0.55)",
                        border_radius="18px",
                        background=(
                            "linear-gradient(145deg, rgba(91, 39, 31, 0.82), "
                            "rgba(49, 27, 24, 0.82))"
                        ),
                    ),
                    columns="2",
                    spacing="2",
                    width="100%",
                ),
                rx.text(
                    "Avisos vinculados a sus sectores de origen.",
                    color=colors.MUTED_TEXT,
                    size="2",
                    text_align="center",
                    max_width="300px",
                ),
                spacing="3",
                align="center",
                width="100%",
            ),
            columns={"initial": "1", "md": "2"},
            spacing={"initial": "5", "md": "6"},
            align="center",
            width="100%",
        ),
        width="100%",
        padding={"initial": "5", "md": "7"},
        clase="ag-portada",
    )


def cargando_panel() -> rx.Component:
    """Mientras llegan los datos: la forma del panel, brillando."""
    return rx.vstack(
        rx.hstack(
            rx.spinner(size="2"),
            rx.text("Cargando los datos de tu cuenta…", color=colors.MUTED_TEXT, size="2"),
            align="center",
            spacing="2",
            aria_live="polite",
        ),
        rx.box(height="220px", width="100%", class_name="ag-esqueleto"),
        rx.grid(
            *[rx.box(height="260px", class_name="ag-esqueleto") for _ in range(3)],
            columns={"initial": "1", "sm": "2", "lg": "3"},
            spacing="4",
            width="100%",
        ),
        spacing="4",
        width="100%",
    )


def pie_pagina() -> rx.Component:
    return rx.hstack(
        rx.text("Agrotech · II Reto Agrotech Startup 2026 · EFA El Soto", color=colors.MUTED_TEXT, size="1"),
        rx.spacer(),
        rx.text("Software libre (GPL v3) · Python + Reflex", color=colors.MUTED_TEXT, size="1"),
        width="100%",
        wrap="wrap",
        spacing="2",
        padding_top="4",
        # La etiqueta de Reflex va abajo a la derecha: que no tape el texto
        padding_bottom="4rem",
        border_top=f"1px solid {colors.BORDER}",
    )


def dashboard() -> rx.Component:
    """Página de parcelas, sectores y mediciones de la cuenta."""

    return rx.cond(
        AuthState.autenticado,
        rx.box(
            rx.vstack(
                cabecera(),
                rx.cond(
                    DashboardState.datos_cargando,
                    cargando_panel(),
                    rx.cond(
                        DashboardState.error_datos != "",
                        rx.callout(
                            rx.vstack(
                                rx.text(DashboardState.error_datos),
                                rx.button(
                                    "Reintentar",
                                    on_click=DashboardState.recargar_datos,
                                    variant="soft",
                                ),
                                spacing="2",
                                align="start",
                            ),
                            icon="triangle_alert",
                            color_scheme="red",
                            width="100%",
                        ),
                        rx.cond(
                            DashboardState.parcela_id_seleccionada == "",
                            rx.cond(
                                DashboardState.creando_parcela,
                                pantalla_creacion_parcela(),
                                rx.vstack(
                                    bienvenida_panel(),
                                    rx.hstack(
                                        rx.vstack(
                                            rx.heading(
                                                "Tus parcelas",
                                                size="6",
                                                color=colors.TEXT,
                                            ),
                                            rx.text(
                                                "Abre un espacio de cultivo para ver su plano y sus lecturas.",
                                                color=colors.MUTED_TEXT,
                                                size="2",
                                            ),
                                            spacing="1",
                                            align="start",
                                        ),
                                        rx.spacer(),
                                        rx.cond(
                                            AuthState.puede_editar,
                                            rx.button(
                                                rx.icon(tag="plus", size=18),
                                                "Añadir parcela",
                                                on_click=DashboardState.abrir_creacion_parcela,
                                                color_scheme="green",
                                                size="3",
                                            ),
                                            rx.fragment(),
                                        ),
                                        width="100%",
                                        align="center",
                                        wrap="wrap",
                                    ),
                                    rx.cond(
                                        DashboardState.parcelas.length() > 0,
                                        rx.grid(
                                            rx.foreach(
                                                DashboardState.parcelas_con_iconos_cultivo,
                                                tarjeta_parcela,
                                            ),
                                            columns={"initial": "1", "sm": "2", "lg": "3"},
                                            spacing="4",
                                            class_name="ag-rejilla",
                                            width="100%",
                                        ),
                                        rx.callout(
                                            rx.cond(
                                                AuthState.puede_editar,
                                                "Todavía no hay parcelas. Pulsa «Añadir parcela» para crear una.",
                                                "Todavía no tienes parcelas compartidas.",
                                            ),
                                            icon="sprout",
                                            color_scheme="green",
                                            width="100%",
                                        ),
                                    ),
                                    spacing="4",
                                    align="start",
                                    width="100%",
                                ),
                            ),
                            rx.cond(
                                DashboardState.modo_dibujo_sectores,
                                pantalla_dibujo_sectores(),
                                rx.cond(
                                    DashboardState.sector_abierto,
                                    detalle_sector(),
                                    detalle_parcela(),
                                ),
                            ),
                        ),
                    ),
                ),
                pie_pagina(),
                spacing="6",
                width="100%",
                max_width="1200px",
                align="start",
                margin_x="auto",
            ),
            min_height="100vh",
            width="100%",
            style={"padding": "20px"},
            class_name="ag-fondo",
        ),
        rx.fragment(),
    )
