"""Consulta de condiciones actuales de Open-Meteo para un municipio español."""
from functools import lru_cache
import math
import unicodedata

import requests

URL_GEOCODING = "https://geocoding-api.open-meteo.com/v1/search"
URL_PRONOSTICO = "https://api.open-meteo.com/v1/forecast"
TIEMPO_ESPERA_SEGUNDOS = 5


class ErrorMeteorologia(ValueError):
    """Error legible para mostrar cuando no se puede consultar el tiempo."""


# Nombres de provincia que el geocodificador escribe distinto que el INE (bilingües o antiguos)
ALIAS_PROVINCIA = {
    "araba": "alava", "gipuzkoa": "guipuzcoa", "bizkaia": "vizcaya", "ourense": "orense",
    "girona": "gerona", "lleida": "lerida", "balears": "baleares", "alacant": "alicante",
    "castello": "castellon",
}
PREFIJOS_PROVINCIA = ("provincia de ", "provincia ", "ciudad autonoma de ")
ARTICULOS_PROVINCIA = ("las ", "la ", "los ", "el ", "a ", "illes ", "islas ")
# Capitales cuyo nombre no es el de su provincia; en las demás coinciden
CAPITALES = {
    "Araba/Álava": "Vitoria-Gasteiz", "Asturias": "Oviedo", "Bizkaia": "Bilbao",
    "Cantabria": "Santander", "Gipuzkoa": "Donostia/San Sebastián", "Illes Balears": "Palma",
    "La Rioja": "Logroño", "Las Palmas": "Las Palmas de Gran Canaria", "Navarra": "Pamplona/Iruña",
    "Alicante/Alacant": "Alicante/Alacant", "Castellón/Castelló": "Castelló de la Plana",
    "Valencia/València": "València",
}


def _normalizar(texto: str) -> str:
    texto = (
        unicodedata.normalize("NFKD", texto)
        .encode("ascii", "ignore")
        .decode("ascii")
        .casefold()
    )
    return " ".join(texto.split())


def _claves_provincia(texto: str) -> set[str]:
    """«Provincia de las Islas Baleares» e «Illes Balears» dan la misma clave: «baleares»."""
    claves = set()
    for parte in texto.split("/"):
        parte = _normalizar(parte)
        for prefijo in PREFIJOS_PROVINCIA:
            parte = parte.removeprefix(prefijo)
        for articulo in ARTICULOS_PROVINCIA:
            parte = parte.removeprefix(articulo)
        if parte:
            claves.add(ALIAS_PROVINCIA.get(parte, parte))
    return claves


def _obtener_json(url: str, parametros: dict) -> dict:
    try:
        respuesta = requests.get(url, params=parametros, timeout=TIEMPO_ESPERA_SEGUNDOS)
        respuesta.raise_for_status()
    except requests.RequestException as error:
        raise ErrorMeteorologia("No se pudo conectar con el servicio meteorológico.") from error
    try:
        datos = respuesta.json()
    except (requests.RequestException, ValueError) as error:
        raise ErrorMeteorologia("El servicio meteorológico devolvió una respuesta no válida.") from error
    if not isinstance(datos, dict) or datos.get("error"):
        raise ErrorMeteorologia("El servicio meteorológico devolvió una respuesta no válida.")
    return datos


def _prioridad(resultado: dict, nombres: set[str]) -> tuple[bool, bool, int]:
    # Primero el nombre exacto, luego los núcleos de población (no aeropuertos) y después los más poblados
    return (
        _normalizar(str(resultado.get("name", ""))) in nombres,
        str(resultado.get("feature_code", "")).startswith("PPL"),
        int(resultado.get("population") or 0),
    )


