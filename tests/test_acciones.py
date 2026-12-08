"""Órdenes a distancia (regar, ventilar...) y automatización de los sectores."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from agrotechEFA2026.api import api
from agrotechEFA2026.db import consultas as c
from agrotechEFA2026.db import acciones as a
from agrotechEFA2026.db.acciones import accion_correctora, acciones_posibles
from agrotechEFA2026.db.models import Action, Alert, Sector, Sensor

AGRICULTOR, TECNICO = 1, 2  # ids que crea el seed
INVERNADERO, AGUACATES = 1, 2  # parcelas del seed
SUELO, TEMPERATURA = 3, 1  # sensores del sector del invernadero (suelo: umbral bajo 40 %)


@pytest.fixture
def cliente():
    return TestClient(api)


def _ver_sensor(motor, sector_id: int, hace_segundos: float | None = 0) -> None:
    """Apunta cuándo habló por última vez el sensor del sector (None: nunca)."""
    with Session(motor) as s:
        sector = s.get(Sector, sector_id)
        sector.device_seen_at = (
            None if hace_segundos is None else datetime.now(timezone.utc) - timedelta(seconds=hace_segundos)
        )
        s.add(sector)
        s.commit()


@pytest.fixture(autouse=True)
def sensores_conectados(request):
    """En casi todos los tests el sensor de cada sector acaba de hablar con la app."""
    if "motor" not in request.fixturenames and "claves" not in request.fixturenames:
        return
    motor = request.getfixturevalue("motor")
    with Session(motor) as s:
        ids = s.exec(select(Sector.id)).all()
    for sector_id in ids:
        _ver_sensor(motor, sector_id)


def _sector(motor, sensor_id: int) -> int:
    with Session(motor) as s:
        return s.get(Sensor, sensor_id).sector_id


def _enviar(cliente, claves, sensor_id, valor):
    return cliente.post(
        f"/api/sensors/{sensor_id}/data", json={"value": valor}, headers={"X-API-Key": claves[str(sensor_id)]}
    )


def _acciones(motor) -> list[Action]:
    with Session(motor) as s:
        return s.exec(select(Action).order_by(Action.id)).all()


# ---------- Qué orden corrige cada medida ----------

@pytest.mark.parametrize(
    ("tipo_parcela", "medida", "aviso", "orden"),
    [
        ("indoor", "soil_moisture", "LOW", "irrigation"),
        ("indoor", "soil_moisture", "HIGH", None),  # la tierra mojada no se seca a voluntad
        ("indoor", "temperature", "LOW", "heating"),
        ("indoor", "temperature", "HIGH", "ventilation"),
        ("indoor", "air_humidity", "LOW", "misting"),
        ("indoor", "light", "LOW", "lighting"),
        ("indoor", "light", "HIGH", "shading"),
        ("indoor", "ph", "LOW", None),  # el pH no se corrige a distancia
        ("outdoor", "soil_moisture", "LOW", "irrigation"),
        ("outdoor", "temperature", "HIGH", None),  # en el campo no se puede enfriar
        ("outdoor", "light", "HIGH", "shading"),
    ],
)
def test_orden_que_corrige_cada_aviso(tipo_parcela, medida, aviso, orden):
    assert accion_correctora(tipo_parcela, medida, aviso) == orden


def test_botones_segun_tipo_de_parcela():
    assert acciones_posibles("indoor", "temperature") == ["heating", "ventilation"]
    assert acciones_posibles("outdoor", "temperature") == []
    assert acciones_posibles("outdoor", "soil_moisture") == ["irrigation"]
    assert acciones_posibles("indoor", "ph") == []


# ---------- Órdenes desde la app ----------

def test_orden_de_un_sector_no_se_repite_mientras_siga_en_marcha(motor):
    sector = _sector(motor, SUELO)
    c.crear_accion(AGRICULTOR, INVERNADERO, "irrigation", 10, sector_id=sector)

    with pytest.raises(ValueError, match="Ya hay una orden igual"):
        c.crear_accion(AGRICULTOR, INVERNADERO, "irrigation", 10, sector_id=sector)
    # Otra orden distinta sí
    assert c.crear_accion(AGRICULTOR, INVERNADERO, "heating", 5, sector_id=sector).status == "pending"


def test_orden_con_sector_de_otra_parcela_no_vale(motor):
    with pytest.raises(ValueError, match="no es de esta parcela"):
        c.crear_accion(AGRICULTOR, AGUACATES, "irrigation", 10, sector_id=_sector(motor, SUELO))


@pytest.mark.parametrize(
    ("primera", "contraria"),
    [("heating", "ventilation"), ("ventilation", "heating"), ("misting", "ventilation"), ("lighting", "shading")],
)
def test_no_se_mandan_ordenes_contrarias_a_la_vez(motor, primera, contraria):
    sector = _sector(motor, SUELO)
    c.crear_accion(AGRICULTOR, INVERNADERO, primera, 10, sector_id=sector)

    with pytest.raises(ValueError, match="Cancélala primero"):
        c.crear_accion(AGRICULTOR, INVERNADERO, contraria, 10, sector_id=sector)
    # Regar no choca con nada
    assert c.crear_accion(AGRICULTOR, INVERNADERO, "irrigation", 10, sector_id=sector).status == "pending"


def test_al_cancelar_se_puede_mandar_la_contraria(motor):
    sector = _sector(motor, SUELO)
    calentar = c.crear_accion(AGRICULTOR, INVERNADERO, "heating", 10, sector_id=sector)

    cancelada = c.cancelar_accion(AGRICULTOR, calentar.id)

    assert cancelada.status == "cancelled" and cancelada.done_at is not None
    assert c.crear_accion(AGRICULTOR, INVERNADERO, "ventilation", 10, sector_id=sector).status == "pending"


def test_solo_el_agricultor_cancela_y_solo_ordenes_sin_terminar(cliente, claves, motor):
    orden = c.crear_accion(AGRICULTOR, INVERNADERO, "irrigation", 10, sector_id=_sector(motor, SUELO))

    with pytest.raises(PermissionError):
        c.cancelar_accion(TECNICO, orden.id)
    cliente.patch(f"/api/actions/{orden.id}", json={"status": "done"}, headers={"X-API-Key": claves[str(SUELO)]})
    with pytest.raises(ValueError, match="ya ha terminado"):
        c.cancelar_accion(AGRICULTOR, orden.id)
    with pytest.raises(ValueError, match="no existe"):
        c.cancelar_accion(AGRICULTOR, 999)


def test_orden_cancelada_desaparece_del_aparato_y_no_se_puede_terminar(cliente, claves, motor):
    clave = {"X-API-Key": claves[str(SUELO)]}
    orden = c.crear_accion(AGRICULTOR, INVERNADERO, "irrigation", 10, sector_id=_sector(motor, SUELO))
    cliente.patch(f"/api/actions/{orden.id}", json={"status": "running"}, headers=clave)

    c.cancelar_accion(AGRICULTOR, orden.id)

    assert cliente.get("/api/device/actions", headers=clave).json() == []
    assert cliente.patch(f"/api/actions/{orden.id}", json={"status": "done"}, headers=clave).status_code == 409


def test_sin_sensor_conectado_no_se_mandan_ordenes(motor):
    sector = _sector(motor, SUELO)
    _ver_sensor(motor, sector, hace_segundos=None)
    with pytest.raises(ValueError, match="no está conectado"):
        c.crear_accion(AGRICULTOR, INVERNADERO, "misting", 10, sector_id=sector)

    _ver_sensor(motor, sector, hace_segundos=a.SEGUNDOS_CONECTADO + 5)  # habló hace demasiado
    with pytest.raises(ValueError, match="no está conectado"):
        c.crear_accion(AGRICULTOR, INVERNADERO, "misting", 10, sector_id=sector)

    _ver_sensor(motor, sector, hace_segundos=5)
    assert c.crear_accion(AGRICULTOR, INVERNADERO, "misting", 10, sector_id=sector).status == "pending"


def test_aparato_que_pregunta_queda_conectado(cliente, claves, motor):
    sector = _sector(motor, SUELO)
    _ver_sensor(motor, sector, hace_segundos=None)

    cliente.get("/api/device/actions", headers={"X-API-Key": claves[str(SUELO)]})

    with Session(motor) as s:
        assert a.sensor_conectado(s.get(Sector, sector))


def test_orden_que_nadie_recoge_caduca_y_deja_mandar_otra(motor):
    sector = _sector(motor, SUELO)
    orden = c.crear_accion(AGRICULTOR, INVERNADERO, "misting", 10, sector_id=sector)
    with Session(motor) as s:
        guardada = s.get(Action, orden.id)
        guardada.created_at = datetime.now(timezone.utc) - timedelta(minutes=a.MINUTOS_CADUCA_PENDIENTE + 1)
        s.add(guardada)
        s.commit()

    [vista] = c.acciones_sector(AGRICULTOR, sector)

    assert vista.status == "expired" and vista.done_at is not None
    assert c.crear_accion(AGRICULTOR, INVERNADERO, "misting", 10, sector_id=sector).status == "pending"


def test_orden_en_marcha_caduca_si_pasa_su_duracion_y_el_margen(motor):
    sector = _sector(motor, SUELO)
    orden = c.crear_accion(AGRICULTOR, INVERNADERO, "irrigation", 10, sector_id=sector)
    ahora = datetime.now(timezone.utc)
    with Session(motor) as s:
        guardada = s.get(Action, orden.id)
        guardada.status, guardada.started_at = "running", ahora
        s.add(guardada)
        s.commit()
        a.caducar_ordenes(s, sector, ahora + timedelta(minutes=10 + a.MINUTOS_MARGEN_EN_MARCHA - 1))
        assert s.get(Action, orden.id).status == "running"  # aún le da tiempo
        a.caducar_ordenes(s, sector, ahora + timedelta(minutes=10 + a.MINUTOS_MARGEN_EN_MARCHA + 1))
        assert s.get(Action, orden.id).status == "expired"


def test_luces_solo_en_interior(claves):
    assert c.crear_accion(AGRICULTOR, INVERNADERO, "lighting").type == "lighting"
    with pytest.raises(ValueError):
        c.crear_accion(AGRICULTOR, AGUACATES, "lighting")


def test_solo_el_agricultor_cambia_la_automatizacion(motor):
    sector = _sector(motor, SUELO)

    assert c.cambiar_automatizacion(AGRICULTOR, sector, True).automation
    with pytest.raises(PermissionError):
        c.cambiar_automatizacion(TECNICO, sector, False)


def test_ultimas_acciones_del_sector_de_la_mas_nueva(motor):
    sector = _sector(motor, SUELO)
    c.crear_accion(AGRICULTOR, INVERNADERO, "irrigation", 10, sector_id=sector)
    c.crear_accion(AGRICULTOR, INVERNADERO, "heating", 5, sector_id=sector)

    assert [a.type for a in c.acciones_sector(AGRICULTOR, sector)] == ["heating", "irrigation"]


# ---------- Automatización ----------

def test_sin_automatizacion_el_aviso_no_manda_ordenes(cliente, claves, motor):
    _enviar(cliente, claves, SUELO, 20.0)

    assert _acciones(motor) == []


def test_con_automatizacion_la_tierra_seca_manda_regar_una_vez(cliente, claves, motor):
    c.cambiar_automatizacion(AGRICULTOR, _sector(motor, SUELO), True)

    _enviar(cliente, claves, SUELO, 20.0)
    _enviar(cliente, claves, SUELO, 19.0)  # sigue seca: mismo aviso, no otra orden

    [orden] = _acciones(motor)
    assert (orden.type, orden.origin, orden.status, orden.sector_id) == (
        "irrigation", "auto", "pending", _sector(motor, SUELO)
    )
    with Session(motor) as s:
        assert len(s.exec(select(Alert)).all()) == 1  # el aviso queda en el historial


def test_automatizacion_no_lleva_la_contraria_al_agricultor(cliente, claves, motor):
    sector = _sector(motor, TEMPERATURA)
    with Session(motor) as s:
        sensor = s.get(Sensor, TEMPERATURA)
        sensor.threshold_high = 30.0
        s.add(sensor)
        s.commit()
    c.cambiar_automatizacion(AGRICULTOR, sector, True)
    c.crear_accion(AGRICULTOR, INVERNADERO, "heating", 10, sector_id=sector)

    _enviar(cliente, claves, TEMPERATURA, 35.0)  # hace calor, pero el agricultor está calentando

    assert [a.type for a in _acciones(motor)] == ["heating"]


def test_automatizacion_no_hace_nada_con_la_tierra_encharcada(cliente, claves, motor):
    with Session(motor) as s:
        sensor = s.get(Sensor, SUELO)
        sensor.threshold_high = 70.0
        s.add(sensor)
        s.commit()
    c.cambiar_automatizacion(AGRICULTOR, _sector(motor, SUELO), True)

    _enviar(cliente, claves, SUELO, 90.0)

    assert _acciones(motor) == []


# ---------- El aparato recoge y cumple las órdenes ----------

def test_aparato_recoge_sus_ordenes_y_avisa_al_empezar_y_terminar(cliente, claves, motor):
    clave = {"X-API-Key": claves[str(SUELO)]}
    orden = c.crear_accion(AGRICULTOR, INVERNADERO, "irrigation", 10, sector_id=_sector(motor, SUELO))

    pendientes = cliente.get("/api/device/actions", headers=clave).json()
    assert pendientes == [{"id": orden.id, "type": "irrigation", "duration_min": 10, "status": "pending"}]

    assert cliente.patch(f"/api/actions/{orden.id}", json={"status": "running"}, headers=clave).status_code == 200
    # Sigue en la lista, ya en marcha: así el aparato sabe que no la han cancelado
    assert [o["status"] for o in cliente.get("/api/device/actions", headers=clave).json()] == ["running"]
    assert cliente.patch(f"/api/actions/{orden.id}", json={"status": "done"}, headers=clave).json()["status"] == "done"

    [guardada] = _acciones(motor)
    assert guardada.started_at is not None and guardada.done_at is not None


def test_aparato_no_puede_tocar_ordenes_de_otro_sector(cliente, claves, motor):
    orden = c.crear_accion(AGRICULTOR, INVERNADERO, "irrigation", 10, sector_id=_sector(motor, SUELO))
    otra_clave = {"X-API-Key": claves["5"]}  # aparato de la parcela «Aguacates»

    assert cliente.get("/api/device/actions", headers=otra_clave).json() == []
    respuesta = cliente.patch(f"/api/actions/{orden.id}", json={"status": "done"}, headers=otra_clave)
    assert respuesta.status_code == 401


@pytest.mark.parametrize(("cuerpo", "codigo"), [({"status": "pending"}, 422), ({"status": "running"}, 409)])
def test_cambios_de_estado_no_validos(cliente, claves, motor, cuerpo, codigo):
    clave = {"X-API-Key": claves[str(SUELO)]}
    orden = c.crear_accion(AGRICULTOR, INVERNADERO, "irrigation", 10, sector_id=_sector(motor, SUELO))
    cliente.patch(f"/api/actions/{orden.id}", json={"status": "done"}, headers=clave)

    # Volver a pendiente no existe; una orden terminada no puede volver a empezar
    assert cliente.patch(f"/api/actions/{orden.id}", json=cuerpo, headers=clave).status_code == codigo


def test_aparato_conoce_la_ultima_lectura_de_cada_sensor(cliente, claves):
    _enviar(cliente, claves, SUELO, 55.0)

    sensores = cliente.get("/api/device", headers={"X-API-Key": claves[str(SUELO)]}).json()["sensors"]

    assert next(x for x in sensores if x["sensor_id"] == SUELO)["value"] == 55.0
