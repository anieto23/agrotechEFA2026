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


def _normalizar(texto: str) -> str:
    texto = (
        unicodedata.normalize("NFKD", texto)
        .encode("ascii", "ignore")
        .decode("ascii")
        .casefold()
    )
    texto = " ".join(texto.split())
    if texto.startswith("provincia de "):
        texto = texto[len("provincia de "):]
    elif texto.startswith("provincia "):
        texto = texto[len("provincia "):]
    return texto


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


@lru_cache(maxsize=256)
def buscar_coordenadas(municipio: str, provincia: str) -> tuple[float, float]:
    municipio = municipio.strip()
    provincia = provincia.strip()
    if not municipio or not provincia:
        raise ErrorMeteorologia("La parcela necesita municipio y provincia para consultar el tiempo.")

    datos = _obtener_json(
        URL_GEOCODING,
        {
            "name": municipio,
            "count": 10,
            "language": "es",
            "format": "json",
            "countryCode": "ES",
        },
    )
    resultados = datos.get("results") or []
    if not isinstance(resultados, list):
        raise ErrorMeteorologia("No se pudo interpretar la ubicación del municipio.")

    municipio_buscado = _normalizar(municipio)
    provincia_buscada = _normalizar(provincia)
    coincidencias = [
        resultado
        for resultado in resultados
        if isinstance(resultado, dict)
        and _normalizar(str(resultado.get("name", ""))) == municipio_buscado
        and provincia_buscada
        in {
            _normalizar(str(resultado.get("admin1", ""))),
            _normalizar(str(resultado.get("admin2", ""))),
        }
    ]
    if not coincidencias:
        raise ErrorMeteorologia(
            f"No se encontró «{municipio}, {provincia}». Comprueba el municipio y la provincia."
        )

    coincidencias.sort(key=lambda resultado: resultado.get("population") or 0, reverse=True)
    try:
        latitud = float(coincidencias[0]["latitude"])
        longitud = float(coincidencias[0]["longitude"])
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


def obtener_meteorologia_actual(municipio: str, provincia: str) -> dict[str, str]:
    """Devuelve condiciones actuales con valores listos para mostrar en el panel."""
    latitud, longitud = buscar_coordenadas(municipio, provincia)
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
    }
