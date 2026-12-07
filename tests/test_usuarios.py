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


# ---------- Mi cuenta: nombre, foto y contraseña ----------

PNG_MINIMO = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def test_perfil_sin_nombre_ni_foto_usa_el_usuario(base_usuarios):
    cuenta = usuarios.registrar_usuario("huerto", "clave segura 123")

    perfil = usuarios.obtener_perfil(cuenta.id)

    assert perfil == usuarios.Perfil("huerto", "huerto", "")


def test_cambiar_nombre_limpia_espacios_y_vacio_vuelve_al_usuario(base_usuarios):
    cuenta = usuarios.registrar_usuario("huerto", "clave segura 123")

    assert usuarios.cambiar_nombre(cuenta.id, "  Ana   García ") == "Ana García"
    assert usuarios.obtener_perfil(cuenta.id).nombre == "Ana García"
    assert usuarios.cambiar_nombre(cuenta.id, "   ") == "huerto"
    # El usuario para entrar no cambia
    assert usuarios.autenticar_usuario("huerto", "clave segura 123").id == cuenta.id


def test_cambiar_nombre_rechaza_nombres_largos(base_usuarios):
    cuenta = usuarios.registrar_usuario("huerto", "clave segura 123")

    with pytest.raises(ValueError, match="como mucho"):
        usuarios.cambiar_nombre(cuenta.id, "a" * (usuarios.LONGITUD_MAXIMA_NOMBRE + 1))


def test_foto_valida_se_guarda_como_data_url_y_se_puede_quitar(base_usuarios):
    cuenta = usuarios.registrar_usuario("huerto", "clave segura 123")

    foto = usuarios.cambiar_foto(cuenta.id, PNG_MINIMO, "image/png")

    assert foto.startswith("data:image/png;base64,")
    assert usuarios.obtener_perfil(cuenta.id).foto == foto
    usuarios.quitar_foto(cuenta.id)
    assert usuarios.obtener_perfil(cuenta.id).foto == ""


@pytest.mark.parametrize(
    ("datos", "tipo", "mensaje"),
    [
        (PNG_MINIMO, "image/gif", "PNG, JPG o WebP"),
        (b"", "image/png", "vacío"),
        (b"<svg onload=alert(1)>", "image/png", "no parece una imagen"),
        (b"RIFF0000AVI ", "image/webp", "no parece una imagen"),
        (PNG_MINIMO + b"\x00" * usuarios.TAMANO_MAXIMO_FOTO, "image/png", "300 KB"),
    ],
    ids=["gif", "vacia", "svg-disfrazado", "webp-falso", "demasiado-grande"],
)
def test_foto_rechaza_archivos_no_validos(datos, tipo, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        usuarios.foto_a_data_url(datos, tipo)


def test_cambiar_password_pide_la_actual(base_usuarios):
    cuenta = usuarios.registrar_usuario("huerto", "clave segura 123")

    with pytest.raises(ValueError, match="actual no es correcta"):
        usuarios.cambiar_password(cuenta.id, "otra clave 999", "clave nueva 456")
    with pytest.raises(ValueError, match="entre 8 y 128"):
        usuarios.cambiar_password(cuenta.id, "clave segura 123", "corta")

    usuarios.cambiar_password(cuenta.id, "clave segura 123", "clave nueva 456")

    assert usuarios.autenticar_usuario("huerto", "clave nueva 456").id == cuenta.id
    with pytest.raises(ValueError):
        usuarios.autenticar_usuario("huerto", "clave segura 123")


def test_cuenta_borrada_da_un_error_claro(base_usuarios):
    with pytest.raises(ValueError, match="ya no existe"):
        usuarios.obtener_perfil(999)
