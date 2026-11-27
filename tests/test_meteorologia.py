import pytest
import requests

from agrotechEFA2026.services import meteorologia
from agrotechEFA2026.services.meteorologia import ErrorMeteorologia


class Respuesta:
    def __init__(self, datos):
        self.datos = datos

    def raise_for_status(self):
        return None

    def json(self):
        return self.datos


def test_obtener_meteorologia_actual_busca_el_municipio_en_su_provincia(monkeypatch):
    llamadas = []

    def get_falso(url, *, params, timeout):
        llamadas.append((url, params, timeout))
        if url == meteorologia.URL_GEOCODING:
            return Respuesta({
                "results": [
                    {
                        "name": "Motril",
                        "admin2": "Provincia de Málaga",
                        "latitude": 36.7,
                        "longitude": -4.4,
                        "population": 100000,
                    },
                    {
                        "name": "Motril",
                        "admin2": "Provincia de Granada",
                        "latitude": 36.75,
                        "longitude": -3.52,
                        "population": 60000,
                    },
                ]
            })
        return Respuesta({
            "current": {
                "temperature_2m": 23.4,
                "apparent_temperature": 24.1,
                "relative_humidity_2m": 61,
                "precipitation": 0.1,
                "weather_code": 61,
                "wind_speed_10m": 8.3,
                "time": "2026-11-27T13:00",
            }
        })

    monkeypatch.setattr(meteorologia.requests, "get", get_falso)
    meteorologia.buscar_coordenadas.cache_clear()

    resultado = meteorologia.obtener_meteorologia_actual("Motril", "Granada")

    assert resultado == {
        "temperatura": "23.4",
        "sensacion": "24.1",
        "humedad": "61",
        "precipitacion": "0.1",
        "viento": "8.3",
        "condicion": "Lluvia",
        "icono": "🌧️",
        "actualizado": "2026-11-27T13:00",
    }
    assert llamadas[1][1]["latitude"] == 36.75
    assert llamadas[1][1]["longitude"] == -3.52
    assert llamadas[0][1]["countryCode"] == "ES"
    meteorologia.buscar_coordenadas.cache_clear()


def test_no_consulta_el_tiempo_si_la_provincia_no_coincide(monkeypatch):
    def get_falso(url, *, params, timeout):
        return Respuesta({
            "results": [{
                "name": "Motril",
                "admin2": "Provincia de Málaga",
                "latitude": 36.7,
                "longitude": -4.4,
            }]
        })

    monkeypatch.setattr(meteorologia.requests, "get", get_falso)
    meteorologia.buscar_coordenadas.cache_clear()

    with pytest.raises(ErrorMeteorologia, match="Motril, Granada"):
        meteorologia.obtener_meteorologia_actual("Motril", "Granada")

    meteorologia.buscar_coordenadas.cache_clear()


def test_error_de_red_se_muestra_como_error_meteorologico(monkeypatch):
    def get_falso(url, *, params, timeout):
        raise requests.Timeout("timeout")

    monkeypatch.setattr(meteorologia.requests, "get", get_falso)
    meteorologia.buscar_coordenadas.cache_clear()

    with pytest.raises(ErrorMeteorologia, match="No se pudo conectar"):
        meteorologia.obtener_meteorologia_actual("Motril", "Granada")

    meteorologia.buscar_coordenadas.cache_clear()
