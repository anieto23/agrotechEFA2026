from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from agrotechEFA2026.api import api
from agrotechEFA2026.db.consultas import (
    alertas_pendientes,
    alertas_pendientes_con_origen,
    datos_panel,
    generar_clave_sector,
    marcar_alerta_leida,
    ultimas_lecturas,
)
from agrotechEFA2026.db.models import Alert, Crop, CropRange, SensorData

SUELO = 3  # humedad del suelo del invernadero, umbral bajo 40 %
TEMPERATURA = 1
PH = 13


@pytest.fixture
def cliente():
    return TestClient(api)


def _enviar(cliente, claves, sensor_id=SUELO, clave=None, **cuerpo):
    cuerpo.setdefault("value", 55.0)
    cabeceras = {"X-API-Key": claves[str(sensor_id)] if clave is None else clave}
    return cliente.post(f"/api/sensors/{sensor_id}/data", json=cuerpo, headers=cabeceras)


def test_guarda_la_lectura_del_simulador(cliente, claves, motor):
    # Mismo formato que envía scripts/gen_sample_data.py
    cuerpo = {"sensor_id": SUELO, "timestamp": "2026-10-26T13:34:56+01:00", "type": "soil_moisture",
              "value": 55.0, "unit": "%"}
    r = _enviar(cliente, claves, **cuerpo)
    assert r.status_code == 201, r.text
    assert r.json()["alert"] is None
    assert r.json()["timestamp"].startswith("2026-10-26T12:34:56")  # pasada a UTC
    with Session(motor) as s:
        assert s.exec(select(SensorData)).one().value == 55.0


@pytest.mark.parametrize("value", [0.0, 14.0])
def test_guarda_ph_en_los_limites_de_la_escala_sin_inventar_optimos(cliente, claves, value):
    respuesta = _enviar(cliente, claves, sensor_id=PH, type="ph", unit="pH", value=value)

    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["alert"] is None


def test_ph_sin_umbral_ni_fuente_queda_sin_rango_y_no_alerta(cliente, claves):
    respuesta = _enviar(cliente, claves, sensor_id=PH, type="ph", unit="pH", value=6.5)

    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["alert"] is None
    ph = next(estado for estado in ultimas_lecturas(1, 1) if estado.type == "ph")
    assert ph.status == "no_range"


@pytest.mark.parametrize("value", [-0.1, 14.1])
def test_rechaza_ph_fuera_de_la_escala(cliente, claves, value):
    respuesta = _enviar(cliente, claves, sensor_id=PH, type="ph", unit="pH", value=value)

    assert respuesta.status_code == 422


def test_lectura_baja_crea_alerta_una_sola_vez(cliente, claves, motor):
    primera = _enviar(cliente, claves, value=31.5).json()["alert"]
    assert primera["type"] == "LOW"
    assert primera["message"] == "Humedad del suelo 31.5 %, por debajo de lo recomendado (mínimo 40 %)"
    assert _enviar(cliente, claves, value=30.0).json()["alert"]["type"] == "LOW"
    with Session(motor) as s:
        assert len(s.exec(select(Alert)).all()) == 1  # no se repite mientras no se resuelva


def test_alerta_alta_con_rango_completo(cliente, claves, motor):
    with Session(motor) as s:
        tomate = s.exec(select(Crop).where(Crop.name == "tomate")).one()
        # Rango de prueba, no es un dato agronómico
        s.add(CropRange(crop_id=tomate.id, type="temperature", optimal_min=15, optimal_max=30, source="test"))
        s.commit()
    alerta = _enviar(cliente, claves, sensor_id=TEMPERATURA, value=35.0).json()["alert"]
    assert alerta == {"type": "HIGH", "message": "Temperatura 35 ºC, por encima de lo recomendado (15-30 ºC)"}


def test_sin_fecha_usa_la_hora_actual(cliente, claves):
    r = _enviar(cliente, claves)
    hora = datetime.fromisoformat(r.json()["timestamp"].replace("Z", "+00:00"))
    assert abs(datetime.now(timezone.utc) - hora) < timedelta(minutes=1)


