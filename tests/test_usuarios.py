from contextlib import contextmanager

import pytest
from sqlmodel import Session

from agrotechEFA2026.db import usuarios
from agrotechEFA2026.db.models import User
from agrotechEFA2026.db.session import crear_motor, crear_tablas


@pytest.fixture
def base_usuarios(monkeypatch):
    motor = crear_motor("sqlite://")
    crear_tablas(motor)

    @contextmanager
    def sesion_prueba():
        with Session(motor, expire_on_commit=False) as session:
            yield session

    monkeypatch.setattr(usuarios, "sesion", sesion_prueba)
    yield sesion_prueba
    motor.dispose()


def test_registro_guarda_hash_y_autentica_sin_devolverlo(base_usuarios):
    cuenta = usuarios.registrar_usuario(" Huerto ", "clave segura 123")

    assert cuenta.username == "huerto"
    assert cuenta.role == "farmer"
    assert not hasattr(cuenta, "password_hash")

    with base_usuarios() as session:
        usuario = session.get(User, cuenta.id)
        assert usuario is not None
        assert usuario.password_hash != "clave segura 123"

    assert usuarios.autenticar_usuario("HUERTO", "clave segura 123") == cuenta


def test_autenticacion_rechaza_credenciales_incorrectas(base_usuarios):
    usuarios.registrar_usuario("huerto", "clave segura 123")

    with pytest.raises(ValueError, match="Usuario o contraseña incorrectos"):
        usuarios.autenticar_usuario("huerto", "clave incorrecta")

    with pytest.raises(ValueError, match="Usuario o contraseña incorrectos"):
        usuarios.autenticar_usuario("desconocido", "clave segura 123")


def test_registro_rechaza_nombres_y_contrasenas_no_validos(base_usuarios):
    with pytest.raises(ValueError, match="entre 3 y 32"):
        usuarios.registrar_usuario("ab", "clave segura 123")

    with pytest.raises(ValueError, match="entre 8 y 128"):
        usuarios.registrar_usuario("huerto", "corta")


def test_registro_rechaza_usuario_duplicado_sin_distinguir_mayusculas(base_usuarios):
    usuarios.registrar_usuario("huerto", "clave segura 123")

    with pytest.raises(ValueError, match="ya está registrado"):
        usuarios.registrar_usuario("HUERTO", "otra clave segura 123")