@lru_cache(maxsize=256)
def buscar_coordenadas(municipio: str, provincia: str) -> tuple[float, float]:
    municipio = municipio.strip()
    provincia = provincia.strip()
    if not municipio or not provincia:
        raise ErrorMeteorologia("La parcela necesita municipio y provincia para consultar el tiempo.")

    claves_provincia = _claves_provincia(provincia)
    # Los nombres bilingües del INE («Agurain/Salvatierra») se buscan por cada parte
    variantes = [parte.strip() for parte in municipio.split("/") if parte.strip()]
    nombres = {_normalizar(variante) for variante in variantes}
    coincidencias = []
    for variante in variantes:
        datos = _obtener_json(
            URL_GEOCODING,
            {
                "name": variante,
                "count": 10,
                "language": "es",
                "format": "json",
                "countryCode": "ES",
            },
        )
        resultados = datos.get("results") or []
        if not isinstance(resultados, list):
            raise ErrorMeteorologia("No se pudo interpretar la ubicación del municipio.")
        coincidencias.extend(
            resultado
            for resultado in resultados
            if isinstance(resultado, dict)
            and claves_provincia
            & (
                _claves_provincia(str(resultado.get("admin1", "")))
                | _claves_provincia(str(resultado.get("admin2", "")))
            )
        )
        if any(_prioridad(resultado, nombres)[0] for resultado in coincidencias):
            break
    if not coincidencias:
        raise ErrorMeteorologia(
            f"No se encontró «{municipio}, {provincia}». Comprueba el municipio y la provincia."
        )

    mejor = max(coincidencias, key=lambda resultado: _prioridad(resultado, nombres))
    try:
        latitud = float(mejor["latitude"])
        longitud = float(mejor["longitude"])
    except (KeyError, TypeError, ValueError) as error:
        raise ErrorMeteorologia("No se pudieron obtener las coordenadas del municipio.") from error
    if (
        not math.isfinite(latitud)
        or not math.isfinite(longitud)
        or not -90 <= latitud <= 90
        or not -180 <= longitud <= 180
    ):
        raise ErrorMeteorologia("Las coordenadas del municipio no son válidas.")
    return latitud, longitud


def _condicion(codigo: int) -> tuple[str, str]:
    if codigo == 0:
        return "Despejado", "☀️"
    if codigo in (1, 2):
        return "Parcialmente nublado", "🌤️"
    if codigo == 3:
        return "Nublado", "☁️"
    if codigo in (45, 48):
        return "Niebla", "🌫️"
    if codigo in (51, 53, 55, 56, 57):
        return "Llovizna", "🌧️"
    if codigo in (61, 63, 65, 66, 67, 80, 81, 82):
        return "Lluvia", "🌧️"
    if codigo in (71, 73, 75, 77, 85, 86):
        return "Nieve", "❄️"
    if codigo in (95, 96, 99):
        return "Tormenta", "⛈️"
    return f"Condición meteorológica ({codigo})", "🌡️"


def _coordenadas_con_respaldo(municipio: str, provincia: str) -> tuple[float, float, str]:
    """Coordenadas del municipio o, si el servicio no lo conoce, de la capital de su provincia.

    El texto devuelto explica la aproximación (vacío si son las del propio municipio).
    """
    try:
        return (*buscar_coordenadas(municipio, provincia), "")
    except ErrorMeteorologia as error:
        capital = CAPITALES.get(provincia.strip(), provincia.strip())
        if "No se encontró" not in str(error) or _normalizar(capital) == _normalizar(municipio):
            raise
        try:
            latitud, longitud = buscar_coordenadas(capital, provincia)
        except ErrorMeteorologia:
            raise error from None
        nombre_capital = capital.split("/")[0]
        return latitud, longitud, f"Tiempo aproximado de {nombre_capital}: el servicio no tiene datos de {municipio}."


def obtener_meteorologia_actual(municipio: str, provincia: str) -> dict[str, str]:
    """Devuelve condiciones actuales con valores listos para mostrar en el panel."""
    latitud, longitud, nota = _coordenadas_con_respaldo(municipio, provincia)
    datos = _obtener_json(
        URL_PRONOSTICO,
        {
            "latitude": latitud,
            "longitude": longitud,
            "current": (
                "temperature_2m,apparent_temperature,relative_humidity_2m,"
                "precipitation,weather_code,wind_speed_10m"
            ),
            "timezone": "auto",
        },
    )
    actual = datos.get("current")
    if not isinstance(actual, dict):
        raise ErrorMeteorologia("El servicio meteorológico no devolvió condiciones actuales.")
    try:
        temperatura = float(actual["temperature_2m"])
        sensacion = float(actual["apparent_temperature"])
        humedad = float(actual["relative_humidity_2m"])
        precipitacion = float(actual["precipitation"])
        velocidad_viento = float(actual["wind_speed_10m"])
        codigo = int(actual["weather_code"])
        hora = str(actual["time"])
    except (KeyError, TypeError, ValueError) as error:
        raise ErrorMeteorologia("El servicio meteorológico devolvió datos incompletos.") from error
    valores = (temperatura, sensacion, humedad, precipitacion, velocidad_viento)
    if not all(math.isfinite(valor) for valor in valores) or not hora:
        raise ErrorMeteorologia("El servicio meteorológico devolvió datos no válidos.")

    condicion, icono = _condicion(codigo)
    return {
        "temperatura": f"{temperatura:.1f}",
        "sensacion": f"{sensacion:.1f}",
        "humedad": f"{humedad:.0f}",
        "precipitacion": f"{precipitacion:.1f}",
        "viento": f"{velocidad_viento:.1f}",
        "condicion": condicion,
        "icono": icono,
        "actualizado": hora,
        "nota": nota,
    }