@pytest.mark.parametrize(
    "cambios, codigo",
    [
        ({"clave": "falsa"}, 401),
        ({"clave": ""}, 401),
        ({"sensor_id": 999, "clave": "x"}, 404),
        ({"value": 150.0}, 422),  # humedad por encima del 100 %
        ({"value": "mucha"}, 422),
        ({"type": "temperature"}, 422),  # el sensor 3 mide humedad del suelo
        ({"unit": "ºC"}, 422),
        ({"timestamp": "2099-01-01T00:00:00Z"}, 422),
        ({"timestamp": "ayer"}, 422),
    ],
)
def test_rechaza_lecturas_malas(cliente, claves, motor, cambios, codigo):
    r = _enviar(cliente, claves, **cambios)
    assert r.status_code == codigo
    assert isinstance(r.json()["detail"], str)  # siempre un texto, como pide el contrato
    with Session(motor) as s:
        assert s.exec(select(SensorData)).all() == []


def test_clave_de_otra_parcela_no_vale(cliente, claves):
    # La clave del sensor 5 es de la parcela «Aguacates», no del invernadero
    assert _enviar(cliente, claves, clave=claves["5"]).status_code == 401


def test_clave_nueva_del_sector_sustituye_a_la_vieja(cliente, claves):
    nueva = generar_clave_sector(1, 1)  # agricultor, sector del invernadero
    assert _enviar(cliente, claves, clave=nueva).status_code == 201
    assert _enviar(cliente, claves).status_code == 401  # la del seed ya no vale


def test_sensor_id_del_cuerpo_distinto_al_de_la_direccion(cliente, claves):
    r = cliente.post(f"/api/sensors/{SUELO}/data", json={"sensor_id": TEMPERATURA, "value": 20},
                     headers={"X-API-Key": claves[str(SUELO)]})
    assert r.status_code == 422


# ---------- Avisos: vistos y resueltos ----------

AGRICULTOR, TECNICO = 1, 2  # ids que crea el seed


def _alertas(motor):
    with Session(motor) as s:
        return s.exec(select(Alert).order_by(Alert.id)).all()


def test_aviso_se_resuelve_solo_cuando_la_medida_vuelve_a_lo_normal(cliente, claves, motor):
    _enviar(cliente, claves, value=31.5)  # tierra seca
    assert [a.id for a in alertas_pendientes(AGRICULTOR)]

    _enviar(cliente, claves, value=55.0)  # se ha regado

    [alerta] = _alertas(motor)
    assert alerta.resolved and alerta.acknowledged
    assert alerta.resolved_at is not None  # el historial muestra cuándo se arregló
    assert alertas_pendientes(AGRICULTOR) == []
    assert datos_panel(AGRICULTOR).alertas == []  # el sector deja de estar marcado


def test_aviso_visto_sale_de_la_lista_pero_no_se_repite_mientras_siga_el_problema(cliente, claves, motor):
    _enviar(cliente, claves, value=31.5)
    alerta_id = _alertas(motor)[0].id

    marcar_alerta_leida(AGRICULTOR, alerta_id)
    _enviar(cliente, claves, value=30.0)  # sigue seca

    assert len(_alertas(motor)) == 1  # no se crea otro igual
    assert alertas_pendientes_con_origen(AGRICULTOR) == []  # fuera de la lista
    [abierta] = datos_panel(AGRICULTOR).alertas
    assert abierta.seen  # pero el sector sigue marcado hasta que se arregle


def test_tras_resolverse_un_problema_nuevo_crea_otro_aviso(cliente, claves, motor):
    _enviar(cliente, claves, value=31.5)
    _enviar(cliente, claves, value=55.0)
    _enviar(cliente, claves, value=20.0)

    alertas = _alertas(motor)
    assert [a.resolved for a in alertas] == [True, False]
    assert [a.id for a in alertas_pendientes(AGRICULTOR)] == [alertas[1].id]


def test_de_bajo_a_alto_se_resuelve_el_bajo(cliente, claves, motor):
    with Session(motor) as s:
        tomate = s.exec(select(Crop).where(Crop.name == "tomate")).one()
        # Rango de prueba, no es un dato agronómico
        s.add(CropRange(crop_id=tomate.id, type="temperature", optimal_min=15, optimal_max=30, source="test"))
        s.commit()
    _enviar(cliente, claves, sensor_id=TEMPERATURA, value=10.0)
    _enviar(cliente, claves, sensor_id=TEMPERATURA, value=35.0)

    assert [(a.type, a.resolved) for a in _alertas(motor)] == [("LOW", True), ("HIGH", False)]


def test_tecnico_no_puede_quitar_avisos_del_agricultor(cliente, claves, motor):
    _enviar(cliente, claves, value=31.5)

    with pytest.raises(PermissionError):
        marcar_alerta_leida(TECNICO, _alertas(motor)[0].id)
