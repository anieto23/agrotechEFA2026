"""Sensor manual: conectar su clave a un sector y enviar medidas escritas a mano."""
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from agrotechEFA2026.api import api
from agrotechEFA2026.db import consultas as c
from scripts import sensor_manual as sm

AGRICULTOR, TECNICO = 1, 2
SECTOR_INVERNADERO = 1
SUELO = 3


@pytest.fixture
def cliente():
    return TestClient(api)


def test_la_clave_se_guarda_y_no_cambia_al_volver_a_abrir(tmp_path):
    archivo = tmp_path / "sensor_manual.json"
    clave = sm.cargar_o_crear_clave(archivo)
    assert len(clave) >= c.CLAVE_APARATO_MIN
    assert sm.cargar_o_crear_clave(archivo) == clave
    assert sm.cargar_o_crear_clave(archivo, nueva=True) != clave


def test_archivo_de_clave_estropeado_crea_otra(tmp_path):
    archivo = tmp_path / "sensor_manual.json"
    archivo.write_text("no es json", encoding="utf-8")
    assert len(sm.cargar_o_crear_clave(archivo)) >= c.CLAVE_APARATO_MIN


@pytest.mark.parametrize("texto, valor", [("21,5", 21.5), (" 40 ", 40.0), ("6.8", 6.8)])
def test_leer_valor_admite_coma(texto, valor):
    assert sm.leer_valor(texto) == valor


def test_leer_valor_rechaza_texto():
    with pytest.raises(ValueError, match="número"):
        sm.leer_valor("mucho")


def test_la_lectura_tiene_el_formato_del_enunciado():
    ahora = datetime(2026, 12, 6, 10, 30, tzinfo=timezone.utc)
    lectura = sm.construir_lectura({"sensor_id": 3, "type": "soil_moisture", "unit": "%"}, 55.0, ahora)
    assert lectura == {
        "sensor_id": 3, "timestamp": "2026-12-06T10:30:00+00:00", "type": "soil_moisture", "value": 55.0, "unit": "%"
    }


def test_conectar_aparato_valida_la_clave_y_los_permisos(claves):
    with pytest.raises(ValueError, match="no es válida"):
        c.vincular_aparato(AGRICULTOR, SECTOR_INVERNADERO, "corta")
    with pytest.raises(ValueError, match="no es válida"):
        c.vincular_aparato(AGRICULTOR, SECTOR_INVERNADERO, "con espacios y ñ " * 3)
    with pytest.raises(PermissionError):
        c.vincular_aparato(TECNICO, SECTOR_INVERNADERO, "a" * 32)  # el técnico solo mira
    c.vincular_aparato(AGRICULTOR, SECTOR_INVERNADERO, "a" * 32)
    with pytest.raises(ValueError, match="otro sector"):
        c.vincular_aparato(AGRICULTOR, 2, "a" * 32)


def test_del_programa_a_agrotech(cliente, claves, monkeypatch):
    """Todo el recorrido: clave del programa → Agrotech → medida escrita a mano → aviso."""
    clave = "clave-del-sensor-manual-0123456789"

    def peticion(url, clave_enviada, cuerpo=None):  # el programa habla con la API de verdad
        ruta = url.split("8000", 1)[1]
        cabeceras = {"X-API-Key": clave_enviada}
        r = cliente.post(ruta, json=cuerpo, headers=cabeceras) if cuerpo else cliente.get(ruta, headers=cabeceras)
        return r.status_code, r.json()

    monkeypatch.setattr(sm, "_peticion", peticion)
    url = "http://127.0.0.1:8000"

    with pytest.raises(ValueError, match="Conectar aparato"):
        sm.pedir_aparato(url, clave)  # aún no está conectada

    c.vincular_aparato(AGRICULTOR, SECTOR_INVERNADERO, clave)
    aparato = sm.pedir_aparato(url, clave)
    assert (aparato["parcel_name"], aparato["sector_name"]) == ("Invernadero tomates", "Sector 1")
    suelo = next(s for s in aparato["sensors"] if s["type"] == "soil_moisture")
    assert suelo["sensor_id"] == SUELO

    assert sm.enviar_lectura(url, clave, sm.construir_lectura(suelo, 55.0)) == "Recibida: dentro de lo normal."
    assert "Aviso creado" in sm.enviar_lectura(url, clave, sm.construir_lectura(suelo, 20.0))  # umbral 40 %
    with pytest.raises(ValueError, match="fuera de rango"):
        sm.enviar_lectura(url, clave, sm.construir_lectura(suelo, 150.0))
    # La clave antigua del sector deja de valer
    with pytest.raises(ValueError):
        sm.enviar_lectura(url, claves[str(SUELO)], sm.construir_lectura(suelo, 55.0))


def test_api_device_sin_clave_o_con_clave_mala(cliente, claves):
    assert cliente.get("/api/device").status_code == 401
    assert cliente.get("/api/device", headers={"X-API-Key": "inventada"}).status_code == 401
    r = cliente.get("/api/device", headers={"X-API-Key": claves[str(SUELO)]})
    assert r.status_code == 200
    assert {s["type"] for s in r.json()["sensors"]} == {"temperature", "air_humidity", "soil_moisture", "light", "ph"}


def test_sin_app_en_marcha_lo_dice_claro(monkeypatch):
    def sin_conexion(*_args, **_kw):
        raise OSError("connection refused")

    monkeypatch.setattr(sm, "_peticion", sin_conexion)
    with pytest.raises(ValueError, match="en marcha"):
        sm.pedir_aparato("http://127.0.0.1:9", "x" * 32)


# ---------- Órdenes: el aparato de prueba hace de riego, calefacción, luces... ----------

def test_regar_sube_la_humedad_del_suelo_poco_a_poco():
    valores = {"soil_moisture": 30.0, "temperature": 22.0}

    assert sm.aplicar_minuto(valores, "irrigation") == {"soil_moisture": 33.0}  # solo el suelo


def test_ventilar_baja_temperatura_y_humedad_del_aire():
    assert sm.aplicar_minuto({"temperature": 30.0, "air_humidity": 80.0}, "ventilation") == {
        "temperature": 29.4, "air_humidity": 78.0,
    }


def test_la_orden_no_se_sale_del_rango_valido():
    assert sm.aplicar_minuto({"soil_moisture": 99.0}, "irrigation") == {"soil_moisture": 100.0}
    assert sm.aplicar_minuto({"light": 1000.0}, "shading") == {"light": 0}


def test_orden_sin_sensor_en_el_sector_no_cambia_nada():
    assert sm.aplicar_minuto({"ph": 6.5}, "irrigation") == {}


def test_el_aparato_para_las_ordenes_canceladas():
    en_marcha = [{"id": 1, "type": "irrigation"}, {"id": 2, "type": "heating"}]

    # Agrotech ya solo le manda la 2: la 1 la canceló el agricultor
    assert sm.ordenes_canceladas(en_marcha, [{"id": 2, "status": "running"}]) == [{"id": 1, "type": "irrigation"}]
    assert sm.ordenes_canceladas(en_marcha, [{"id": 1}, {"id": 2}]) == []


def test_sin_conexion_no_se_cancela_nada(monkeypatch):
    def sin_red(*args, **kwargs):
        raise OSError("sin conexión")

    monkeypatch.setattr(sm, "_peticion", sin_red)
    assert sm.pedir_ordenes("http://127.0.0.1:1", "clave") is None  # None, no lista vacía
