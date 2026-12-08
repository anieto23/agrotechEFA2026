import asyncio
import logging
import math
import re
import time
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import reflex as rx
import shapely
from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from sqlalchemy.exc import SQLAlchemyError

from ..components import colors
from ..db import consultas
from ..db.acciones import ACTIVAS, CONTRARIAS, DURACION_POR_DEFECTO_MIN, acciones_posibles, sensor_conectado
from ..db.models import CORRECCIONES
from ..services import municipios
from ..services.meteorologia import ErrorMeteorologia, obtener_meteorologia_actual
from .auth_state import AuthState

logger = logging.getLogger(__name__)

FORMAS = {
    "rectangulo": "Rectángulo",
    "cuadrado": "Cuadrado",
    "circulo": "Círculo",
    "poligono": "Polígono",
    "dibujada": "Dibujada",
}
OPCION_SECTOR_UNICO = "Un solo sector para toda la parcela"
OPCION_DIVIDIR_SECTORES = "Dividir y dibujar sectores"
TIPO_INTERIOR = "Interior (invernadero)"
TIPO_EXTERIOR = "Exterior (campo)"

# Pasos del asistente de parcela nueva, en orden
PASO_TIPO, PASO_DATOS, PASO_SUPERFICIE, PASO_CONTORNO, PASO_SECTORES = range(1, 6)
TOTAL_PASOS_CREACION = PASO_SECTORES

PUNTOS_CUADRICULA = (7, 14, 21, 29, 36, 43, 50, 57, 64, 72, 79, 86, 93)
ZOOM_MINIMO = 100
ZOOM_MAXIMO = 300
ZOOM_PASO = 25
SEGUNDOS_VIGILANCIA = 2
SEGUNDOS_VIGILANCIA_AUTOMATIZACION = 5  # sin órdenes en marcha, por si llega un aviso
# Una vigilancia que no da señales en este tiempo se da por muerta (p. ej. se colgó la conexión)
SEGUNDOS_VIGILANCIA_MUERTA = 3 * SEGUNDOS_VIGILANCIA_AUTOMATIZACION
# Cambia cada vez que arranca la app: una vigilancia de antes de reiniciar ya no existe
PROCESO_APP = uuid.uuid4().hex
FORMAS_POLIGONO = {
    "poligono": [(18, 0), (83, 8), (100, 42), (76, 100), (15, 92), (0, 35)],
    "cuadrado": [(16, 0), (84, 0), (84, 100), (16, 100)],
    "rectangulo": [(0, 0), (100, 0), (100, 100), (0, 100)],
}

CULTIVOS = {
    "Sin cultivo": "🌱❌",
    "Tomate": "🍅",
    "Aguacate": "🥑",
    "Mango": "🥭",
    "Chirimoya": "🍈",
    "Maíz": "🌽",
    "Trigo": "🌾",
    "Arroz": "🍚",
    "Cebada": "🌾",
    "Sorgo": "🌾",
    "Mijo perla": "🌾",
    "Avena": "🥣",
    "Centeno": "🌾",
    "Triticale": "🌾",
    "Quinoa": "🌱",
    "Trigo sarraceno": "🌾",
    "Amaranto": "🌱",
    "Patata / Papa": "🥔",
    "Mandioca / Yuca": "🍠",
    "Batata / Boniato": "🍠",
    "Ñame": "🍠",
    "Taro / Malanga": "🍠",
    "Remolacha azucarera": "🫜",
    "Zanahoria": "🥕",
    "Cebolla": "🧅",
    "Ajo": "🧄",
    "Rábano": "🫜",
    "Jengibre": "🫚",
    "Soja": "🫘",
    "Frijol / Judía común": "🫘",
    "Guisante / Arveja": "🫛",
    "Garbanzo": "🫘",
    "Lenteja": "🫘",
    "Haba": "🫛",
    "Caupí / Frijol carilla": "🫘",
    "Guandú / Gandul": "🫘",
    "Frijol mungo": "🫘",
    "Altramuz / Chocho": "🫘",
    "Caña de azúcar": "🎋",
    "Palma aceitera": "🌴",
    "Girasol": "🌻",
    "Colza / Canola": "🌼",
    "Cacahuete / Maní": "🥜",
    "Algodón": "☁️",
    "Olivo": "🫒",
    "Cocotero": "🥥",
    "Sésamo / Ajonjolí": "🌱",
    "Cártamo": "🌼",
    "Lino": "🌿",
    "Ricino": "🌿",
    "Tabaco": "🌿",
    "Caucho natural": "🌳",
    "Pimiento / Chile": "🌶️",
    "Berenjena": "🍆",
    "Pepino": "🥒",
    "Calabacín / Zucchini": "🥒",
    "Calabaza / Zapallo": "🎃",
    "Sandía": "🍉",
    "Melón": "🍈",
    "Lechuga": "🥬",
    "Repollo / Col": "🥬",
    "Brócoli": "🥦",
    "Coliflor": "🥦",
    "Espinaca": "🥬",
    "Apio": "🌿",
    "Espárrago": "🌱",
    "Alcachofa": "🌿",
    "Okra / Quimbombó": "🫛",
    "Puerro": "🥬",
    "Champiñón": "🍄",
    "Plátano / Banano": "🍌",
    "Piña / Ananá": "🍍",
    "Papaya": "🍈",
    "Aguacate / Palta": "🥑",
    "Naranjo": "🍊",
    "Mandarino": "🍊",
    "Limonero": "🍋",
    "Pomelo / Toronja": "🍊",
    "Dátil (Palmera)": "🌴",
    "Guayaba": "🍐",
    "Maracuyá": "🍈",
    "Lichi": "🍒",
    "Kiwi": "🥝",
    "Vid / Uva": "🍇",
    "Manzano": "🍎",
    "Peral": "🍐",
    "Melocotonero / Durazno": "🍑",
    "Ciruelo": "🍑",
    "Cerezo": "🍒",
    "Albaricoquero": "🍑",
    "Fresa / Frutilla": "🍓",
    "Arándano": "🍇",
    "Frambuesa": "🍓",
    "Almendro": "🌰",
    "Nogal": "🌰",
    "Pistachero": "🌰",
    "Avellano": "🌰",
    "Café Arábica": "☕",
    "Café Robusta": "☕",
    "Cacao": "🍫",
    "Té": "🍵",
    "Pimienta negra": "🧂",
    "Alfalfa": "🌱",
}
ICONOS_CULTIVO_POR_PARCELA = 6

SENSORES = (
    ("temperature", "Temperatura", "°C", "thermometer", colors.SENSOR["temperatura"]),
    ("soil_moisture", "Humedad del suelo", "%", "droplets", colors.SENSOR["humedad_suelo"]),
    ("air_humidity", "Humedad ambiental", "%", "cloud", colors.SENSOR["humedad_ambiental"]),
    ("light", "Luminosidad", "lx", "sun", colors.SENSOR["luminosidad"]),
    ("ph", "pH del suelo", "pH", "flask-conical", colors.SENSOR["ph"]),
)


def calcular_zoom(porcentaje: int, cambio: int) -> int:
    """Ajusta el zoom del lienzo a sus límites permitidos."""

    return max(ZOOM_MINIMO, min(ZOOM_MAXIMO, porcentaje + cambio))


def validar_paso_creacion_parcela(
    paso: int,
    nombre: str,
    municipio: str,
    provincia: str,
    superficie: str,
    vertices: list[dict[str, int]] | None = None,
    opcion_sectores: str = "",
    tipo_parcela: str = TIPO_EXTERIOR,
) -> str:
    """Devuelve el error del paso actual o una cadena vacía si es válido."""
    if paso == PASO_TIPO:
        if tipo_parcela not in (TIPO_INTERIOR, TIPO_EXTERIOR):
            return "Elige interior (invernadero) o exterior (campo)."
        return ""
    if paso == PASO_DATOS:
        if not nombre.strip():
            return "Escribe un nombre para la parcela."
        if len(nombre.strip()) > 80:
            return "El nombre no puede superar 80 caracteres."
        if provincia not in municipios.provincias():
            return "Elige la provincia de la parcela."
        if not municipios.ubicacion_valida(municipio.strip(), provincia):
            return f"Elige un municipio de la lista de {provincia}."
        return ""
    if paso == PASO_SUPERFICIE:
        try:
            area = float(superficie)
        except (TypeError, ValueError):
            return "Escribe una superficie válida en m²."
        if not math.isfinite(area) or area <= 0:
            return "La superficie debe ser mayor que 0 m²."
        return ""
    if paso == PASO_CONTORNO:
        try:
            construir_contorno(vertices or [])
        except ValueError as error:
            return str(error)
        return ""
    if paso == PASO_SECTORES:
        if opcion_sectores in (OPCION_SECTOR_UNICO, OPCION_DIVIDIR_SECTORES):
            return ""
        return "Elige si quieres dejar un sector único o dibujar varios."
    return "El paso de creación no es válido."


def construir_contorno(vertices: list[dict[str, int]]) -> str:
    """Valida un contorno y lo convierte a un polígono CSS porcentual."""

    if len(vertices) < 3:
        raise ValueError("Añade al menos tres vértices para cerrar el contorno.")

    puntos = [(vertice["x"], vertice["y"]) for vertice in vertices]
    if any(not 0 <= x <= 100 or not 0 <= y <= 100 for x, y in puntos):
        raise ValueError("Los vértices deben estar dentro de la cuadrícula.")
    if len(set(puntos)) != len(puntos):
        raise ValueError("El contorno no puede repetir vértices.")

    area_doble = sum(
        x1 * y2 - x2 * y1
        for (x1, y1), (x2, y2) in zip(puntos, puntos[1:] + puntos[:1])
    )
    if area_doble == 0:
        raise ValueError("Los vértices deben formar una superficie.")

    # Solo se cruzan los lados no contiguos; los vecinos comparten un vértice válido.
    for indice, inicio in enumerate(puntos):
        siguiente = (indice + 1) % len(puntos)
        for otro_indice in range(indice + 1, len(puntos)):
            otro_siguiente = (otro_indice + 1) % len(puntos)
            if siguiente == otro_indice or otro_siguiente == indice:
                continue
            if _segmentos_intersectan(
                inicio,
                puntos[siguiente],
                puntos[otro_indice],
                puntos[otro_siguiente],
            ):
                raise ValueError("El contorno no puede cruzarse a sí mismo.")

    coordenadas = ", ".join(f"{x}% {y}%" for x, y in puntos)
    return f"polygon({coordenadas})"


def _orientacion(
    a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]
) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _sobre_segmento(
    a: tuple[float, float],
    b: tuple[float, float],
    punto: tuple[float, float],
) -> bool:
    return (
        min(a[0], b[0]) <= punto[0] <= max(a[0], b[0])
        and min(a[1], b[1]) <= punto[1] <= max(a[1], b[1])
    )


def _segmentos_intersectan(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> bool:
    o1, o2 = _orientacion(a, b, c), _orientacion(a, b, d)
    o3, o4 = _orientacion(c, d, a), _orientacion(c, d, b)
    if o1 * o2 < 0 and o3 * o4 < 0:
        return True
    return (
        (o1 == 0 and _sobre_segmento(a, b, c))
        or (o2 == 0 and _sobre_segmento(a, b, d))
        or (o3 == 0 and _sobre_segmento(c, d, a))
        or (o4 == 0 and _sobre_segmento(c, d, b))
    )


def _parametros_interseccion(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> list[float]:
    direccion = (b[0] - a[0], b[1] - a[1])
    borde = (d[0] - c[0], d[1] - c[1])
    separacion = (c[0] - a[0], c[1] - a[1])
    determinante = direccion[0] * borde[1] - direccion[1] * borde[0]
    tolerancia = 1e-9

    if abs(determinante) > tolerancia:
        t = (
            separacion[0] * borde[1] - separacion[1] * borde[0]
        ) / determinante
        u = (
            separacion[0] * direccion[1] - separacion[1] * direccion[0]
        ) / determinante
        if -tolerancia <= t <= 1 + tolerancia and -tolerancia <= u <= 1 + tolerancia:
            return [min(1.0, max(0.0, t))]
        return []

    if abs(
        separacion[0] * direccion[1] - separacion[1] * direccion[0]
    ) > tolerancia:
        return []

    longitud_cuadrada = direccion[0] ** 2 + direccion[1] ** 2
    parametros = []
    for punto in (c, d):
        t = (
            (punto[0] - a[0]) * direccion[0]
            + (punto[1] - a[1]) * direccion[1]
        ) / longitud_cuadrada
        if -tolerancia <= t <= 1 + tolerancia:
            parametros.append(min(1.0, max(0.0, t)))
    return parametros


def _punto_en_poligono(
    punto: tuple[float, float],
    poligono: list[tuple[float, float]],
    incluir_borde: bool = True,
) -> bool:
    dentro = False
    for inicio, fin in zip(poligono, poligono[1:] + poligono[:1]):
        if (
            _orientacion(inicio, fin, punto) == 0
            and _sobre_segmento(inicio, fin, punto)
        ):
            return incluir_borde
        if (inicio[1] > punto[1]) != (fin[1] > punto[1]):
            corte_x = inicio[0] + (fin[0] - inicio[0]) * (
                (punto[1] - inicio[1]) / (fin[1] - inicio[1])
            )
            if punto[0] < corte_x:
                dentro = not dentro
    return dentro


def _distancia_al_borde(
    punto: tuple[float, float],
    poligono: list[tuple[float, float]],
) -> float:
    """Distancia del punto al lado más cercano del polígono (en % del plano)."""
    distancias = []
    for inicio, fin in zip(poligono, poligono[1:] + poligono[:1]):
        dx = fin[0] - inicio[0]
        dy = fin[1] - inicio[1]
        longitud_cuadrada = dx * dx + dy * dy
        if longitud_cuadrada == 0:
            distancias.append(math.dist(punto, inicio))
            continue
        proporcion = (
            (punto[0] - inicio[0]) * dx + (punto[1] - inicio[1]) * dy
        ) / longitud_cuadrada
        proporcion = min(1.0, max(0.0, proporcion))
        proyeccion = (
            inicio[0] + proporcion * dx,
            inicio[1] + proporcion * dy,
        )
        distancias.append(math.dist(punto, proyeccion))
    return min(distancias)


def _punto_interior_poligono(
    poligono: list[tuple[float, float]],
) -> tuple[float, float]:
    lados = list(zip(poligono, poligono[1:] + poligono[:1]))
    area_doble = sum(
        inicio[0] * fin[1] - fin[0] * inicio[1]
        for inicio, fin in lados
    )
    centro = (
        sum(
            (inicio[0] + fin[0])
            * (inicio[0] * fin[1] - fin[0] * inicio[1])
            for inicio, fin in lados
        )
        / (3 * area_doble),
        sum(
            (inicio[1] + fin[1])
            * (inicio[0] * fin[1] - fin[0] * inicio[1])
            for inicio, fin in lados
        )
        / (3 * area_doble),
    )

    mejor_punto = None
    mejor_margen = -1.0
    mejor_distancia_centro = math.inf
    for y in range(1, 100, 2):
        for x in range(1, 100, 2):
            punto = (float(x), float(y))
            if not _punto_en_poligono(punto, poligono, incluir_borde=False):
                continue
            margen = _distancia_al_borde(punto, poligono)
            distancia_centro = math.dist(punto, centro)
            if margen > mejor_margen + 1e-6 or (
                abs(margen - mejor_margen) <= 1e-6
                and distancia_centro < mejor_distancia_centro
            ):
                mejor_punto = punto
                mejor_margen = margen
                mejor_distancia_centro = distancia_centro

    if mejor_punto is None:
        raise ValueError("No se pudo encontrar el interior del sector.")

    paso = 1.0
    for _ in range(6):
        x_centro, y_centro = mejor_punto
        for y in (y_centro - paso, y_centro, y_centro + paso):
            for x in (x_centro - paso, x_centro, x_centro + paso):
                punto = (x, y)
                if not _punto_en_poligono(punto, poligono, incluir_borde=False):
                    continue
                margen = _distancia_al_borde(punto, poligono)
                distancia_centro = math.dist(punto, centro)
                if margen > mejor_margen + 1e-6 or (
                    abs(margen - mejor_margen) <= 1e-6
                    and distancia_centro < mejor_distancia_centro
                ):
                    mejor_punto = punto
                    mejor_margen = margen
                    mejor_distancia_centro = distancia_centro
        paso /= 2

    return mejor_punto


def _ubicar_etiqueta_sector(
    sector: dict[str, str],
    vertices: list[tuple[float, float]],
) -> None:
    x, y = _punto_interior_poligono(vertices)
    sector["label_x"] = f"{x:.2f}"
    sector["label_y"] = f"{y:.2f}"
    sector["label_size"] = _tamano_etiqueta(_distancia_al_borde((x, y), vertices))


# Hueco mínimo (distancia al borde, en % del plano) para cada tamaño de etiqueta.
# Con menos hueco, la etiqueta completa se saldría del sector (p. ej. junto a una diagonal).
MARGEN_ETIQUETA_COMPLETA = 12.0
MARGEN_ETIQUETA_COMPACTA = 5.0


def _tamano_etiqueta(margen: float) -> str:
    """«completa» (nombre, icono, cultivo y aviso), «compacta» (icono y nombre) o «mini» (solo icono)."""
    if margen >= MARGEN_ETIQUETA_COMPLETA:
        return "completa"
    if margen >= MARGEN_ETIQUETA_COMPACTA:
        return "compacta"
    return "mini"


def _vertices_css(contorno: str) -> list[tuple[float, float]]:
    coincidencia = re.fullmatch(r"polygon\((.*)\)", contorno.strip())
    if coincidencia is None:
        raise ValueError("El contorno de la parcela no es válido.")
    puntos = []
    for coordenada in coincidencia.group(1).split(","):
        valores = coordenada.strip().split()
        if len(valores) != 2:
            raise ValueError("El contorno de la parcela no es válido.")
        puntos.append((float(valores[0].removesuffix("%")), float(valores[1].removesuffix("%"))))
    return puntos


def vertices_parcela(parcela: dict[str, str]) -> list[tuple[float, float]]:
    if parcela.get("shape") == "dibujada":
        return _vertices_css(parcela.get("outline", ""))
    return FORMAS_POLIGONO.get(parcela.get("shape", "rectangulo"), FORMAS_POLIGONO["rectangulo"])


def _vertices_sector(sector: dict[str, str]) -> list[tuple[float, float]]:
    if sector.get("outline"):
        return _vertices_css(sector["outline"])
    left, top = float(sector["left"]), float(sector["top"])
    right = left + float(sector["width"])
    bottom = top + float(sector["height"])
    return [(left, top), (right, top), (right, bottom), (left, bottom)]


def _area_poligono(vertices: list[tuple[float, float]]) -> float:
    return abs(
        sum(
            inicio[0] * fin[1] - fin[0] * inicio[1]
            for inicio, fin in zip(vertices, vertices[1:] + vertices[:1])
        )
    ) / 2


def _area_interseccion_poligonos(
    poligono_a: list[tuple[float, float]],
    poligono_b: list[tuple[float, float]],
) -> float:
    """Calcula el área común de dos polígonos simples, incluso si son cóncavos."""

    def antihorario(vertices: list[tuple[float, float]]) -> list[tuple[float, float]]:
        area_firmada = sum(
            inicio[0] * fin[1] - fin[0] * inicio[1]
            for inicio, fin in zip(vertices, vertices[1:] + vertices[:1])
        )
        return vertices if area_firmada >= 0 else list(reversed(vertices))

    poligono_a = antihorario(poligono_a)
    poligono_b = antihorario(poligono_b)

    def contribucion_borde(
        vertices: list[tuple[float, float]],
        otros_vertices: list[tuple[float, float]],
        incluir_bordes_compartidos: bool,
    ) -> float:
        contribucion = 0.0
        otros_lados = list(zip(otros_vertices, otros_vertices[1:] + otros_vertices[:1]))
        for inicio, fin in zip(vertices, vertices[1:] + vertices[:1]):
            parametros = [0.0, 1.0]
            for otro_inicio, otro_fin in otros_lados:
                parametros.extend(
                    _parametros_interseccion(
                        inicio,
                        fin,
                        otro_inicio,
                        otro_fin,
                    )
                )
            ordenados = sorted(parametros)
            separados = [
                valor
                for indice, valor in enumerate(ordenados)
                if indice == 0 or valor - ordenados[indice - 1] > 1e-9
            ]
            for desde, hasta in zip(separados, separados[1:]):
                punto_inicio = (
                    inicio[0] + (fin[0] - inicio[0]) * desde,
                    inicio[1] + (fin[1] - inicio[1]) * desde,
                )
                punto_fin = (
                    inicio[0] + (fin[0] - inicio[0]) * hasta,
                    inicio[1] + (fin[1] - inicio[1]) * hasta,
                )
                muestra = (
                    (punto_inicio[0] + punto_fin[0]) / 2,
                    (punto_inicio[1] + punto_fin[1]) / 2,
                )
                lado_compartido = next(
                    (
                        (otro_inicio, otro_fin)
                        for otro_inicio, otro_fin in otros_lados
                        if abs(_orientacion(otro_inicio, otro_fin, muestra)) <= 1e-8
                        and _sobre_segmento(otro_inicio, otro_fin, muestra)
                    ),
                    None,
                )
                if lado_compartido is not None:
                    # El borde común se suma una vez si ambos interiores coinciden.
                    if not incluir_bordes_compartidos:
                        continue
                    direccion = (
                        (punto_fin[0] - punto_inicio[0])
                        * (lado_compartido[1][0] - lado_compartido[0][0])
                        + (punto_fin[1] - punto_inicio[1])
                        * (lado_compartido[1][1] - lado_compartido[0][1])
                    )
                    if direccion <= 0:
                        continue
                elif not _punto_en_poligono(muestra, otros_vertices, False):
                    continue
                contribucion += (
                    punto_inicio[0] * punto_fin[1]
                    - punto_fin[0] * punto_inicio[1]
                )
        return contribucion

    area_firmada = contribucion_borde(
        poligono_a,
        poligono_b,
        incluir_bordes_compartidos=True,
    ) + contribucion_borde(
        poligono_b,
        poligono_a,
        incluir_bordes_compartidos=False,
    )
    return abs(area_firmada) / 2


def calcular_superficie_sector(
    parcela: dict[str, str], sector: dict[str, str]
) -> float:
    """Estima la superficie del sector según su proporción dentro de la parcela."""

    try:
        superficie_parcela = float(parcela["area_m2"])
    except (KeyError, ValueError) as error:
        raise ValueError("La superficie de la parcela no es válida.") from error
    if not math.isfinite(superficie_parcela) or superficie_parcela <= 0:
        raise ValueError("La superficie de la parcela debe ser mayor que 0 m².")

    if parcela.get("shape") == "circulo":
        contorno_parcela = [
            (
                50 + 49 * math.cos(2 * math.pi * indice / 128),
                50 + 48 * math.sin(2 * math.pi * indice / 128),
            )
            for indice in range(128)
        ]
    else:
        contorno_parcela = vertices_parcela(parcela)
    contorno_sector = _vertices_sector(sector)
    area_contorno_parcela = _area_poligono(contorno_parcela)
    area_contorno_sector = _area_poligono(contorno_sector)

    if area_contorno_parcela <= 0 or area_contorno_sector <= 0:
        raise ValueError("El contorno de la parcela o del sector no tiene superficie.")
    area_comun = _area_interseccion_poligonos(contorno_parcela, contorno_sector)
    if area_comun <= 0:
        raise ValueError("El sector no ocupa una superficie dentro de la parcela.")

    return superficie_parcela * area_comun / area_contorno_parcela


def reemplazar_geometria_sector(
    sectores: list[dict[str, str]],
    parcela_id: str,
    sector_id: str,
    vertices: list[dict[str, int]],
    contorno: str,
) -> list[dict[str, str]]:
    """Actualiza el dibujo de un sector conservando sus datos y lecturas."""

    if not any(
        sector["id"] == sector_id and sector["parcel_id"] == parcela_id
        for sector in sectores
    ):
        raise ValueError("El sector que quieres redimensionar ya no existe.")

    actualizado = next(
        sector.copy()
        for sector in sectores
        if sector["id"] == sector_id and sector["parcel_id"] == parcela_id
    )
    actualizado["outline"] = contorno
    actualizado["stroke_points"] = " ".join(
        f"{vertice['x']},{vertice['y']}" for vertice in vertices
    )
    _ubicar_etiqueta_sector(
        actualizado,
        [(vertice["x"], vertice["y"]) for vertice in vertices],
    )
    return [
        actualizado
        if sector["id"] == sector_id and sector["parcel_id"] == parcela_id
        else sector
        for sector in sectores
    ]


# Trozos más pequeños que esto (en %² del plano) no cuentan como sector: son restos del recorte.
AREA_MINIMA_SECTOR = 1.0


def _figura_parcela(parcela: dict[str, str]) -> Polygon:
    if parcela.get("shape") == "circulo":
        # Misma elipse que dibuja el plano: centro (50, 50) y radios 49 % y 48 %.
        return affinity.scale(Point(50, 50).buffer(1, quad_segs=16), 49, 48)
    return Polygon(vertices_parcela(parcela)).buffer(0)


def _numero_limpio(valor: float) -> float | int:
    redondeado = round(valor, 2)
    return int(redondeado) if redondeado == int(redondeado) else redondeado


def recortar_sector_dibujado(
    parcela: dict[str, str],
    vertices: list[dict[str, int]],
    sectores_existentes: list[dict[str, str]],
) -> tuple[list[dict[str, float]], str, str]:
    """Se queda con la parte del dibujo que cae dentro de la parcela y fuera de otros sectores.

    Devuelve los vértices recortados, su contorno CSS y un aviso para el agricultor
    (vacío si el dibujo no se ha tenido que recortar).
    """

    construir_contorno(vertices)  # al menos tres vértices, sin repetir y sin cruces
    dibujo = Polygon([(vertice["x"], vertice["y"]) for vertice in vertices])
    ocupado = unary_union(
        [Polygon(_vertices_sector(sector)).buffer(0) for sector in sectores_existentes]
    )
    libre = shapely.set_precision(
        dibujo.intersection(_figura_parcela(parcela)).difference(ocupado), 0.01
    )
    piezas = [
        pieza
        for pieza in getattr(libre, "geoms", [libre])
        if isinstance(pieza, Polygon) and pieza.area >= AREA_MINIMA_SECTOR
    ]
    if not piezas:
        raise ValueError(
            "El dibujo no tiene zona libre dentro de la parcela: los sectores no pueden solaparse."
        )
    pieza = max(piezas, key=lambda candidata: candidata.area).simplify(0.05)
    if pieza.interiors:
        raise ValueError("Un sector no puede rodear a otro: dibújalo a un lado.")

    recortados = [
        {"x": _numero_limpio(x), "y": _numero_limpio(y)}
        for x, y in list(pieza.exterior.coords)[:-1]
    ]
    contorno = construir_contorno(recortados)
    if len(piezas) > 1:
        aviso = "El dibujo quedaba partido en varios trozos; se ha guardado el más grande."
    elif abs(pieza.area - dibujo.area) > AREA_MINIMA_SECTOR / 10:
        aviso = "Se ha guardado solo la parte del dibujo que queda libre dentro de la parcela."
    else:
        aviso = ""
    return recortados, contorno, aviso


def calcular_medias(sectores: list[dict[str, str]]) -> list[dict[str, str]]:
    """Calcula una media por magnitud usando solo sectores con lectura disponible."""

    medias = []
    for tipo, nombre, unidad, icono, color in SENSORES:
        valores = []
        for sector in sectores:
            valor = sector.get(tipo, "")
            if not valor:
                # Un sector sin lectura no equivale a cero y no debe bajar la media.
                continue
            try:
                numero = float(valor)
            except ValueError as error:
                raise ValueError(f"Lectura no válida para {nombre.lower()}.") from error
            if not math.isfinite(numero):
                raise ValueError(f"Lectura no válida para {nombre.lower()}.")
            valores.append(numero)

        medias.append(
            {
                "type": tipo,
                "name": nombre,
                "value": f"{sum(valores) / len(valores):.1f}" if valores else "",
                "unit": unidad,
                "icon": icono,
                "color": color,
                "sector_count": str(len(valores)),
            }
        )
    return medias


def dividir_sector(
    sector: dict[str, str], orientacion: str
) -> tuple[dict[str, str], dict[str, str]]:
    """Divide un sector por la mitad en coordenadas porcentuales del plano."""

    if orientacion not in ("vertical", "horizontal"):
        raise ValueError("La división debe ser vertical u horizontal.")

    existente = sector.copy()
    nuevo = sector.copy()
    for tipo, *_ in SENSORES:
        nuevo[tipo] = ""
        nuevo[f"has_{tipo}"] = "no"

    if orientacion == "vertical":
        mitad = float(sector["width"]) / 2
        existente["width"] = f"{mitad:.2f}"
        nuevo["left"] = f"{float(sector['left']) + mitad:.2f}"
        nuevo["width"] = f"{mitad:.2f}"
    else:
        mitad = float(sector["height"]) / 2
        existente["height"] = f"{mitad:.2f}"
        nuevo["top"] = f"{float(sector['top']) + mitad:.2f}"
        nuevo["height"] = f"{mitad:.2f}"

    return existente, nuevo


def eliminar_parcela_de_datos(
    parcelas: list[dict[str, str]],
    sectores: list[dict[str, str]],
    parcela_id: str,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Elimina una parcela de la maqueta y los sectores que contiene."""

    if not any(parcela["id"] == parcela_id for parcela in parcelas):
        raise ValueError("La parcela seleccionada ya no existe.")

    return (
        [parcela for parcela in parcelas if parcela["id"] != parcela_id],
        [sector for sector in sectores if sector["parcel_id"] != parcela_id],
    )


def agregar_sectores_a_parcela(
    sectores: list[dict[str, str]],
    parcela_id: str,
    nuevos_sectores: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Añade sectores de una parcela conservando todos los sectores existentes."""

    if any(sector["parcel_id"] != parcela_id for sector in nuevos_sectores):
        raise ValueError("Los sectores dibujados no pertenecen a esta parcela.")

    ids_existentes = {sector["id"] for sector in sectores}
    ids_nuevos = [sector["id"] for sector in nuevos_sectores]
    if len(set(ids_nuevos)) != len(ids_nuevos) or any(
        sector_id in ids_existentes for sector_id in ids_nuevos
    ):
        raise ValueError("Un sector dibujado ya existe.")

    return [*sectores, *nuevos_sectores]


def eliminar_sector_de_datos(
    sectores: list[dict[str, str]],
    parcela_id: str,
    sector_id: str,
) -> list[dict[str, str]]:
    """Elimina un sector de la parcela indicada sin tocar los demás."""

    if not any(
        sector["id"] == sector_id and sector["parcel_id"] == parcela_id
        for sector in sectores
    ):
        raise ValueError("El sector seleccionado ya no existe en esta parcela.")

    return [
        sector
        for sector in sectores
        if not (sector["id"] == sector_id and sector["parcel_id"] == parcela_id)
    ]


def _crear_sector(
    sector_id: str,
    parcela_id: str,
    nombre: str,
    cultivo: str,
    left: str,
    top: str,
    width: str,
    height: str,
    lecturas: dict[str, str] | None = None,
    severidad_alerta: str = "",
) -> dict[str, str]:
    datos = {
        "id": sector_id,
        "parcel_id": parcela_id,
        "name": nombre,
        "crop": cultivo,
        "crop_icon": CULTIVOS.get(cultivo, "🌱"),
        "left": left,
        "top": top,
        "width": width,
        "height": height,
        "outline": "",
        "stroke_points": "0,0 100,0 100,100 0,100",
        "label_x": "50",
        "label_y": "50",
        "label_size": "completa",
        "alert_severity": severidad_alerta,
        "alert_message": "",
    }
    lecturas = lecturas or {}
    for tipo, *_ in SENSORES:
        datos[tipo] = lecturas.get(tipo, "")
        datos[f"has_{tipo}"] = "yes" if tipo in lecturas else "no"
    return datos


def _crear_sector_inicial_parcela(
    sector_id: str,
    parcela_id: str,
    vertices: list[dict[str, int]],
    opcion_sectores: str,
) -> dict[str, str] | None:
    if opcion_sectores == OPCION_DIVIDIR_SECTORES:
        return None
    if opcion_sectores != OPCION_SECTOR_UNICO:
        raise ValueError("Elige cómo organizar los sectores de la parcela.")
    sector = _crear_sector(
        sector_id,
        parcela_id,
        "Sector 1",
        "Sin cultivo",
        "0",
        "0",
        "100",
        "100",
    )
    _ubicar_etiqueta_sector(
        sector,
        [(punto["x"], punto["y"]) for punto in vertices],
    )
    return sector


def _crear_sectores_demo() -> list[dict[str, str]]:
    return [
        _crear_sector("1", "1", "Sector 1", "Tomate", "0", "0", "50", "50", {
            "temperature": "24.6",
            "soil_moisture": "42",
            "air_humidity": "61",
            "light": "18500",
            "ph": "6.4",
        }, "warning"),
        _crear_sector("2", "1", "Sector 2", "Tomate", "50", "0", "50", "50", {
            "temperature": "23.8",
            "soil_moisture": "45",
            "air_humidity": "58",
            "light": "17700",
            "ph": "6.6",
        }),
        _crear_sector("3", "1", "Sector 3", "Aguacate", "0", "50", "50", "50", {
            "temperature": "25.1",
            "soil_moisture": "49",
            "air_humidity": "63",
            "light": "19100",
            "ph": "6.7",
        }),
        _crear_sector("4", "1", "Sector 4", "Aguacate", "50", "50", "50", "50", {
            "temperature": "24.2",
            "soil_moisture": "47",
            "air_humidity": "60",
            "light": "18200",
            "ph": "6.5",
        }),
        _crear_sector("5", "2", "Sector 1", "Tomate", "0", "0", "50", "100", {
            "temperature": "26.0",
            "soil_moisture": "40",
            "air_humidity": "57",
            "light": "16900",
            "ph": "6.3",
        }, "danger"),
        _crear_sector("6", "2", "Sector 2", "Tomate", "50", "0", "50", "100", {
            "temperature": "25.4",
            "soil_moisture": "44",
            "air_humidity": "59",
            "light": "17300",
            "ph": "6.5",
        }),
        _crear_sector("7", "3", "Sector 1", "Mango", "0", "0", "50", "100", {
            "temperature": "27.1",
            "soil_moisture": "46",
            "air_humidity": "54",
            "light": "19800",
            "ph": "6.8",
        }),
        _crear_sector("8", "3", "Sector 2", "Chirimoya", "50", "0", "50", "100", {
            "temperature": "26.3",
            "soil_moisture": "51",
            "air_humidity": "56",
            "light": "18700",
            "ph": "6.6",
        }),
    ]


def _crear_notificaciones_demo(
    parcelas: list[dict[str, str]],
    sectores: list[dict[str, str]],
) -> list[dict[str, str]]:
    parcelas_por_id = {parcela["id"]: parcela for parcela in parcelas}
    mensajes = {
        "warning": "Aviso de ejemplo",
        "danger": "Peligro de ejemplo",
    }
    notificaciones = []

    for sector in sectores:
        nivel = sector.get("alert_severity", "")
        parcela = parcelas_por_id.get(sector["parcel_id"])
        if nivel not in mensajes or parcela is None:
            continue
        notificaciones.append(
            {
                "id": f'{parcela["id"]}-{sector["id"]}',
                "severity": nivel,
                "message": mensajes[nivel],
                "parcel_name": parcela["name"],
                "sector_name": sector["name"],
                "url": (
                    f'/parcelas/{parcela["id"]}/sectores/{sector["id"]}'
                ),
            }
        )

    return sorted(
        notificaciones,
        key=lambda notificacion: notificacion["severity"] != "danger",
    )


def _iconos_cultivo_parcela(
    parcela_id: str,
    sectores: list[dict[str, str]],
) -> list[str]:
    iconos = []
    for sector in sectores:
        if sector.get("parcel_id") != parcela_id:
            continue
        cultivo = sector.get("crop", "")
        icono = CULTIVOS.get(cultivo)
        if cultivo and cultivo != "Sin cultivo" and icono and icono not in iconos:
            iconos.append(icono)

    if not iconos:
        return [""] * ICONOS_CULTIVO_POR_PARCELA
    return [
        iconos[indice % len(iconos)]
        for indice in range(ICONOS_CULTIVO_POR_PARCELA)
    ]


def _agrupar_parcelas_por_ubicacion(
    parcelas: list[dict[str, str]],
) -> dict[tuple[str, str], list[str]]:
    parcelas_por_ubicacion: dict[tuple[str, str], list[str]] = {}
    for parcela in parcelas:
        ubicacion = (
            parcela.get("municipality", "").strip(),
            parcela.get("province", "").strip(),
        )
        parcelas_por_ubicacion.setdefault(ubicacion, []).append(parcela["id"])
    return parcelas_por_ubicacion


def _analizar_ruta_navegacion(ruta: str) -> tuple[str, ...] | None:
    segmentos = [segmento for segmento in ruta.strip("/").split("/") if segmento]
    if not segmentos:
        return ("panel",)
    if len(segmentos) == 2 and segmentos[0] == "nueva-parcela":
        return ("creacion", segmentos[1])
    if len(segmentos) == 2 and segmentos[0] == "parcelas":
        return ("parcela", segmentos[1])
    if (
        len(segmentos) == 4
        and segmentos[0] == "parcelas"
        and segmentos[2] == "sectores"
    ):
        return ("sector", segmentos[1], segmentos[3])
    if len(segmentos) == 2 and segmentos[0] == "dibujar-sectores":
        return ("dibujo", segmentos[1])
    if len(segmentos) == 3 and segmentos[0] == "redimensionar-sector":
        return ("redimensionar", segmentos[1], segmentos[2])
    return None


def _crear_parcela_dibujada(
    parcela_id: str,
    nombre: str,
    area: float,
    vertices: list[dict[str, int]],
    municipio: str,
    provincia: str,
    severidad_alerta: str = "",
) -> dict[str, str]:
    return {
        "id": parcela_id,
        "name": nombre,
        "area_m2": f"{area:g}",
        "shape": "dibujada",
        "shape_label": FORMAS["dibujada"],
        "outline": construir_contorno(vertices),
        "municipality": municipio,
        "province": provincia,
        "stroke_points": " ".join(
            f'{vertice["x"]},{vertice["y"]}' for vertice in vertices
        ),
        "alert_severity": severidad_alerta,
    }


def _crear_parcelas_demo() -> list[dict[str, str]]:
    parcelas = (
        (
            "1",
            "Huerto de prácticas",
            1200,
            [(7, 7), (93, 7), (93, 93), (7, 93)],
            "Motril",
            "Granada",
            "warning",
        ),
        (
            "2",
            "Invernadero norte",
            480,
            [
                (21, 7),
                (79, 7),
                (93, 21),
                (93, 79),
                (79, 93),
                (21, 93),
                (7, 79),
                (7, 21),
            ],
            "Motril",
            "Granada",
            "danger",
        ),
        (
            "3",
            "Parcela de frutales",
            860,
            [(21, 7), (79, 7), (93, 50), (79, 93), (21, 93), (7, 50)],
            "Motril",
            "Granada",
            "",
        ),
    )
    return [
        _crear_parcela_dibujada(
            parcela_id,
            nombre,
            area,
            [{"x": x, "y": y} for x, y in vertices],
            municipio,
            provincia,
            severidad_alerta,
        )
        for parcela_id, nombre, area, vertices, municipio, provincia, severidad_alerta in parcelas
    ]


def _meteorologia_vacia() -> dict[str, str]:
    return {
        "temperatura": "",
        "sensacion": "",
        "humedad": "",
        "precipitacion": "",
        "viento": "",
        "condicion": "",
        "icono": "",
        "actualizado": "",
        "nota": "",
    }


try:
    ZONA_HORARIA = ZoneInfo("Europe/Madrid")  # la hora que ve el agricultor de Motril
except ZoneInfoNotFoundError:  # sin datos de zonas horarias se muestra en UTC
    ZONA_HORARIA = timezone.utc
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
OTRO_CULTIVO = "Otro cultivo…"


def formatear_fecha_hora(momento: datetime | None) -> str:
    """«7 dic 2026, 20:51» en hora de España. Las fechas sin zona vienen de la base en UTC."""
    if momento is None:
        return ""
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    local = momento.astimezone(ZONA_HORARIA)
    return f"{local.day} {MESES[local.month - 1]} {local.year}, {local:%H:%M}"


def _mapear_aviso_historial(aviso: consultas.AvisoHistorial) -> dict[str, str]:
    if aviso.resolved:
        estado, texto_estado = "resuelto", "Resuelto"
    elif aviso.seen:
        estado, texto_estado = "visto", "Visto, sin arreglar"
    else:
        estado, texto_estado = "activo", "Activo"
    return {
        "id": str(aviso.id),
        "severity": "danger" if aviso.type == "HIGH" else "warning",
        "message": aviso.message,
        "parcel_name": aviso.parcel_name,
        "sector_name": aviso.sector_name,
        "when": formatear_fecha_hora(aviso.timestamp),
        "resolved_when": formatear_fecha_hora(aviso.resolved_at),
        "state": estado,
        "state_text": texto_estado,
        "url": f"/parcelas/{aviso.parcel_id}/sectores/{aviso.sector_id}",
    }


def _formatear_numero(valor: float | None) -> str:
    return "" if valor is None else f"{valor:g}"


def texto_limites(minimo: float | None, maximo: float | None, unidad: str) -> str:
    """Frase con los límites que se usan para avisar de una medida."""
    if minimo is None and maximo is None:
        return "Sin límite de aviso"
    if minimo is None:
        return f"Aviso por encima de {maximo:g} {unidad}"
    if maximo is None:
        return f"Aviso por debajo de {minimo:g} {unidad}"
    return f"Aviso fuera de {minimo:g}–{maximo:g} {unidad}"


def leer_limite(texto: str) -> float | None:
    """Número escrito por el agricultor («21,5» vale); vacío = sin límite propio."""
    texto = texto.strip().replace(",", ".")
    if not texto:
        return None
    try:
        valor = float(texto)
    except ValueError:
        raise ValueError("Los límites tienen que ser números, por ejemplo 35 o 21,5.") from None
    if not math.isfinite(valor):
        raise ValueError("Los límites tienen que ser números, por ejemplo 35 o 21,5.")
    return valor


def _nombre_cultivo(nombre: str) -> str:
    return next(
        (etiqueta for etiqueta in CULTIVOS if etiqueta.casefold() == nombre.casefold()),
        nombre.replace("_", " ").title(),
    )


def _contorno_css(vertices: list[list[float]]) -> str:
    coordenadas = ", ".join(
        f"{float(x):g}% {float(y):g}%" for x, y in vertices
    )
    return f"polygon({coordenadas})"


def _mapear_parcela(parcela, alerta: str = "") -> dict[str, str]:
    if parcela.id is None:
        raise ValueError("La base de datos devolvió una parcela sin id.")
    formas = {
        "rectangle": "rectangulo",
        "square": "cuadrado",
        "circle": "circulo",
        "polygon": "poligono",
        "drawn": "dibujada",
    }
    forma = formas.get(parcela.shape, "rectangulo")
    vertices = parcela.outline or []
    if forma == "dibujada":
        contorno = _contorno_css(vertices) if vertices else "inset(0)"
        puntos = vertices or [[0, 0], [100, 0], [100, 100], [0, 100]]
    else:
        contorno = ""
        puntos = FORMAS_POLIGONO.get(forma, FORMAS_POLIGONO["rectangulo"])

    return {
        "id": str(parcela.id),
        "name": parcela.name,
        "area_m2": _formatear_numero(parcela.area_m2),
        "shape": forma,
        "shape_label": FORMAS.get(forma, forma.title()),
        "outline": contorno,
        "stroke_points": " ".join(f"{x:g},{y:g}" for x, y in puntos),
        "municipality": parcela.municipality,
        "province": parcela.province,
        "kind": parcela.kind,
        "alert_severity": alerta,
    }


def _mapear_sector(
    sector,
    cultivo_por_id: dict[int, str],
    lecturas: dict[str, consultas.EstadoSensor],
    alerta: tuple[str, str] | None,
) -> dict[str, str]:
    if sector.id is None:
        raise ValueError("La base de datos devolvió un sector sin id.")
    if sector.crop_id in cultivo_por_id:
        cultivo = _nombre_cultivo(cultivo_por_id[sector.crop_id])
    else:
        # Cultivo escrito por el agricultor (no está en la lista y no tiene datos de la FAO)
        cultivo = getattr(sector, "custom_crop", None) or "Sin cultivo"
    datos = _crear_sector(
        str(sector.id),
        str(sector.parcel_id),
        sector.name,
        cultivo,
        _formatear_numero(sector.left_pct),
        _formatear_numero(sector.top_pct),
        _formatear_numero(sector.width_pct),
        _formatear_numero(sector.height_pct),
        severidad_alerta=alerta[0] if alerta else "",
    )
    datos["alert_message"] = alerta[1] if alerta else ""
    datos["crop_id"] = "" if sector.crop_id is None else str(sector.crop_id)
    datos["automation"] = "yes" if getattr(sector, "automation", False) else "no"
    datos["device_online"] = "yes" if sensor_conectado(sector) else "no"

    if sector.outline:
        datos["outline"] = _contorno_css(sector.outline)
        datos["stroke_points"] = " ".join(
            f"{float(x):g},{float(y):g}" for x, y in sector.outline
        )
        _ubicar_etiqueta_sector(
            datos,
            [(float(x), float(y)) for x, y in sector.outline],
        )

    for tipo, *_ in SENSORES:
        lectura = lecturas.get(tipo)
        datos[f"has_{tipo}"] = "yes" if lectura is not None else "no"
        datos[tipo] = _formatear_numero(lectura.value) if lectura else ""
        datos[f"status_{tipo}"] = lectura.status if lectura else "no_data"
        datos[f"sensor_id_{tipo}"] = str(lectura.sensor_id) if lectura else ""
        # Límites propios del agricultor (para rellenar el formulario) y los que se aplican
        datos[f"low_{tipo}"] = _formatear_numero(lectura.threshold_low) if lectura else ""
        datos[f"high_{tipo}"] = _formatear_numero(lectura.threshold_high) if lectura else ""
        datos[f"limits_{tipo}"] = (
            texto_limites(lectura.optimal_min, lectura.optimal_max, lectura.unit) if lectura else ""
        )
    return datos


# Orden -> (botón, mientras se hace, icono)
ORDENES = {
    "irrigation": ("Regar", "Regando", "droplets"),
    "heating": ("Calentar", "Calentando", "flame"),
    "ventilation": ("Ventilar", "Ventilando", "fan"),
    "misting": ("Nebulizar", "Nebulizando", "cloud-drizzle"),
    "lighting": ("Encender luces", "Iluminando", "lamp"),
    "shading": ("Sombrear", "Sombreando", "umbrella"),
}
ESTADOS_ORDEN = {
    "pending": "Esperando al sensor",
    "running": "En marcha",
    "done": "Hecha",
    "failed": "Ha fallado",
    "cancelled": "Cancelada",
    "expired": "Sin respuesta",
}
# Escala de la barra de cada medida (no son óptimos: solo para dibujar dónde está el valor)
ESCALA_BARRA = {
    "temperature": (0.0, 45.0),
    "soil_moisture": (0.0, 100.0),
    "air_humidity": (0.0, 100.0),
    "light": (0.0, 100000.0),
    "ph": (0.0, 14.0),
}
NOMBRE_AVISO = {
    ("soil_moisture", "LOW"): "Tierra seca",
    ("temperature", "LOW"): "Hace frío",
    ("temperature", "HIGH"): "Hace calor",
    ("air_humidity", "LOW"): "Aire seco",
    ("air_humidity", "HIGH"): "Aire muy húmedo",
    ("light", "LOW"): "Poca luz",
    ("light", "HIGH"): "Demasiada luz",
}


def porcentaje_barra(tipo: str, valor: str) -> str:
    """Posición del valor en su barra (0-100), para dibujar cómo sube o baja."""
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return "0"
    minimo, maximo = ESCALA_BARRA.get(tipo, (0.0, 100.0))
    return f"{max(0.0, min(100.0, (numero - minimo) / (maximo - minimo) * 100)):.1f}"


def tendencia(tipo: str, ordenes_activas: set[str]) -> str:
    """«up» si una orden en marcha sube esta medida, «down» si la baja, «» si ninguna."""
    for tipo_aviso, orden in CORRECCIONES.get(tipo, {}).items():
        if orden in ordenes_activas:
            return "up" if tipo_aviso == "LOW" else "down"
    return ""


def ordenes_activas(ordenes: list[dict[str, str]]) -> set[str]:
    return {orden["type"] for orden in ordenes if orden["status"] in ACTIVAS}


def _mapear_orden(accion) -> dict[str, str]:
    boton, haciendo, icono = ORDENES.get(accion.type, (accion.type, accion.type, "zap"))
    return {
        "id": str(accion.id),
        "type": accion.type,
        "name": boton,
        "doing": haciendo,
        "icon": icono,
        "status": accion.status,
        "status_text": ESTADOS_ORDEN.get(accion.status, accion.status),
        "origin": "Automática" if accion.origin == "auto" else "Manual",
        "when": formatear_fecha_hora(accion.created_at),
        "minutes": str(accion.duration_min or DURACION_POR_DEFECTO_MIN),
    }


def reglas_automatizacion(tipo_parcela: str, medidas: list[str]) -> list[dict[str, str]]:
    """Qué hará la automatización en este sector: «Tierra seca -> Regar»."""
    reglas = []
    for medida in medidas:
        for tipo_aviso, orden in CORRECCIONES.get(medida, {}).items():
            if orden is None or orden not in acciones_posibles(tipo_parcela, medida):
                continue
            boton, _, icono = ORDENES[orden]
            reglas.append({"when": NOMBRE_AVISO[(medida, tipo_aviso)], "do": boton, "icon": icono})
    return reglas


def _cargar_datos_usuario(
    usuario_id: int,
) -> tuple[
    list[dict[str, str]],
    list[dict[str, str]],
    list[dict[str, str]],
    list[dict[str, str]],
]:
    # Una sola visita a la base de datos (en la nube cada consulta cuesta decenas de ms)
    datos = consultas.datos_panel(usuario_id)
    cultivos_db = datos.cultivos
    cultivo_por_id = {
        cultivo.id: cultivo.name
        for cultivo in cultivos_db
    }
    cultivos = [
        {"id": str(cultivo.id), "name": _nombre_cultivo(cultivo.name)}
        for cultivo in cultivos_db
    ]
    alertas_db = datos.alertas
    alerta_por_sector: dict[int, tuple[str, str]] = {}
    alerta_por_parcela: dict[int, str] = {}
    notificaciones = []
    for alerta in alertas_db:
        severidad = "danger" if alerta.type == "HIGH" else "warning"
        if (
            severidad == "danger"
            or alerta.sector_id not in alerta_por_sector
            or alerta_por_sector[alerta.sector_id][0] != "danger"
        ):
            alerta_por_sector[alerta.sector_id] = (severidad, alerta.message)
        if severidad == "danger" or alerta.parcel_id not in alerta_por_parcela:
            alerta_por_parcela[alerta.parcel_id] = severidad
        if alerta.seen:  # ya abierta: el sector sigue marcado, pero no sale en la lista
            continue
        notificaciones.append(
            {
                "id": str(alerta.id),
                "severity": severidad,
                "message": alerta.message,
                "parcel_name": alerta.parcel_name,
                "sector_name": alerta.sector_name,
                "url": f"/parcelas/{alerta.parcel_id}/sectores/{alerta.sector_id}",
            }
        )

    lecturas_por_sector: dict[int, dict[str, consultas.EstadoSensor]] = {}
    for lectura in datos.lecturas:
        lecturas_por_sector.setdefault(lectura.sector_id, {})[lectura.type] = lectura
    sectores_por_parcela: dict[int, list] = {}
    for sector in datos.sectores:
        sectores_por_parcela.setdefault(sector.parcel_id, []).append(sector)

    parcelas = []
    sectores = []
    for parcela in datos.parcelas:
        if parcela.id is None:
            raise ValueError("La base de datos devolvió una parcela sin id.")
        parcelas.append(
            _mapear_parcela(
                parcela,
                alerta_por_parcela.get(parcela.id, ""),
            )
        )
        for sector in sectores_por_parcela.get(parcela.id, []):
            sectores.append(
                _mapear_sector(
                    sector,
                    cultivo_por_id,
                    lecturas_por_sector.get(sector.id, {}),
                    alerta_por_sector.get(sector.id),
                )
            )
    return parcelas, sectores, cultivos, notificaciones


class DashboardState(rx.State):
    """Estado del panel con datos persistidos por usuario."""

    parcelas: list[dict[str, str]] = []
    sectores: list[dict[str, str]] = []
    cultivos_disponibles: list[dict[str, str]] = []
    escribiendo_cultivo_propio: bool = False
    historial_abierto: bool = False
    historial_cargando: bool = False
    historial_avisos: list[dict[str, str]] = []
    error_historial: str = ""
    notificaciones: list[dict[str, str]] = []
    parcela_id_seleccionada: str = ""
    sector_id_seleccionado: str = ""
    sector_abierto: bool = False
    creando_parcela: bool = False
    parcela_id_pendiente_eliminar: str = ""
    sector_id_pendiente_eliminar: str = ""
    sector_id_redimensionar: str = ""
    modo_dibujo_sectores: bool = False
    zoom_porcentaje: int = ZOOM_MINIMO
    vertices_sector_en_edicion: list[dict[str, str]] = []
    sectores_dibujados_temporales: list[dict[str, str]] = []
    error_dibujo_sector: str = ""
    mensaje_dibujo_sector: str = ""

    nuevo_nombre: str = ""
    nueva_area: str = ""
    nuevo_municipio: str = ""
    nueva_provincia: str = ""
    paso_creacion_parcela: int = 1
    vertices_nueva_parcela: list[dict[str, str]] = []
    error_formulario: str = ""
    mensaje_formulario: str = ""
    tipo_parcela_nueva: str = ""

    meteorologia_actual: dict[str, str] = _meteorologia_vacia()
    meteorologia_cargando: bool = False
    error_meteorologia: str = ""
    clima_por_parcela: dict[str, dict[str, str]] = {}

    tipo_sensor_nuevo: str = "Temperatura"
    mensaje_sensor: str = ""
    clave_aparato: str = ""
    mensaje_aparato: str = ""
    medida_limite: str = ""
    limite_bajo: str = ""
    limite_alto: str = ""
    mensaje_limite: str = ""
    error_datos: str = ""
    datos_cargando: bool = False

    async def _recargar_datos(self, usuario_id: int) -> bool:
        self.datos_cargando = True
        self.error_datos = ""
        self.parcelas = []
        self.sectores = []
        self.notificaciones = []
        self.cultivos_disponibles = []
        try:
            datos = await asyncio.to_thread(_cargar_datos_usuario, usuario_id)
        except (ValueError, PermissionError) as error:
            self.error_datos = str(error)
            logger.warning("No se pudieron cargar los datos del usuario %s: %s", usuario_id, error)
            self.datos_cargando = False
            return False
        except SQLAlchemyError:
            logger.exception("No se pudieron cargar los datos del panel.")
            self.error_datos = (
                "No se pudieron cargar los datos. Comprueba la conexión e inténtalo de nuevo."
            )
            self.datos_cargando = False
            return False

        (
            self.parcelas,
            self.sectores,
            self.cultivos_disponibles,
            self.notificaciones,
        ) = datos
        self.datos_cargando = False
        return True

    def _limpiar_datos_usuario(self):
        self.parcelas = []
        self.sectores = []
        self.cultivos_disponibles = []
        self.notificaciones = []
        self.historial_avisos = []
        self.historial_abierto = False
        self.clima_por_parcela = {}
        self.error_datos = ""
        self.datos_cargando = False

    @rx.event
    async def recargar_datos(self):
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            self._limpiar_datos_usuario()
            return rx.redirect("/login")
        await self._recargar_datos(auth._usuario_id)

    @rx.event
    async def abrir_aviso(self, alerta_id: str, url: str):
        """Lleva al sector del aviso y lo quita de la lista (queda como visto).

        Solo el agricultor lo marca: el técnico lo abre sin quitárselo al dueño.
        """
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        if auth._rol == "farmer":
            try:
                consultas.marcar_alerta_leida(auth._usuario_id, int(alerta_id))
            except (ValueError, PermissionError, SQLAlchemyError):
                logger.exception("No se pudo marcar el aviso %s como visto.", alerta_id)
            else:
                self.notificaciones = [n for n in self.notificaciones if n["id"] != alerta_id]
        return rx.redirect(url)

    @rx.var
    def parcela_seleccionada(self) -> dict[str, str]:
        return next(
            (
                parcela
                for parcela in self.parcelas
                if parcela["id"] == self.parcela_id_seleccionada
            ),
            {},
        )

    @rx.var
    def sectores_parcela(self) -> list[dict[str, str]]:
        return [
            sector
            for sector in self.sectores
            if sector["parcel_id"] == self.parcela_id_seleccionada
        ]

    @rx.var
    def cultivos_propios(self) -> list[str]:
        """Cultivos escritos a mano en los sectores del usuario, para poder reutilizarlos."""
        de_la_lista = {cultivo["name"] for cultivo in self.cultivos_disponibles}
        return sorted(
            {sector["crop"] for sector in self.sectores}
            - de_la_lista
            - {"Sin cultivo"}
        )

    @rx.var
    def opciones_cultivo(self) -> list[str]:
        return [
            "Sin cultivo",
            *[cultivo["name"] for cultivo in self.cultivos_disponibles],
            *self.cultivos_propios,
            OTRO_CULTIVO,
        ]

    @rx.var
    def parcelas_con_iconos_cultivo(self) -> list[dict[str, str]]:
        return [
            {
                **parcela,
                **{
                    f"crop_icon_{indice}": icono
                    for indice, icono in enumerate(
                        _iconos_cultivo_parcela(parcela["id"], self.sectores)
                    )
                },
                "weather_icon": self.clima_por_parcela.get(
                    parcela["id"], {}
                ).get("icono", ""),
                "weather_condition": self.clima_por_parcela.get(
                    parcela["id"], {}
                ).get("condicion", "Consultando el clima"),
            }
            for parcela in self.parcelas
        ]

    @rx.var
    def sectores_visibles_en_dibujo(self) -> list[dict[str, str]]:
        return [
            sector
            for sector in self.sectores_parcela
            if sector["id"] != self.sector_id_redimensionar
        ]

    @rx.var
    def sector_seleccionado(self) -> dict[str, str]:
        return next(
            (
                sector
                for sector in self.sectores
                if sector["id"] == self.sector_id_seleccionado
            ),
            {},
        )

    @rx.var
    def superficie_sector_m2(self) -> str:
        if not self.parcela_seleccionada or not self.sector_seleccionado:
            return ""
        superficie = calcular_superficie_sector(
            self.parcela_seleccionada,
            self.sector_seleccionado,
        )
        return f"{superficie:.2f}"

    @rx.var
    def medias_parcela(self) -> list[dict[str, str]]:
        return calcular_medias(self.sectores_parcela)

    @rx.var
    def contorno_previsualizacion(self) -> str:
        if len(self.vertices_nueva_parcela) < 3:
            return "none"
        coordenadas = ", ".join(
            f'{punto["x"]}% {punto["y"]}%'
            for punto in self.vertices_nueva_parcela
        )
        return f"polygon({coordenadas})"

    @rx.var
    def contorno_parcela_css(self) -> str:
        parcela = self.parcela_seleccionada
        if parcela.get("shape") == "dibujada":
            return parcela.get("outline", "inset(0)")
        if parcela.get("shape") == "circulo":
            return "ellipse(49% 48% at 50% 50%)"
        forma = parcela.get("shape", "rectangulo")
        puntos = FORMAS_POLIGONO.get(forma, FORMAS_POLIGONO["rectangulo"])
        coordenadas = ", ".join(f"{x}% {y}%" for x, y in puntos)
        return f"polygon({coordenadas})"

    @rx.var
    def contorno_sector_previsualizacion(self) -> str:
        if len(self.vertices_sector_en_edicion) < 3:
            return "none"
        coordenadas = ", ".join(
            f'{punto["x"]}% {punto["y"]}%'
            for punto in self.vertices_sector_en_edicion
        )
        return f"polygon({coordenadas})"

    @rx.var
    def contorno_sector_recortado(self) -> str:
        """Parte del dibujo que se guardará: dentro de la parcela y sin pisar otros sectores."""
        if len(self.vertices_sector_en_edicion) < 3:
            return "none"
        try:
            _, contorno, _ = recortar_sector_dibujado(
                self.parcela_seleccionada,
                [
                    {"x": int(punto["x"]), "y": int(punto["y"])}
                    for punto in self.vertices_sector_en_edicion
                ],
                [*self.sectores_visibles_en_dibujo, *self.sectores_dibujados_temporales],
            )
        except ValueError:
            return "none"
        return contorno

    @rx.var
    def paso_dibujo_sectores(self) -> int:
        """1: marcar puntos · 2: añadir el sector · 3: añadir otro o terminar."""
        if len(self.vertices_sector_en_edicion) >= 3:
            return 2
        if self.sectores_dibujados_temporales and not self.vertices_sector_en_edicion:
            return 3
        return 1

    @rx.var
    def ancho_lienzo_zoom(self) -> str:
        return f"{self.zoom_porcentaje}%"

    @rx.var
    def lecturas_sector(self) -> list[dict[str, str]]:
        sector = self.sector_seleccionado
        activas = ordenes_activas(self.ordenes_sector)
        return [
            {
                "type": tipo,
                "name": nombre,
                "value": sector.get(tipo, ""),
                "unit": unidad,
                "icon": icono,
                "color": color,
                "limits": sector.get(f"limits_{tipo}", ""),
                "status": sector.get(f"status_{tipo}", "no_data"),
                "percent": porcentaje_barra(tipo, sector.get(tipo, "")),
                "trend": tendencia(tipo, activas),
            }
            for tipo, nombre, unidad, icono, color in SENSORES
            if sector.get(f"has_{tipo}") == "yes"
        ]

    # ---------- Control a distancia y automatización ----------

    ordenes_sector: list[dict[str, str]] = []
    error_orden: str = ""
    _vigilando_sector: str = ""  # sector cuyas órdenes se están siguiendo en directo
    _vigilancia_id: str = ""  # qué vigilancia es la buena (solo una por sesión)
    _vigilancia_proceso: str = ""  # PROCESO_APP de cuando empezó
    _vigilancia_latido: float = 0.0  # última vuelta (time.time())

    @rx.var
    def controles_sector(self) -> list[dict[str, str]]:
        """Botones bajo cada medida según el tipo de parcela (el pH no tiene)."""
        tipo_parcela = self.parcela_seleccionada.get("kind", "outdoor")
        activas = ordenes_activas(self.ordenes_sector)
        controles = []
        for lectura in self.lecturas_sector:
            for orden in acciones_posibles(tipo_parcela, lectura["type"]):
                boton, haciendo, icono = ORDENES[orden]
                controles.append({
                    "measure": lectura["type"],
                    "action": orden,
                    "label": boton,
                    "doing": haciendo,
                    "icon": icono,
                    "active": "yes" if orden in activas else "no",
                    # Bloqueado mientras haya una orden contraria (no se calienta y ventila a la vez)
                    "blocked": "yes" if activas & set(CONTRARIAS.get(orden, ())) else "no",
                })
        return controles

    @rx.var
    def sensor_conectado_sector(self) -> bool:
        return self.sector_seleccionado.get("device_online") == "yes"

    @rx.var
    def automatizacion_activa(self) -> bool:
        return self.sector_seleccionado.get("automation") == "yes"

    @rx.var
    def reglas_automatizacion_sector(self) -> list[dict[str, str]]:
        return reglas_automatizacion(
            self.parcela_seleccionada.get("kind", "outdoor"),
            [lectura["type"] for lectura in self.lecturas_sector],
        )

    @rx.var
    def hay_ordenes_activas(self) -> bool:
        return bool(ordenes_activas(self.ordenes_sector))

    async def _leer_ordenes(self, usuario_id: int, sector_id: str) -> None:
        try:
            acciones = await asyncio.to_thread(consultas.acciones_sector, usuario_id, int(sector_id))
        except (ValueError, PermissionError, SQLAlchemyError):
            logger.exception("No se pudieron leer las órdenes del sector.")
            return
        self.ordenes_sector = [_mapear_orden(accion) for accion in acciones]

    @rx.event
    async def cargar_ordenes_sector(self):
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None or not self.sector_id_seleccionado:
            return
        self.error_orden = ""
        await self._leer_ordenes(auth._usuario_id, self.sector_id_seleccionado)
        if ordenes_activas(self.ordenes_sector) or self.automatizacion_activa:
            return DashboardState.vigilar_ordenes

    @rx.event
    async def enviar_orden(self, tipo: str):
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        try:
            await asyncio.to_thread(
                consultas.crear_accion,
                auth._usuario_id,
                int(self.parcela_id_seleccionada),
                tipo,
                DURACION_POR_DEFECTO_MIN,
                int(self.sector_id_seleccionado),
            )
        except (ValueError, PermissionError) as error:
            self.error_orden = str(error)
            # Se releen los datos: así el aviso de «Sensor sin conexión» queda al día
            try:
                datos = await asyncio.to_thread(_cargar_datos_usuario, auth._usuario_id)
            except (ValueError, PermissionError, SQLAlchemyError):
                logger.exception("No se pudo actualizar el sector.")
                return
            self.parcelas, self.sectores, self.cultivos_disponibles, self.notificaciones = datos
            # Aviso flotante: el botón pulsado puede estar lejos de la tarjeta de control
            return rx.toast.error(str(error))
        except SQLAlchemyError:
            logger.exception("No se pudo guardar la orden.")
            self.error_orden = "No se pudo enviar la orden. Comprueba la conexión e inténtalo de nuevo."
            return
        self.error_orden = ""
        await self._leer_ordenes(auth._usuario_id, self.sector_id_seleccionado)
        return DashboardState.vigilar_ordenes

    @rx.event
    async def cancelar_orden(self, accion_id: str):
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        try:
            await asyncio.to_thread(consultas.cancelar_accion, auth._usuario_id, int(accion_id))
        except (ValueError, PermissionError) as error:
            self.error_orden = str(error)
        except SQLAlchemyError:
            logger.exception("No se pudo cancelar la orden.")
            self.error_orden = "No se pudo cancelar la orden. Comprueba la conexión e inténtalo de nuevo."
        else:
            self.error_orden = ""
        await self._leer_ordenes(auth._usuario_id, self.sector_id_seleccionado)

    @rx.event
    async def cambiar_automatizacion(self, activa: bool):
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        try:
            await asyncio.to_thread(
                consultas.cambiar_automatizacion, auth._usuario_id, int(self.sector_id_seleccionado), activa
            )
        except (ValueError, PermissionError) as error:
            self.error_orden = str(error)
            return
        except SQLAlchemyError:
            logger.exception("No se pudo cambiar la automatización.")
            self.error_orden = "No se pudo guardar el cambio. Comprueba la conexión e inténtalo de nuevo."
            return
        self.error_orden = ""
        self.sectores = [
            {**sector, "automation": "yes" if activa else "no"}
            if sector["id"] == self.sector_id_seleccionado
            else sector
            for sector in self.sectores
        ]
        if activa:
            return DashboardState.vigilar_ordenes

    @rx.event(background=True)
    async def vigilar_ordenes(self):
        """Mientras haya órdenes en marcha, relee medidas y órdenes cada 2 s: así se ve subir el valor.

        Con la automatización activa sigue mirando (cada 5 s) mientras el sector esté abierto,
        porque un aviso puede crear una orden automática en cualquier momento.
        """
        async with self:
            sector_id = self.sector_id_seleccionado
            viva = (
                self._vigilando_sector == sector_id
                and self._vigilancia_proceso == PROCESO_APP
                and time.time() - self._vigilancia_latido < SEGUNDOS_VIGILANCIA_MUERTA
            )
            if not sector_id or viva:
                return  # ya hay una vigilancia en marcha para este sector
            mi_id = uuid.uuid4().hex
            self._vigilando_sector, self._vigilancia_id = sector_id, mi_id
            self._vigilancia_proceso, self._vigilancia_latido = PROCESO_APP, time.time()
            auth = await self.get_state(AuthState)
            usuario_id = auth._usuario_id
        vueltas_tranquilas = 0
        espera = SEGUNDOS_VIGILANCIA
        try:
            while usuario_id is not None:
                await asyncio.sleep(espera)
                try:
                    datos = await asyncio.to_thread(_cargar_datos_usuario, usuario_id)
                    acciones = await asyncio.to_thread(consultas.acciones_sector, usuario_id, int(sector_id))
                except (ValueError, PermissionError, SQLAlchemyError):
                    logger.exception("No se pudo actualizar el sector en directo.")
                    break
                async with self:
                    if (
                        self._vigilancia_id != mi_id  # la ha relevado otra
                        or self.sector_id_seleccionado != sector_id
                        or not self.sector_abierto
                    ):
                        break
                    self._vigilancia_latido = time.time()
                    self.parcelas, self.sectores, self.cultivos_disponibles, self.notificaciones = datos
                    self.ordenes_sector = [_mapear_orden(accion) for accion in acciones]
                    hay_activas = bool(ordenes_activas(self.ordenes_sector))
                    automatizacion = self.automatizacion_activa
                vueltas_tranquilas = 0 if hay_activas else vueltas_tranquilas + 1
                # Tras acabar las órdenes se sigue un poco más para recoger las últimas medidas
                if vueltas_tranquilas >= 3 and not automatizacion:
                    break
                espera = SEGUNDOS_VIGILANCIA if vueltas_tranquilas < 3 else SEGUNDOS_VIGILANCIA_AUTOMATIZACION
        finally:
            async with self:
                if self._vigilancia_id == mi_id:
                    self._vigilando_sector = ""

    @rx.var
    def opciones_limite(self) -> list[str]:
        return [lectura["name"] for lectura in self.lecturas_sector]

    @rx.event
    async def sincronizar_ruta(self):
        self.historial_abierto = False  # al cambiar de pantalla no se queda abierto con datos viejos
        self.escribiendo_cultivo_propio = False
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            self._limpiar_datos_usuario()
            auth._ruta_pendiente = self.router.url.path
            return rx.redirect("/login")

        if not await self._recargar_datos(auth._usuario_id):
            if self.router.url.path != "/":
                return rx.redirect("/")

        ruta = _analizar_ruta_navegacion(self.router.url.path)
        if ruta is None:
            return rx.redirect("/")

        vista = ruta[0]
        if vista == "panel":
            self.parcela_id_seleccionada = ""
            self.sector_id_seleccionado = ""
            self.sector_abierto = False
            self.creando_parcela = False
            self.modo_dibujo_sectores = False
            self.sector_id_redimensionar = ""
            self.meteorologia_actual = _meteorologia_vacia()
            self.meteorologia_cargando = False
            self.error_meteorologia = ""
            return DashboardState.cargar_clima_fichas()

        if vista == "creacion":
            if auth._rol != "farmer":
                self.error_formulario = "Solo un agricultor puede crear parcelas."
                return rx.redirect("/")
            try:
                paso = int(ruta[1])
            except ValueError:
                return rx.redirect("/nueva-parcela/1")
            if not PASO_TIPO <= paso <= TOTAL_PASOS_CREACION:
                return rx.redirect("/nueva-parcela/1")
            for paso_previo in range(1, paso):
                error = validar_paso_creacion_parcela(
                    paso_previo,
                    self.nuevo_nombre,
                    self.nuevo_municipio,
                    self.nueva_provincia,
                    self.nueva_area,
                    [
                        {"x": int(punto["x"]), "y": int(punto["y"])}
                        for punto in self.vertices_nueva_parcela
                    ],
                    tipo_parcela=self.tipo_parcela_nueva,
                )
                if error:
                    self.paso_creacion_parcela = paso_previo
                    self.creando_parcela = True
                    self.error_formulario = error
                    return rx.redirect(f"/nueva-parcela/{paso_previo}")
            self.paso_creacion_parcela = paso
            self.creando_parcela = True
            self.parcela_id_seleccionada = ""
            self.sector_abierto = False
            self.modo_dibujo_sectores = False
            self.error_formulario = ""
            self.mensaje_formulario = ""
            return

        if vista in ("dibujo", "redimensionar") and auth._rol != "farmer":
            self.mensaje_formulario = "Solo un agricultor puede editar sectores."
            return rx.redirect("/")

        parcela_id = ruta[1]
        parcela = next(
            (item for item in self.parcelas if item["id"] == parcela_id),
            None,
        )
        if parcela is None:
            self.mensaje_formulario = "La parcela seleccionada ya no existe."
            return rx.redirect("/")
        self.parcela_id_seleccionada = parcela_id
        self.creando_parcela = False
        self.parcela_id_pendiente_eliminar = ""

        if vista == "parcela":
            sectores = [
                sector
                for sector in self.sectores
                if sector["parcel_id"] == parcela_id
            ]
            if not any(
                sector["id"] == self.sector_id_seleccionado
                for sector in sectores
            ):
                self.sector_id_seleccionado = sectores[0]["id"] if sectores else ""
            self.sector_abierto = False
            self.modo_dibujo_sectores = False
            self.sector_id_redimensionar = ""
            self.meteorologia_actual = _meteorologia_vacia()
            self.meteorologia_cargando = True
            self.error_meteorologia = ""
            return DashboardState.cargar_meteorologia(parcela_id)

        if vista == "sector":
            sector_id = ruta[2]
            if not any(
                sector["id"] == sector_id and sector["parcel_id"] == parcela_id
                for sector in self.sectores
            ):
                return rx.redirect(f"/parcelas/{parcela_id}")
            self.sector_id_seleccionado = sector_id
            self.sector_abierto = True
            self.modo_dibujo_sectores = False
            self.sector_id_redimensionar = ""
            self.ordenes_sector = []
            return DashboardState.cargar_ordenes_sector

        self.sector_abierto = False
        self.modo_dibujo_sectores = True
        if vista == "dibujo":
            self.sector_id_redimensionar = ""
            return

        sector_id = ruta[2]
        if not any(
            sector["id"] == sector_id and sector["parcel_id"] == parcela_id
            for sector in self.sectores
        ):
            return rx.redirect(f"/parcelas/{parcela_id}")
        self.sector_id_seleccionado = sector_id
        self.sector_id_redimensionar = sector_id

    @rx.event
    def actualizar_nombre(self, valor: str):
        self.nuevo_nombre = valor

    @rx.event
    def actualizar_area(self, valor: str):
        self.nueva_area = valor

    @rx.event
    def actualizar_municipio(self, valor: str):
        self.nuevo_municipio = valor

    @rx.event
    def actualizar_provincia(self, valor: str):
        if valor not in municipios.provincias():
            self.error_formulario = "Elige la provincia de la parcela."
            return
        if valor != self.nueva_provincia:
            # El municipio elegido era de la provincia anterior
            self.nuevo_municipio = ""
        self.nueva_provincia = valor
        self.error_formulario = ""

    @rx.var
    def provincias_disponibles(self) -> list[str]:
        return municipios.provincias()

    @rx.var
    def municipios_disponibles(self) -> list[str]:
        return municipios.municipios_de(self.nueva_provincia)

    @rx.event
    def elegir_tipo_parcela(self, valor: str):
        if valor not in (TIPO_INTERIOR, TIPO_EXTERIOR):
            self.error_formulario = "Elige interior (invernadero) o exterior (campo)."
            return
        self.tipo_parcela_nueva = valor
        self.error_formulario = ""
        self.mensaje_formulario = ""
        # Elegir la tarjeta ya es la respuesta del paso: se pasa al siguiente
        self.paso_creacion_parcela = PASO_DATOS
        return rx.redirect(f"/nueva-parcela/{PASO_DATOS}")

    @rx.event
    def agregar_vertice(self, x: int, y: int):
        if x not in PUNTOS_CUADRICULA or y not in PUNTOS_CUADRICULA:
            self.error_formulario = "El vértice seleccionado no está en la cuadrícula."
            return
        if any(
            punto["x"] == str(x) and punto["y"] == str(y)
            for punto in self.vertices_nueva_parcela
        ):
            self.error_formulario = "Ese vértice ya está marcado."
            return
        self.vertices_nueva_parcela = [
            *self.vertices_nueva_parcela,
            {"x": str(x), "y": str(y)},
        ]
        self.error_formulario = ""
        self.mensaje_formulario = ""

    @rx.event
    def deshacer_vertice(self):
        if self.vertices_nueva_parcela:
            self.vertices_nueva_parcela = self.vertices_nueva_parcela[:-1]
            self.error_formulario = ""
            self.mensaje_formulario = ""

    @rx.event
    def limpiar_contorno(self):
        self.vertices_nueva_parcela = []
        self.error_formulario = ""
        self.mensaje_formulario = ""

    @rx.event
    def iniciar_dibujo_sectores(self):
        if not self.parcela_seleccionada:
            self.mensaje_dibujo_sector = "Abre una parcela antes de dibujar sectores."
            return
        self.modo_dibujo_sectores = True
        self.vertices_sector_en_edicion = []
        self.sectores_dibujados_temporales = []
        self.error_dibujo_sector = ""
        self.mensaje_dibujo_sector = ""
        self.sector_id_redimensionar = ""
        self.zoom_porcentaje = ZOOM_MINIMO
        return rx.redirect(
            f"/dibujar-sectores/{self.parcela_id_seleccionada}"
        )

    @rx.event
    def iniciar_redimension_sector(self):
        sector = self.sector_seleccionado
        if not sector or sector["parcel_id"] != self.parcela_id_seleccionada:
            self.mensaje_sensor = "Selecciona un sector válido antes de redimensionarlo."
            return

        self.sector_id_redimensionar = sector["id"]
        self.sector_abierto = False
        self.modo_dibujo_sectores = True
        self.vertices_sector_en_edicion = []
        self.sectores_dibujados_temporales = []
        self.error_dibujo_sector = ""
        self.zoom_porcentaje = ZOOM_MINIMO
        self.mensaje_dibujo_sector = (
            f"Dibuja el nuevo contorno de {sector['name']}. "
            "El sector actual se conservará si cancelas."
        )
        return rx.redirect(
            f"/redimensionar-sector/{self.parcela_id_seleccionada}/{sector['id']}"
        )

    @rx.event
    def acercar_lienzo(self):
        self.zoom_porcentaje = calcular_zoom(
            self.zoom_porcentaje,
            ZOOM_PASO,
        )

    @rx.event
    def alejar_lienzo(self):
        self.zoom_porcentaje = calcular_zoom(
            self.zoom_porcentaje,
            -ZOOM_PASO,
        )

    @rx.event
    def restablecer_zoom_lienzo(self):
        self.zoom_porcentaje = ZOOM_MINIMO

    @rx.event
    def agregar_vertice_sector(self, x: int, y: int):
        if not self.modo_dibujo_sectores:
            return
        if x not in PUNTOS_CUADRICULA or y not in PUNTOS_CUADRICULA:
            self.error_dibujo_sector = "El punto seleccionado no está en la cuadrícula."
            return
        # Se admiten puntos fuera de la parcela: al guardar se recorta lo que sobra.
        if any(
            vertice["x"] == str(x) and vertice["y"] == str(y)
            for vertice in self.vertices_sector_en_edicion
        ):
            self.error_dibujo_sector = "Ese vértice ya está marcado."
            return
        self.vertices_sector_en_edicion = [
            *self.vertices_sector_en_edicion,
            {"x": str(x), "y": str(y)},
        ]
        self.error_dibujo_sector = ""
        self.mensaje_dibujo_sector = ""

    @rx.event
    def deshacer_vertice_sector(self):
        if self.vertices_sector_en_edicion:
            self.vertices_sector_en_edicion = self.vertices_sector_en_edicion[:-1]
            self.error_dibujo_sector = ""
            self.mensaje_dibujo_sector = ""

    @rx.event
    def limpiar_contorno_sector(self):
        self.vertices_sector_en_edicion = []
        self.error_dibujo_sector = ""
        self.mensaje_dibujo_sector = ""

    @rx.event
    async def crear_sector_dibujado(self):
        vertices = [
            {"x": int(punto["x"]), "y": int(punto["y"])}
            for punto in self.vertices_sector_en_edicion
        ]
        try:
            vertices, contorno, aviso_recorte = recortar_sector_dibujado(
                self.parcela_seleccionada,
                vertices,
                [
                    *self.sectores_visibles_en_dibujo,
                    *self.sectores_dibujados_temporales,
                ],
            )
        except ValueError as error:
            self.error_dibujo_sector = str(error)
            self.mensaje_dibujo_sector = ""
            return

        if self.sector_id_redimensionar:
            auth = await self.get_state(AuthState)
            if auth._usuario_id is None:
                return rx.redirect("/login")
            try:
                await asyncio.to_thread(
                    consultas.actualizar_contorno_sector,
                    auth._usuario_id,
                    int(self.sector_id_redimensionar),
                    [[float(punto["x"]), float(punto["y"])] for punto in vertices],
                )
            except (ValueError, PermissionError) as error:
                self.error_dibujo_sector = str(error)
                return
            except SQLAlchemyError:
                logger.exception("No se pudo guardar el nuevo contorno del sector.")
                self.error_dibujo_sector = (
                    "No se pudo guardar el sector. Comprueba la conexión e inténtalo de nuevo."
                )
                return

            self.sector_id_seleccionado = self.sector_id_redimensionar
            self.sector_id_redimensionar = ""
            self.modo_dibujo_sectores = False
            self.vertices_sector_en_edicion = []
            self.error_dibujo_sector = ""
            self.mensaje_dibujo_sector = (
                f"{aviso_recorte} Contorno guardado; se conservan el cultivo y los sensores."
            ).strip()
            await self._recargar_datos(auth._usuario_id)
            return rx.redirect(f"/parcelas/{self.parcela_id_seleccionada}")

        sector_id = str(
            max(
                (int(sector["id"]) for sector in self.sectores),
                default=0,
            )
            + len(self.sectores_dibujados_temporales)
            + 1
        )
        numero_sector = (
            len(self.sectores_parcela)
            + len(self.sectores_dibujados_temporales)
            + 1
        )
        nuevo = _crear_sector(
            sector_id,
            self.parcela_id_seleccionada,
            f"Sector {numero_sector}",
            "Sin cultivo",
            "0",
            "0",
            "100",
            "100",
        )
        nuevo["outline"] = contorno
        nuevo["stroke_points"] = " ".join(
            f"{vertice['x']},{vertice['y']}" for vertice in vertices
        )
        _ubicar_etiqueta_sector(
            nuevo,
            [(vertice["x"], vertice["y"]) for vertice in vertices],
        )
        self.sectores_dibujados_temporales = [
            *self.sectores_dibujados_temporales,
            nuevo,
        ]
        self.vertices_sector_en_edicion = []
        self.error_dibujo_sector = ""
        self.mensaje_dibujo_sector = f"{aviso_recorte} {nuevo['name']} añadido al plano.".strip()

    @rx.event
    async def terminar_dibujo_sectores(self):
        if not self.modo_dibujo_sectores:
            return
        if self.sector_id_redimensionar:
            self.error_dibujo_sector = (
                "Aplica o cancela el redimensionamiento del sector actual."
            )
            return
        if self.vertices_sector_en_edicion:
            self.error_dibujo_sector = (
                "Añade o borra el sector en edición antes de terminar."
            )
            return
        if not self.sectores_dibujados_temporales:
            self.error_dibujo_sector = "Dibuja al menos un sector antes de terminar."
            return
        parcela_id = self.parcela_id_seleccionada
        if any(
            sector["parcel_id"] != parcela_id
            for sector in self.sectores_dibujados_temporales
        ):
            self.error_dibujo_sector = "Los sectores dibujados no pertenecen a esta parcela."
            return
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        try:
            creados = await asyncio.to_thread(
                consultas.crear_sectores_dibujados,
                auth._usuario_id,
                int(parcela_id),
                [
                    (
                        sector["name"],
                        [[x, y] for x, y in _vertices_css(sector["outline"])],
                    )
                    for sector in self.sectores_dibujados_temporales
                ],
            )
        except (ValueError, PermissionError) as error:
            self.error_dibujo_sector = str(error)
            return
        except SQLAlchemyError:
            logger.exception("No se pudieron guardar los sectores dibujados.")
            self.error_dibujo_sector = (
                "No se pudieron guardar los sectores. Comprueba la conexión e inténtalo de nuevo."
            )
            return

        if not creados or creados[0].id is None:
            self.error_dibujo_sector = "La base de datos no devolvió los sectores guardados."
            return
        self.sector_id_seleccionado = str(creados[0].id)
        self.sector_abierto = False
        self.modo_dibujo_sectores = False
        self.vertices_sector_en_edicion = []
        self.sectores_dibujados_temporales = []
        self.sector_id_redimensionar = ""
        self.error_dibujo_sector = ""
        self.mensaje_dibujo_sector = ""
        await self._recargar_datos(auth._usuario_id)
        return rx.redirect(f"/parcelas/{parcela_id}")

    @rx.event
    def cancelar_dibujo_sectores(self):
        parcela_id = self.parcela_id_seleccionada
        self.modo_dibujo_sectores = False
        self.vertices_sector_en_edicion = []
        self.sectores_dibujados_temporales = []
        self.sector_id_redimensionar = ""
        self.error_dibujo_sector = ""
        self.mensaje_dibujo_sector = ""
        if parcela_id:
            return rx.redirect(f"/parcelas/{parcela_id}")
        return rx.redirect("/")

    @rx.event
    def actualizar_tipo_sensor(self, valor: str):
        self.tipo_sensor_nuevo = valor

    @rx.event
    def solicitar_eliminacion_parcela(self, parcela_id: str):
        if not any(parcela["id"] == parcela_id for parcela in self.parcelas):
            self.error_formulario = "La parcela seleccionada ya no existe."
            return
        self.parcela_id_pendiente_eliminar = parcela_id
        self.error_formulario = ""
        self.mensaje_formulario = ""

    @rx.event
    def cancelar_eliminacion_parcela(self):
        self.parcela_id_pendiente_eliminar = ""

    @rx.event
    async def confirmar_eliminacion_parcela(self):
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        eliminar_seleccionada = (
            self.parcela_id_seleccionada == self.parcela_id_pendiente_eliminar
        )
        try:
            await asyncio.to_thread(
                consultas.eliminar_parcela,
                auth._usuario_id,
                int(self.parcela_id_pendiente_eliminar),
            )
        except (ValueError, PermissionError) as error:
            self.error_formulario = str(error)
            self.parcela_id_pendiente_eliminar = ""
            return
        except SQLAlchemyError:
            logger.exception("No se pudo eliminar la parcela.")
            self.error_formulario = (
                "No se pudo eliminar la parcela. Comprueba la conexión e inténtalo de nuevo."
            )
            self.parcela_id_pendiente_eliminar = ""
            return

        if self.parcela_id_seleccionada == self.parcela_id_pendiente_eliminar:
            self.parcela_id_seleccionada = ""
            self.sector_id_seleccionado = ""
            self.sector_abierto = False
        self.parcela_id_pendiente_eliminar = ""
        self.mensaje_formulario = "Parcela eliminada."
        await self._recargar_datos(auth._usuario_id)
        if eliminar_seleccionada:
            return rx.redirect("/")

    @rx.event
    def solicitar_eliminacion_sector(self, sector_id: str):
        if not any(
            sector["id"] == sector_id
            and sector["parcel_id"] == self.parcela_id_seleccionada
            for sector in self.sectores
        ):
            self.mensaje_sensor = "El sector seleccionado ya no existe en esta parcela."
            return
        self.sector_id_pendiente_eliminar = sector_id
        self.mensaje_sensor = ""

    @rx.event
    def cancelar_eliminacion_sector(self):
        self.sector_id_pendiente_eliminar = ""

    @rx.event
    async def confirmar_eliminacion_sector(self):
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        sector_id = self.sector_id_pendiente_eliminar
        volver_a_parcela = (
            self.sector_abierto and self.sector_id_seleccionado == sector_id
        )
        try:
            await asyncio.to_thread(
                consultas.eliminar_sector,
                auth._usuario_id,
                int(sector_id),
            )
        except (ValueError, PermissionError) as error:
            self.mensaje_sensor = str(error)
            self.sector_id_pendiente_eliminar = ""
            return
        except SQLAlchemyError:
            logger.exception("No se pudo eliminar el sector.")
            self.mensaje_sensor = (
                "No se pudo eliminar el sector. Comprueba la conexión e inténtalo de nuevo."
            )
            self.sector_id_pendiente_eliminar = ""
            return

        await self._recargar_datos(auth._usuario_id)
        sectores_restantes = [
            sector
            for sector in self.sectores
            if sector["parcel_id"] == self.parcela_id_seleccionada
        ]
        self.sector_id_seleccionado = (
            sectores_restantes[0]["id"] if sectores_restantes else ""
        )
        self.sector_abierto = False
        self.sector_id_pendiente_eliminar = ""
        self.mensaje_sensor = "Sector eliminado."
        if volver_a_parcela:
            return rx.redirect(f"/parcelas/{self.parcela_id_seleccionada}")

    @rx.event(background=True)
    async def cargar_clima_fichas(self):
        async with self:
            parcelas_por_ubicacion = _agrupar_parcelas_por_ubicacion(self.parcelas)
            self.clima_por_parcela = {
                parcela_id: {
                    "icono": "",
                    "condicion": "Consultando el clima",
                }
                for parcela_ids in parcelas_por_ubicacion.values()
                for parcela_id in parcela_ids
            }

        async def consultar_ubicacion(ubicacion: tuple[str, str]):
            municipio, provincia = ubicacion
            try:
                clima = await asyncio.to_thread(
                    obtener_meteorologia_actual,
                    municipio,
                    provincia,
                )
            except ErrorMeteorologia as error:
                return ubicacion, {
                    "icono": "",
                    "condicion": f"No se pudo consultar el clima: {error}",
                }
            return ubicacion, clima

        climas_por_ubicacion = dict(
            await asyncio.gather(
                *(
                    consultar_ubicacion(ubicacion)
                    for ubicacion in parcelas_por_ubicacion
                )
            )
        )
        async with self:
            self.clima_por_parcela = {
                parcela_id: climas_por_ubicacion[ubicacion]
                for ubicacion, parcela_ids in parcelas_por_ubicacion.items()
                for parcela_id in parcela_ids
            }

    @rx.event
    def abrir_parcela(self, parcela_id: str):
        if not any(parcela["id"] == parcela_id for parcela in self.parcelas):
            self.mensaje_formulario = "La parcela seleccionada ya no existe."
            return
        self.modo_dibujo_sectores = False
        self.vertices_sector_en_edicion = []
        self.sectores_dibujados_temporales = []
        self.sector_id_redimensionar = ""
        self.error_dibujo_sector = ""
        self.mensaje_dibujo_sector = ""
        self.parcela_id_seleccionada = parcela_id
        self.sector_id_pendiente_eliminar = ""
        sectores = [
            sector for sector in self.sectores if sector["parcel_id"] == parcela_id
        ]
        self.sector_id_seleccionado = sectores[0]["id"] if sectores else ""
        self.sector_abierto = False
        self.meteorologia_actual = _meteorologia_vacia()
        self.meteorologia_cargando = True
        self.error_meteorologia = ""
        return rx.redirect(f"/parcelas/{parcela_id}")

    @rx.event(background=True)
    async def cargar_meteorologia(self, parcela_id: str):
        async with self:
            if self.parcela_id_seleccionada != parcela_id:
                return
            parcela = next(
                (item for item in self.parcelas if item["id"] == parcela_id),
                None,
            )
            if parcela is None:
                return
            municipio = parcela["municipality"]
            provincia = parcela["province"]
            self.meteorologia_cargando = True
            self.error_meteorologia = ""

        try:
            meteorologia = await asyncio.to_thread(
                obtener_meteorologia_actual,
                municipio,
                provincia,
            )
        except ErrorMeteorologia as error:
            async with self:
                if self.parcela_id_seleccionada == parcela_id:
                    self.error_meteorologia = str(error)
                    self.meteorologia_cargando = False
                    self.clima_por_parcela = {
                        **self.clima_por_parcela,
                        parcela_id: {
                            "icono": "",
                            "condicion": f"No se pudo consultar el clima: {error}",
                        },
                    }
            return

        async with self:
            if self.parcela_id_seleccionada == parcela_id:
                self.meteorologia_actual = meteorologia
                self.meteorologia_cargando = False
                self.clima_por_parcela = {
                    **self.clima_por_parcela,
                    parcela_id: {
                        "icono": meteorologia["icono"],
                        "condicion": meteorologia["condicion"],
                    },
                }

    @rx.event
    def volver_al_panel(self):
        self.modo_dibujo_sectores = False
        self.vertices_sector_en_edicion = []
        self.sectores_dibujados_temporales = []
        self.sector_id_redimensionar = ""
        self.error_dibujo_sector = ""
        self.mensaje_dibujo_sector = ""
        self.parcela_id_seleccionada = ""
        self.sector_id_seleccionado = ""
        self.creando_parcela = False
        self.sector_id_pendiente_eliminar = ""
        self.sector_abierto = False
        self.meteorologia_actual = _meteorologia_vacia()
        self.meteorologia_cargando = False
        self.error_meteorologia = ""
        return rx.redirect("/")

    @rx.event
    def abrir_creacion_parcela(self):
        self.creando_parcela = True
        self.paso_creacion_parcela = 1
        self.error_formulario = ""
        self.mensaje_formulario = ""
        return rx.redirect("/nueva-parcela/1")

    @rx.event
    def avanzar_paso_creacion_parcela(self):
        if not PASO_TIPO <= self.paso_creacion_parcela < TOTAL_PASOS_CREACION:
            return
        error = validar_paso_creacion_parcela(
            self.paso_creacion_parcela,
            self.nuevo_nombre,
            self.nuevo_municipio,
            self.nueva_provincia,
            self.nueva_area,
            [
                {"x": int(punto["x"]), "y": int(punto["y"])}
                for punto in self.vertices_nueva_parcela
            ],
            tipo_parcela=self.tipo_parcela_nueva,
        )
        if error:
            self.error_formulario = error
            self.mensaje_formulario = ""
            return
        self.paso_creacion_parcela += 1
        self.error_formulario = ""
        self.mensaje_formulario = ""
        return rx.redirect(f"/nueva-parcela/{self.paso_creacion_parcela}")

    @rx.event
    def retroceder_paso_creacion_parcela(self):
        if self.paso_creacion_parcela > 1:
            self.paso_creacion_parcela -= 1
        self.error_formulario = ""
        self.mensaje_formulario = ""
        return rx.redirect(f"/nueva-parcela/{self.paso_creacion_parcela}")

    @rx.event
    def volver_a_lista_parcelas(self):
        self.creando_parcela = False
        self.error_formulario = ""
        self.mensaje_formulario = ""
        return rx.redirect("/")

    @rx.event
    def abrir_sector(self, sector_id: str):
        if not any(
            sector["id"] == sector_id
            and sector["parcel_id"] == self.parcela_id_seleccionada
            for sector in self.sectores
        ):
            self.mensaje_sensor = "El sector seleccionado ya no existe."
            return
        self.sector_id_seleccionado = sector_id
        self.sector_abierto = True
        self.sector_id_redimensionar = ""
        self.mensaje_sensor = ""
        return rx.redirect(
            f"/parcelas/{self.parcela_id_seleccionada}/sectores/{sector_id}"
        )

    @rx.event
    def volver_a_parcela(self):
        self.sector_abierto = False
        self.sector_id_pendiente_eliminar = ""
        return rx.redirect(f"/parcelas/{self.parcela_id_seleccionada}")

    @rx.event
    async def crear_parcela(self, opcion_sectores: str):
        nombre = self.nuevo_nombre.strip()
        municipio = self.nuevo_municipio.strip()
        provincia = self.nueva_provincia.strip()
        vertices = [
            {"x": int(punto["x"]), "y": int(punto["y"])}
            for punto in self.vertices_nueva_parcela
        ]
        for paso in range(PASO_TIPO, TOTAL_PASOS_CREACION + 1):
            error = validar_paso_creacion_parcela(
                paso,
                nombre,
                municipio,
                provincia,
                self.nueva_area,
                vertices,
                opcion_sectores,
                self.tipo_parcela_nueva,
            )
            if error:
                self.error_formulario = error
                self.mensaje_formulario = ""
                return
        area = float(self.nueva_area)
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        tipo = (
            "indoor"
            if self.tipo_parcela_nueva == TIPO_INTERIOR
            else "outdoor"
        )
        try:
            parcela = await asyncio.to_thread(
                consultas.crear_parcela,
                auth._usuario_id,
                nombre,
                tipo,
                area,
                "drawn",
                municipio,
                provincia,
                [[float(punto["x"]), float(punto["y"])] for punto in vertices],
                opcion_sectores == OPCION_SECTOR_UNICO,
            )
        except (ValueError, PermissionError) as error:
            self.error_formulario = str(error)
            self.mensaje_formulario = ""
            return
        except SQLAlchemyError:
            logger.exception("No se pudo guardar la parcela.")
            self.error_formulario = (
                "No se pudo guardar la parcela. Comprueba la conexión e inténtalo de nuevo."
            )
            self.mensaje_formulario = ""
            return
        if parcela.id is None:
            self.error_formulario = "La base de datos no devolvió la parcela creada."
            return
        parcela_id = str(parcela.id)
        await self._recargar_datos(auth._usuario_id)
        self.nuevo_nombre = ""
        self.nueva_area = ""
        self.nuevo_municipio = ""
        self.nueva_provincia = ""
        self.tipo_parcela_nueva = ""
        self.paso_creacion_parcela = 1
        self.error_formulario = ""
        self.vertices_nueva_parcela = []
        if opcion_sectores == OPCION_SECTOR_UNICO:
            self.mensaje_formulario = f"Parcela «{nombre}» guardada con un sector."
            self.creando_parcela = False
            return rx.redirect("/")

        self.mensaje_formulario = ""
        self.creando_parcela = False
        self.parcela_id_seleccionada = parcela_id
        self.sector_id_seleccionado = ""
        self.sector_abierto = False
        self.modo_dibujo_sectores = True
        self.vertices_sector_en_edicion = []
        self.sectores_dibujados_temporales = []
        self.error_dibujo_sector = ""
        self.mensaje_dibujo_sector = "Dibuja y añade al menos un sector para terminar."
        self.sector_id_redimensionar = ""
        self.zoom_porcentaje = ZOOM_MINIMO
        self.parcela_id_pendiente_eliminar = ""
        self.sector_id_pendiente_eliminar = ""
        self.mensaje_sensor = ""
        self.meteorologia_actual = _meteorologia_vacia()
        self.meteorologia_cargando = True
        self.error_meteorologia = ""
        return rx.redirect(f"/dibujar-sectores/{parcela_id}")

    @rx.event
    async def dividir_sector(self, orientacion: str):
        if orientacion not in ("vertical", "horizontal"):
            self.mensaje_sensor = "Elige una división vertical u horizontal."
            return
        sector = self.sector_seleccionado
        if not sector:
            self.mensaje_sensor = "Selecciona un sector antes de dividirlo."
            return

        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        try:
            _, nuevo = await asyncio.to_thread(
                consultas.dividir_sector,
                auth._usuario_id,
                int(sector["id"]),
                orientacion,
            )
        except (ValueError, PermissionError) as error:
            self.mensaje_sensor = str(error)
            return
        except SQLAlchemyError:
            logger.exception("No se pudo dividir el sector.")
            self.mensaje_sensor = (
                "No se pudo dividir el sector. Comprueba la conexión e inténtalo de nuevo."
            )
            return
        if nuevo.id is None:
            self.mensaje_sensor = "La base de datos no devolvió el sector creado."
            return
        await self._recargar_datos(auth._usuario_id)
        self.sector_id_seleccionado = str(nuevo.id)
        self.sector_abierto = True
        self.mensaje_sensor = "Sector creado; añade sus sensores para ver lecturas."

    @rx.event
    async def cambiar_cultivo(self, cultivo: str):
        if cultivo == OTRO_CULTIVO:
            # Se abre el campo para escribirlo; se guarda con guardar_cultivo_propio
            self.escribiendo_cultivo_propio = True
            self.mensaje_sensor = ""
            return
        self.escribiendo_cultivo_propio = False
        if cultivo not in self.opciones_cultivo:
            self.mensaje_sensor = "Selecciona un cultivo válido."
            return
        if cultivo in self.cultivos_propios:
            return await self._guardar_cultivo_propio(cultivo)
        cultivo_id = next(
            (
                int(opcion["id"])
                for opcion in self.cultivos_disponibles
                if opcion["name"] == cultivo
            ),
            None,
        )
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        try:
            await asyncio.to_thread(
                consultas.cambiar_cultivo,
                auth._usuario_id,
                int(self.sector_id_seleccionado),
                cultivo_id,
            )
        except (ValueError, PermissionError) as error:
            self.mensaje_sensor = str(error)
            return
        except SQLAlchemyError:
            logger.exception("No se pudo guardar el cultivo del sector.")
            self.mensaje_sensor = (
                "No se pudo guardar el cultivo. Comprueba la conexión e inténtalo de nuevo."
            )
            return
        await self._recargar_datos(auth._usuario_id)
        self.mensaje_sensor = "Cultivo guardado."

    @rx.event
    async def guardar_cultivo_propio(self, datos: dict):
        return await self._guardar_cultivo_propio(str(datos.get("cultivo", "")))

    @rx.event
    def cancelar_cultivo_propio(self):
        self.escribiendo_cultivo_propio = False

    async def _guardar_cultivo_propio(self, nombre: str):
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        try:
            await asyncio.to_thread(
                consultas.cambiar_cultivo_propio,
                auth._usuario_id,
                int(self.sector_id_seleccionado),
                nombre,
            )
        except (ValueError, PermissionError) as error:
            self.mensaje_sensor = str(error)
            return
        except SQLAlchemyError:
            logger.exception("No se pudo guardar el cultivo propio del sector.")
            self.mensaje_sensor = (
                "No se pudo guardar el cultivo. Comprueba la conexión e inténtalo de nuevo."
            )
            return
        self.escribiendo_cultivo_propio = False
        await self._recargar_datos(auth._usuario_id)
        self.mensaje_sensor = "Cultivo guardado."

    # ---------- Historial de avisos ----------

    @rx.event
    async def abrir_historial(self, abierto: bool):
        self.historial_abierto = abierto
        if not abierto:
            return
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            yield rx.redirect("/login")
            return
        self.historial_cargando = True
        self.error_historial = ""
        yield
        try:
            avisos = await asyncio.to_thread(consultas.historial_alertas, auth._usuario_id)
        except (ValueError, SQLAlchemyError):
            logger.exception("No se pudo leer el historial de avisos.")
            self.error_historial = "No se pudo cargar el historial. Inténtalo de nuevo."
            avisos = []
        self.historial_avisos = [_mapear_aviso_historial(aviso) for aviso in avisos]
        self.historial_cargando = False

    @rx.event
    def ir_a_aviso_del_historial(self, url: str):
        self.historial_abierto = False
        return rx.redirect(url)

    @rx.event
    def elegir_medida_limite(self, nombre: str):
        """Al elegir la medida, el formulario muestra los límites que ya tiene su sensor."""
        self.medida_limite = nombre
        self.mensaje_limite = ""
        tipo = next((clave for clave, etiqueta, *_ in SENSORES if etiqueta == nombre), "")
        sector = self.sector_seleccionado
        self.limite_bajo = sector.get(f"low_{tipo}", "")
        self.limite_alto = sector.get(f"high_{tipo}", "")

    @rx.event
    def actualizar_limite_bajo(self, valor: str):
        self.limite_bajo = valor

    @rx.event
    def actualizar_limite_alto(self, valor: str):
        self.limite_alto = valor

    @rx.event
    async def guardar_limites(self):
        tipo = next((clave for clave, etiqueta, *_ in SENSORES if etiqueta == self.medida_limite), "")
        sensor_id = self.sector_seleccionado.get(f"sensor_id_{tipo}", "") if tipo else ""
        if not sensor_id:
            self.mensaje_limite = "Elige una medida que tenga sensor en este sector."
            return
        try:
            bajo, alto = leer_limite(self.limite_bajo), leer_limite(self.limite_alto)
        except ValueError as error:
            self.mensaje_limite = str(error)
            return
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        try:
            await asyncio.to_thread(consultas.cambiar_umbrales, auth._usuario_id, int(sensor_id), bajo, alto)
        except (ValueError, PermissionError) as error:
            self.mensaje_limite = str(error)
            return
        except SQLAlchemyError:
            logger.exception("No se pudieron guardar los límites.")
            self.mensaje_limite = "No se pudieron guardar los límites. Comprueba la conexión e inténtalo de nuevo."
            return
        await self._recargar_datos(auth._usuario_id)
        self.mensaje_limite = "Límites guardados: los avisos nuevos ya los usan."

    @rx.event
    def actualizar_clave_aparato(self, valor: str):
        self.clave_aparato = valor

    @rx.event
    async def conectar_aparato(self):
        """Guarda en el sector la clave que muestra el aparato (p. ej. scripts/sensor_manual.py)."""
        if not self.sector_seleccionado:
            self.mensaje_aparato = "Selecciona un sector antes de conectar el sensor."
            return
        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        try:
            await asyncio.to_thread(
                consultas.vincular_aparato,
                auth._usuario_id,
                int(self.sector_id_seleccionado),
                self.clave_aparato,
            )
        except (ValueError, PermissionError) as error:
            self.mensaje_aparato = str(error)
            return
        except SQLAlchemyError:
            logger.exception("No se pudo conectar el sensor.")
            self.mensaje_aparato = (
                "No se pudo conectar el sensor. Comprueba la conexión e inténtalo de nuevo."
            )
            return
        self.clave_aparato = ""
        self.mensaje_aparato = (
            "Sensor conectado: ya puede enviar las medidas de este sector. "
            "La clave anterior ha dejado de valer."
        )

    @rx.event
    async def agregar_sensor(self, tipo: str):
        tipo = next(
            (clave for clave, nombre, *_ in SENSORES if nombre == tipo),
            tipo,
        )
        if tipo not in {sensor[0] for sensor in SENSORES}:
            self.mensaje_sensor = "Selecciona un tipo de sensor válido."
            return
        if not self.sector_seleccionado:
            self.mensaje_sensor = "Selecciona un sector antes de añadir sensores."
            return
        if self.sector_seleccionado.get(f"has_{tipo}") == "yes":
            self.mensaje_sensor = "Ese sector ya tiene este tipo de sensor."
            return

        auth = await self.get_state(AuthState)
        if auth._usuario_id is None:
            return rx.redirect("/login")
        try:
            await asyncio.to_thread(
                consultas.crear_sensor,
                auth._usuario_id,
                int(self.sector_id_seleccionado),
                tipo,
            )
        except (ValueError, PermissionError) as error:
            self.mensaje_sensor = str(error)
            return
        except SQLAlchemyError:
            logger.exception("No se pudo guardar el sensor.")
            self.mensaje_sensor = (
                "No se pudo guardar el sensor. Comprueba la conexión e inténtalo de nuevo."
            )
            return
        await self._recargar_datos(auth._usuario_id)
        self.mensaje_sensor = "Sensor guardado; aparecerá sin lectura hasta que envíe datos."
