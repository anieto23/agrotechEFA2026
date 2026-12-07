import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlmodel import Session

from agrotechEFA2026.db import consultas
from agrotechEFA2026.db.models import Alert, Sensor, SensorData, Sector
from agrotechEFA2026.state.dashboard_state import (
    porcentaje_barra,
    reglas_automatizacion,
    tendencia,
    _mapear_aviso_historial,
    formatear_fecha_hora,
    CULTIVOS,
    leer_limite,
    texto_limites,
    _crear_parcela_dibujada,
    _crear_parcelas_demo,
    _crear_notificaciones_demo,
    _crear_sectores_demo,
    _cargar_datos_usuario,
    _iconos_cultivo_parcela,
    _nombre_cultivo,
    _agrupar_parcelas_por_ubicacion,
    _analizar_ruta_navegacion,
    _punto_en_poligono,
    _punto_interior_poligono,
    _ubicar_etiqueta_sector,
    _tamano_etiqueta,
    PUNTOS_CUADRICULA,
    ZOOM_MAXIMO,
    ZOOM_MINIMO,
    ZOOM_PASO,
    agregar_sectores_a_parcela,
    calcular_medias,
    calcular_superficie_sector,
    calcular_zoom,
    construir_contorno,
    dividir_sector,
    eliminar_parcela_de_datos,
    eliminar_sector_de_datos,
    _crear_sector_inicial_parcela,
    OPCION_DIVIDIR_SECTORES,
    OPCION_SECTOR_UNICO,
    reemplazar_geometria_sector,
    validar_paso_creacion_parcela,
    PASO_CONTORNO,
    PASO_DATOS,
    PASO_SECTORES,
    PASO_SUPERFICIE,
    PASO_TIPO,
    TIPO_EXTERIOR,
    TIPO_INTERIOR,
    recortar_sector_dibujado,
)


@pytest.mark.parametrize(
    ("ruta", "esperada"),
    [
        ("/", ("panel",)),
        ("/nueva-parcela/3", ("creacion", "3")),
        ("/parcelas/12", ("parcela", "12")),
        ("/parcelas/12/sectores/4", ("sector", "12", "4")),
        ("/dibujar-sectores/12", ("dibujo", "12")),
        (
            "/redimensionar-sector/12/4",
            ("redimensionar", "12", "4"),
        ),
    ],
)
def test_analiza_rutas_de_navegacion_validas(ruta, esperada):
    assert _analizar_ruta_navegacion(ruta) == esperada


@pytest.mark.parametrize(
    "ruta",
    [
        "/ruta-desconocida",
        "/parcelas",
        "/parcelas/12/sectores",
        "/parcelas/12/otro/4",
    ],
)
def test_rechaza_rutas_de_navegacion_desconocidas(ruta):
    assert _analizar_ruta_navegacion(ruta) is None


@pytest.mark.parametrize(
    ("nombre", "municipio", "provincia", "esperado"),
    [
        ("", "Motril", "Granada", "Escribe un nombre para la parcela."),
        ("Huerto", "", "Granada", "Elige un municipio de la lista de Granada."),
        ("Huerto", "Motril", "", "Elige la provincia de la parcela."),
        ("Huerto", "Motril", "Grenada", "Elige la provincia de la parcela."),
        ("Huerto", "Motril", "Almería", "Elige un municipio de la lista de Almería."),
    ],
)
def test_paso_datos_parcela_exige_nombre_y_ubicacion_oficial(
    nombre, municipio, provincia, esperado
):
    assert validar_paso_creacion_parcela(
        PASO_DATOS, nombre, municipio, provincia, "100"
    ) == esperado


@pytest.mark.parametrize("superficie", ["", "abc", "0", "-2", "nan", "inf"])
def test_paso_superficie_rechaza_valores_no_validos(superficie):
    assert validar_paso_creacion_parcela(
        PASO_SUPERFICIE, "Huerto", "Motril", "Granada", superficie
    ) != ""


def test_pasos_datos_y_superficie_aceptan_datos_validos():
    assert validar_paso_creacion_parcela(
        PASO_DATOS, "Huerto", "Motril", "Granada", "100"
    ) == ""
    assert validar_paso_creacion_parcela(
        PASO_SUPERFICIE, "Huerto", "Motril", "Granada", "100"
    ) == ""


@pytest.mark.parametrize(("tipo", "esperado"), [
    (TIPO_INTERIOR, ""),
    (TIPO_EXTERIOR, ""),
    ("", "Elige interior (invernadero) o exterior (campo)."),  # aún no ha pulsado ninguna tarjeta
    ("Garaje", "Elige interior (invernadero) o exterior (campo)."),
])
def test_primer_paso_exige_elegir_interior_o_exterior(tipo, esperado):
    assert validar_paso_creacion_parcela(
        PASO_TIPO, "", "", "", "", tipo_parcela=tipo
    ) == esperado


def test_adaptador_carga_datos_y_alertas_pendientes_desde_la_base(claves, motor):
    ahora = datetime.now(timezone.utc)
    with Session(motor) as session:
        sensor = session.get(Sensor, 3)
        assert sensor is not None
        sector = session.get(Sector, sensor.sector_id)
        assert sector is not None
        session.add(SensorData(sensor_id=sensor.id, timestamp=ahora, value=30))
        alerta = Alert(
            sensor_id=sensor.id,
            timestamp=ahora,
            type="HIGH",
            message="Humedad fuera del umbral",
        )
        session.add(alerta)
        session.commit()
        sector_id = str(sector.id)
        parcela_id = str(sector.parcel_id)
        alerta_id = str(alerta.id)

    parcelas, sectores, cultivos, notificaciones = _cargar_datos_usuario(1)

    assert len(parcelas) == 3
    assert {cultivo["name"] for cultivo in cultivos} == {
        "Tomate",
        "Aguacate",
        "Mango",
        "Chirimoya",
    }
    sector_cargado = next(sector for sector in sectores if sector["id"] == sector_id)
    assert sector_cargado["soil_moisture"] == "30"
    assert sector_cargado["alert_severity"] == "danger"
    assert sector_cargado["alert_message"] == "Humedad fuera del umbral"

    alerta_cargada = next(
        alerta for alerta in notificaciones if alerta["id"] == alerta_id
    )
    assert alerta_cargada["url"] == (
        f"/parcelas/{parcela_id}/sectores/{sector_id}"
    )
    assert alerta_cargada["message"] == "Humedad fuera del umbral"


def test_paso_contorno_exige_un_poligono_valido():
    assert validar_paso_creacion_parcela(
        PASO_CONTORNO, "Huerto", "Motril", "Granada", "100"
    ) == "Añade al menos tres vértices para cerrar el contorno."


@pytest.mark.parametrize(
    "opcion",
    [OPCION_SECTOR_UNICO, OPCION_DIVIDIR_SECTORES],
)
def test_paso_sectores_exige_una_eleccion_valida(opcion):
    assert validar_paso_creacion_parcela(
        PASO_SECTORES, "Huerto", "Motril", "Granada", "100", opcion_sectores=opcion
    ) == ""


def test_paso_sectores_no_acepta_la_opcion_pendiente():
    assert validar_paso_creacion_parcela(
        PASO_SECTORES, "Huerto", "Motril", "Granada", "100"
    ) == "Elige si quieres dejar un sector único o dibujar varios."


def test_opcion_de_sector_unico_crea_un_sector_de_superficie_completa():
    sector = _crear_sector_inicial_parcela(
        "10",
        "7",
        [{"x": 7, "y": 7}, {"x": 93, "y": 7}, {"x": 93, "y": 93}],
        OPCION_SECTOR_UNICO,
    )

    assert sector is not None
    assert (sector["left"], sector["top"], sector["width"], sector["height"]) == (
        "0",
        "0",
        "100",
        "100",
    )


def test_opcion_de_division_no_crea_un_sector_inicial():
    assert _crear_sector_inicial_parcela(
        "10",
        "7",
        [{"x": 7, "y": 7}, {"x": 93, "y": 7}, {"x": 93, "y": 93}],
        OPCION_DIVIDIR_SECTORES,
    ) is None


@pytest.mark.parametrize(
    ("porcentaje", "cambio", "esperado"),
    [
        (ZOOM_MINIMO, ZOOM_PASO, ZOOM_MINIMO + ZOOM_PASO),
        (ZOOM_MINIMO, -ZOOM_PASO, ZOOM_MINIMO),
        (ZOOM_MAXIMO, ZOOM_PASO, ZOOM_MAXIMO),
        (ZOOM_MAXIMO, -ZOOM_PASO, ZOOM_MAXIMO - ZOOM_PASO),
    ],
)
def test_zoom_cambia_en_pasos_y_respeta_limites(porcentaje, cambio, esperado):
    assert calcular_zoom(porcentaje, cambio) == esperado


def test_cuadricula_duplica_puntos_y_conserva_las_posiciones_anteriores():
    posiciones_anteriores = {7, 21, 36, 50, 64, 79, 93}

    assert len(PUNTOS_CUADRICULA) == 13
    assert tuple(sorted(PUNTOS_CUADRICULA)) == PUNTOS_CUADRICULA
    assert posiciones_anteriores.issubset(PUNTOS_CUADRICULA)


def test_parcelas_de_ejemplo_tienen_todas_un_contorno_dibujado():
    parcelas = _crear_parcelas_demo()

    assert [parcela["name"] for parcela in parcelas] == [
        "Huerto de prácticas",
        "Invernadero norte",
        "Parcela de frutales",
    ]
    assert all(parcela["shape"] == "dibujada" for parcela in parcelas)
    assert all(parcela["shape_label"] == "Dibujada" for parcela in parcelas)
    assert all(parcela["outline"].startswith("polygon(") for parcela in parcelas)
    assert [parcela["alert_severity"] for parcela in parcelas] == [
        "warning",
        "danger",
        "",
    ]


def test_iconos_de_parcela_representan_sus_cultivos_y_rellenan_seis_espacios():
    sectores = [
        {"parcel_id": "1", "crop": "Tomate"},
        {"parcel_id": "1", "crop": "Aguacate"},
        {"parcel_id": "1", "crop": "Tomate"},
        {"parcel_id": "2", "crop": "Mango"},
    ]

    assert _iconos_cultivo_parcela("1", sectores) == [
        "🍅",
        "🥑",
        "🍅",
        "🥑",
        "🍅",
        "🥑",
    ]


def test_arandano_usa_un_icono_compatible_en_la_parcela():
    sectores = [{"parcel_id": "1", "crop": "Arándano"}]

    assert _iconos_cultivo_parcela("1", sectores) == ["🍇"] * 6


def test_todos_los_cultivos_del_dataset_tienen_icono():
    dataset = json.loads(
        (Path(__file__).resolve().parents[1] / "data" / "tablas" / "cultivos_rangos_fao.json").read_text(
            encoding="utf-8"
        )
    )

    sin_icono = [
        cultivo["name"]
        for cultivo in dataset["crops"]
        if _nombre_cultivo(cultivo["name"]) not in CULTIVOS
    ]

    assert sin_icono == []


def test_iconos_de_parcela_sin_cultivo_activado_mantienen_el_fallback():
    sectores = [
        {"parcel_id": "1", "crop": "Sin cultivo"},
        {"parcel_id": "2", "crop": "Mango"},
    ]

    assert _iconos_cultivo_parcela("1", sectores) == [""] * 6


def test_agrupa_parcelas_para_consultar_clima_una_vez_por_ubicacion():
    parcelas = [
        {"id": "1", "municipality": "Motril", "province": "Granada"},
        {"id": "2", "municipality": " Motril ", "province": "Granada"},
        {"id": "3", "municipality": "Motril", "province": "Málaga"},
    ]

    assert _agrupar_parcelas_por_ubicacion(parcelas) == {
        ("Motril", "Granada"): ["1", "2"],
        ("Motril", "Málaga"): ["3"],
    }


def test_nueva_parcela_se_crea_siempre_con_forma_dibujada_y_contorno():
    parcela = _crear_parcela_dibujada(
        "10",
        "Bancal",
        250,
        [
            {"x": 7, "y": 7},
            {"x": 50, "y": 7},
            {"x": 50, "y": 50},
            {"x": 7, "y": 50},
        ],
        "Motril",
        "Granada",
    )

    assert parcela["shape"] == "dibujada"
    assert parcela["shape_label"] == "Dibujada"
    assert (parcela["municipality"], parcela["province"]) == ("Motril", "Granada")
    assert parcela["alert_severity"] == ""
    assert parcela["outline"] == (
        "polygon(7% 7%, 50% 7%, 50% 50%, 7% 50%)"
    )
    assert parcela["stroke_points"] == "7,7 50,7 50,50 7,50"


@pytest.mark.parametrize(
    ("parcela", "sector", "esperada"),
    [
        (
            {
                "area_m2": "1000",
                "shape": "dibujada",
                "outline": "polygon(0% 0%, 100% 0%, 100% 100%, 0% 100%)",
            },
            {
                "left": "0",
                "top": "0",
                "width": "50",
                "height": "100",
                "outline": "",
            },
            500,
        ),
        (
            {
                "area_m2": "800",
                "shape": "dibujada",
                "outline": "polygon(0% 0%, 100% 0%, 100% 100%, 0% 100%)",
            },
            {
                "outline": "polygon(0% 0%, 50% 0%, 50% 50%, 0% 50%)",
            },
            200,
        ),
    ],
)
def test_calcular_superficie_sector_aplica_la_proporcion_del_contorno(
    parcela, sector, esperada
):
    assert calcular_superficie_sector(parcela, sector) == esperada


def test_calcular_superficie_sector_recorta_el_sector_al_contorno_de_parcela():
    parcela = {
        "area_m2": "200",
        "shape": "dibujada",
        "outline": "polygon(0% 0%, 100% 0%, 0% 100%)",
    }
    sector = {
        "left": "0",
        "top": "0",
        "width": "50",
        "height": "100",
        "outline": "",
    }
    sector_automatico = {
        "left": "0",
        "top": "0",
        "width": "100",
        "height": "100",
        "outline": "",
    }

    assert calcular_superficie_sector(parcela, sector) == 150
    assert calcular_superficie_sector(parcela, sector_automatico) == 200


def test_calcular_superficie_sector_recorta_contorno_concavo():
    parcela = {
        "area_m2": "640",
        "shape": "dibujada",
        "outline": (
            "polygon(0% 0%, 100% 0%, 100% 40%, "
            "40% 40%, 40% 100%, 0% 100%)"
        ),
    }
    sector = {
        "left": "40",
        "top": "0",
        "width": "60",
        "height": "100",
        "outline": "",
    }

    assert calcular_superficie_sector(parcela, sector) == 240


def test_superficies_de_sectores_de_ejemplo_suman_el_area_de_la_parcela():
    parcelas = {parcela["id"]: parcela for parcela in _crear_parcelas_demo()}
    sectores = _crear_sectores_demo()

    for parcela_id, parcela in parcelas.items():
        superficie_sectores = sum(
            calcular_superficie_sector(parcela, sector)
            for sector in sectores
            if sector["parcel_id"] == parcela_id
        )

        assert superficie_sectores == pytest.approx(float(parcela["area_m2"]))


def test_calcular_superficie_sector_tiene_en_cuenta_el_contorno_circular():
    parcela = {"area_m2": "100", "shape": "circulo"}
    sector = {
        "outline": "polygon(50% 50%, 99% 50%, 50% 98%)",
    }

    superficie = calcular_superficie_sector(parcela, sector)

    assert superficie == pytest.approx(
        100 * (49 * 48 / 2) / (math.pi * 49 * 48),
        rel=1e-3,
    )


def test_sectores_afectados_muestran_los_estados_de_aviso_de_ejemplo():
    sectores = _crear_sectores_demo()

    assert {
        sector["id"]: sector["alert_severity"]
        for sector in sectores
        if sector["alert_severity"]
    } == {"1": "warning", "5": "danger"}


def test_notificaciones_de_demo_enlazan_al_sector_de_origen_y_priorizan_peligros():
    notificaciones = _crear_notificaciones_demo(
        _crear_parcelas_demo(),
        _crear_sectores_demo(),
    )

    assert [
        (
            aviso["severity"],
            aviso["parcel_name"],
            aviso["sector_name"],
            aviso["url"],
        )
        for aviso in notificaciones
    ] == [
        ("danger", "Invernadero norte", "Sector 1", "/parcelas/2/sectores/5"),
        ("warning", "Huerto de prácticas", "Sector 1", "/parcelas/1/sectores/1"),
    ]


def test_notificaciones_ignoran_estados_sin_nivel_y_fuentes_inexistentes():
    assert _crear_notificaciones_demo(
        [{"id": "1", "name": "Huerto"}],
        [
            {"id": "1", "parcel_id": "1", "name": "Sector 1"},
            {
                "id": "2",
                "parcel_id": "2",
                "name": "Sector 1",
                "alert_severity": "danger",
            },
        ],
    ) == []


def test_etiqueta_sector_queda_dentro_de_parcela_dibujada_a_media_cuadricula():
    sector = {"label_x": "50", "label_y": "50"}
    parcela = [(7, 7), (50, 7), (50, 93), (7, 93)]

    _ubicar_etiqueta_sector(sector, parcela)

    assert sector["label_x"] == "28.50"
    assert sector["label_y"] == "50.00"


def test_etiqueta_elige_un_punto_centrado_con_margen_en_parcela_concava():
    sector = {"label_x": "50", "label_y": "50"}
    parcela = [
        (7, 7),
        (36, 7),
        (36, 21),
        (93, 21),
        (93, 36),
        (36, 36),
        (36, 93),
        (7, 93),
    ]

    _ubicar_etiqueta_sector(sector, parcela)

    punto = (float(sector["label_x"]), float(sector["label_y"]))
    assert _punto_en_poligono(punto, parcela, incluir_borde=False)
    assert punto == pytest.approx((22.03, 30.44), abs=0.1)


def test_sector_grande_lleva_etiqueta_completa():
    sector = {}
    _ubicar_etiqueta_sector(sector, [(7, 7), (93, 7), (93, 93), (7, 93)])
    assert sector["label_size"] == "completa"


def test_sector_pequeno_junto_a_diagonal_lleva_solo_icono():
    # Triángulo estrecho pegado al borde, como el que queda al dibujar sobre una diagonal
    sector = {}
    _ubicar_etiqueta_sector(sector, [(7, 7), (21, 7), (21, 21)])
    assert sector["label_size"] == "mini"


@pytest.mark.parametrize(
    ("margen", "tamano"),
    [(20, "completa"), (12, "completa"), (8, "compacta"), (5, "compacta"), (4.9, "mini")],
)
def test_tamano_etiqueta_segun_el_hueco(margen, tamano):
    assert _tamano_etiqueta(margen) == tamano


def test_punto_etiqueta_de_sector_concavo_queda_dentro_del_contorno():
    poligono = [
        (10, 10),
        (30, 10),
        (30, 70),
        (70, 70),
        (70, 10),
        (90, 10),
        (90, 90),
        (10, 90),
    ]

    centro = _punto_interior_poligono(poligono)

    assert _punto_en_poligono(centro, poligono, incluir_borde=False)


def test_construir_contorno_convierte_vertices_a_poligono_css():
    vertices = [
        {"x": 10, "y": 10},
        {"x": 80, "y": 10},
        {"x": 60, "y": 80},
        {"x": 20, "y": 60},
    ]

    assert construir_contorno(vertices) == (
        "polygon(10% 10%, 80% 10%, 60% 80%, 20% 60%)"
    )


@pytest.mark.parametrize(
    ("vertices", "error"),
    [
        ([{"x": 10, "y": 10}, {"x": 80, "y": 10}], "al menos tres"),
        (
            [{"x": 10, "y": 10}, {"x": 80, "y": 10}, {"x": 10, "y": 10}],
            "repetir vértices",
        ),
        (
            [{"x": 10, "y": 10}, {"x": 80, "y": 10}, {"x": 110, "y": 80}],
            "dentro de la cuadrícula",
        ),
        (
            [{"x": 10, "y": 10}, {"x": 50, "y": 50}, {"x": 90, "y": 90}],
            "formar una superficie",
        ),
    ],
)
def test_construir_contorno_rechaza_formas_invalidas(vertices, error):
    with pytest.raises(ValueError, match=error):
        construir_contorno(vertices)


def test_construir_contorno_rechaza_lados_que_se_cruzan():
    vertices = [
        {"x": 10, "y": 10},
        {"x": 80, "y": 80},
        {"x": 10, "y": 80},
        {"x": 80, "y": 20},
        {"x": 90, "y": 90},
    ]

    with pytest.raises(ValueError, match="cruzarse"):
        construir_contorno(vertices)


def _cuadrado(x1, y1, x2, y2):
    return [{"x": x1, "y": y1}, {"x": x2, "y": y1}, {"x": x2, "y": y2}, {"x": x1, "y": y2}]


def _rectangulo_existente(left, top, width, height):
    return {"left": str(left), "top": str(top), "width": str(width), "height": str(height), "outline": ""}


def test_sector_dibujado_admite_huecos_y_bordes_compartidos():
    vertices, contorno, aviso = recortar_sector_dibujado(
        {"shape": "rectangulo"}, _cuadrado(50, 0, 100, 100), [_rectangulo_existente(0, 0, 50, 100)]
    )

    assert sorted((v["x"], v["y"]) for v in vertices) == [(50, 0), (50, 100), (100, 0), (100, 100)]
    assert contorno.startswith("polygon(") and "50% 0%" in contorno
    assert aviso == ""


def test_sector_dibujado_fuera_de_la_parcela_se_recorta_al_borde():
    # Parcela dibujada que ocupa la mitad izquierda; el sector se sale por la derecha
    parcela = {"shape": "dibujada", "outline": "polygon(7% 7%, 50% 7%, 50% 93%, 7% 93%)"}

    vertices, _, aviso = recortar_sector_dibujado(parcela, _cuadrado(29, 29, 79, 72), [])

    assert sorted((v["x"], v["y"]) for v in vertices) == [(29, 29), (29, 72), (50, 29), (50, 72)]
    assert "parte del dibujo" in aviso


def test_sector_en_circulo_queda_dentro_de_la_elipse():
    vertices, _, aviso = recortar_sector_dibujado({"shape": "circulo"}, _cuadrado(7, 7, 93, 93), [])

    assert aviso
    for v in vertices:
        assert ((v["x"] - 50) / 49) ** 2 + ((v["y"] - 50) / 48) ** 2 <= 1.001


def test_sector_que_pisa_otro_se_queda_con_la_zona_libre():
    vertices, _, aviso = recortar_sector_dibujado(
        {"shape": "rectangulo"}, _cuadrado(20, 30, 60, 60), [_rectangulo_existente(40, 20, 40, 50)]
    )

    assert sorted((v["x"], v["y"]) for v in vertices) == [(20, 30), (20, 60), (40, 30), (40, 60)]
    assert aviso


def test_sector_partido_en_dos_guarda_el_trozo_mas_grande():
    # Una franja vertical ocupada parte el dibujo en un trozo izquierdo (10 %) y otro derecho (40 %)
    vertices, _, aviso = recortar_sector_dibujado(
        {"shape": "rectangulo"}, _cuadrado(10, 10, 70, 50), [_rectangulo_existente(20, 0, 10, 100)]
    )

    assert min(v["x"] for v in vertices) == 30
    assert "varios trozos" in aviso


@pytest.mark.parametrize(
    ("dibujo", "existente", "error"),
    [
        (_cuadrado(30, 30, 70, 70), _rectangulo_existente(10, 10, 80, 80), "no pueden solaparse"),
        (_cuadrado(10, 10, 40, 40), _rectangulo_existente(10, 10, 30, 30), "no pueden solaparse"),
        (_cuadrado(10, 10, 90, 90), _rectangulo_existente(40, 40, 20, 20), "rodear"),
    ],
    ids=["dentro-de-otro", "igual-que-otro", "rodea-a-otro"],
)
def test_sector_sin_zona_libre_valida_se_rechaza(dibujo, existente, error):
    with pytest.raises(ValueError, match=error):
        recortar_sector_dibujado({"shape": "rectangulo"}, dibujo, [existente])


def test_sector_dibujado_del_todo_fuera_de_la_parcela_se_rechaza():
    parcela = {"shape": "dibujada", "outline": "polygon(7% 7%, 36% 7%, 36% 36%, 7% 36%)"}

    with pytest.raises(ValueError, match="zona libre"):
        recortar_sector_dibujado(parcela, _cuadrado(57, 57, 93, 93), [])


def test_calcula_media_de_sectores_con_lectura_y_omite_los_sin_datos():
    sectores = [
        {"temperature": "20", "soil_moisture": "40", "ph": "6.4"},
        {"temperature": "24", "soil_moisture": "", "ph": "6.6"},
        {"temperature": "", "soil_moisture": "60", "ph": ""},
    ]

    medias = {media["type"]: media for media in calcular_medias(sectores)}

    assert medias["temperature"]["value"] == "22.0"
    assert medias["temperature"]["sector_count"] == "2"
    assert medias["soil_moisture"]["value"] == "50.0"
    assert medias["soil_moisture"]["sector_count"] == "2"
    assert medias["ph"]["value"] == "6.5"
    assert medias["ph"]["sector_count"] == "2"
    assert medias["light"]["value"] == ""


@pytest.mark.parametrize(
    ("orientacion", "expected"),
    [
        ("vertical", ("0", "50.00", "50.00", "50.00")),
        ("horizontal", ("0", "50.00", "50.00", "50.00")),
    ],
)
def test_dividir_sector_conserva_el_area_y_los_limites(orientacion, expected):
    sector = {
        "left": "0",
        "top": "0",
        "width": "100",
        "height": "100",
        "temperature": "23",
        "has_temperature": "yes",
        "ph": "6.7",
        "has_ph": "yes",
    }

    existente, nuevo = dividir_sector(sector, orientacion)

    if orientacion == "vertical":
        limites = (
            existente["left"],
            nuevo["left"],
            existente["width"],
            nuevo["width"],
        )
    else:
        limites = (
            existente["top"],
            nuevo["top"],
            existente["height"],
            nuevo["height"],
        )
    assert limites == expected
    assert existente["temperature"] == "23"
    assert nuevo["temperature"] == ""
    assert existente["ph"] == "6.7"
    assert nuevo["ph"] == ""
    assert existente["has_temperature"] == "yes"
    assert nuevo["has_temperature"] == "no"
    assert existente["has_ph"] == "yes"
    assert nuevo["has_ph"] == "no"


def test_division_rechaza_orientacion_desconocida():
    with pytest.raises(ValueError, match="vertical u horizontal"):
        dividir_sector({"left": "0", "top": "0", "width": "100", "height": "100"}, "diagonal")


def test_media_rechaza_lecturas_no_numericas():
    with pytest.raises(ValueError, match="temperatura"):
        calcular_medias([{"temperature": "caliente"}])


def test_eliminar_parcela_tambien_elimina_sus_sectores_sin_afectar_otras():
    parcelas = [{"id": "1"}, {"id": "2"}]
    sectores = [
        {"id": "10", "parcel_id": "1"},
        {"id": "11", "parcel_id": "1"},
        {"id": "20", "parcel_id": "2"},
    ]

    parcelas_restantes, sectores_restantes = eliminar_parcela_de_datos(
        parcelas, sectores, "1"
    )

    assert parcelas_restantes == [{"id": "2"}]
    assert sectores_restantes == [{"id": "20", "parcel_id": "2"}]


def test_eliminar_parcela_inexistente_devuelve_error_claro():
    with pytest.raises(ValueError, match="ya no existe"):
        eliminar_parcela_de_datos([{"id": "1"}], [], "no-existe")


def test_agregar_sectores_conserva_los_existentes_y_las_otras_parcelas():
    sectores = [
        {"id": "10", "parcel_id": "1"},
        {"id": "20", "parcel_id": "2"},
    ]
    nuevos = [{"id": "11", "parcel_id": "1"}]

    assert agregar_sectores_a_parcela(sectores, "1", nuevos) == [
        *sectores,
        *nuevos,
    ]


def test_agregar_sectores_rechaza_ids_duplicados_y_otra_parcela():
    sectores = [{"id": "10", "parcel_id": "1"}]

    with pytest.raises(ValueError, match="ya existe"):
        agregar_sectores_a_parcela(
            sectores,
            "1",
            [{"id": "10", "parcel_id": "1"}],
        )
    with pytest.raises(ValueError, match="no pertenecen"):
        agregar_sectores_a_parcela(
            sectores,
            "1",
            [{"id": "11", "parcel_id": "2"}],
        )


def test_redimensionar_sector_reemplaza_solo_el_contorno_y_conserva_sus_datos():
    sector = {
        "id": "10",
        "parcel_id": "1",
        "name": "Sector 1",
        "crop": "Tomate",
        "temperature": "24.6",
        "has_temperature": "yes",
        "left": "0",
        "top": "0",
        "width": "50",
        "height": "50",
        "outline": "",
    }
    otro_sector = {"id": "11", "parcel_id": "1", "name": "Sector 2"}
    vertices = [
        {"x": 7, "y": 7},
        {"x": 36, "y": 7},
        {"x": 36, "y": 36},
        {"x": 7, "y": 36},
    ]

    resultado = reemplazar_geometria_sector(
        [sector, otro_sector],
        "1",
        "10",
        vertices,
        construir_contorno(vertices),
    )

    assert resultado[0]["outline"] == (
        "polygon(7% 7%, 36% 7%, 36% 36%, 7% 36%)"
    )
    assert resultado[0]["stroke_points"] == "7,7 36,7 36,36 7,36"
    assert resultado[0]["crop"] == "Tomate"
    assert resultado[0]["temperature"] == "24.6"
    assert resultado[0]["has_temperature"] == "yes"
    assert resultado[1] == otro_sector
    assert sector["outline"] == ""


def test_redimensionar_sector_inexistente_devuelve_error():
    with pytest.raises(ValueError, match="ya no existe"):
        reemplazar_geometria_sector(
            [{"id": "10", "parcel_id": "2"}],
            "1",
            "10",
            [{"x": 7, "y": 7}, {"x": 36, "y": 7}, {"x": 36, "y": 36}],
            "polygon(7% 7%, 36% 7%, 36% 36%)",
        )


def test_eliminar_sector_quita_solo_el_sector_seleccionado():
    sectores = [
        {"id": "10", "parcel_id": "1"},
        {"id": "11", "parcel_id": "1"},
        {"id": "20", "parcel_id": "2"},
    ]

    assert eliminar_sector_de_datos(sectores, "1", "10") == [
        {"id": "11", "parcel_id": "1"},
        {"id": "20", "parcel_id": "2"},
    ]


@pytest.mark.parametrize(
    ("parcela_id", "sector_id"),
    [("1", "no-existe"), ("2", "10")],
)
def test_eliminar_sector_rechaza_sector_ausente_o_de_otra_parcela(
    parcela_id, sector_id
):
    with pytest.raises(ValueError, match="ya no existe en esta parcela"):
        eliminar_sector_de_datos(
            [{"id": "10", "parcel_id": "1"}],
            parcela_id,
            sector_id,
        )


@pytest.mark.parametrize(
    "minimo, maximo, esperado",
    [
        (None, None, "Sin límite de aviso"),
        (40, None, "Aviso por debajo de 40 %"),
        (None, 85, "Aviso por encima de 85 %"),
        (40, 85.5, "Aviso fuera de 40–85.5 %"),
    ],
)
def test_texto_limites(minimo, maximo, esperado):
    assert texto_limites(minimo, maximo, "%") == esperado


@pytest.mark.parametrize("texto, valor", [("", None), ("  ", None), ("35", 35.0), ("21,5", 21.5)])
def test_leer_limite(texto, valor):
    assert leer_limite(texto) == valor


@pytest.mark.parametrize("texto", ["mucho", "nan", "inf"])
def test_leer_limite_rechaza_lo_que_no_es_numero(texto):
    with pytest.raises(ValueError):
        leer_limite(texto)


# ---------- Historial de avisos y cultivo propio en el panel ----------

def test_fecha_del_historial_en_hora_de_espana():
    # 19:51 UTC en diciembre son las 20:51 en España (invierno, UTC+1)
    assert formatear_fecha_hora(datetime(2026, 12, 7, 19, 51, tzinfo=timezone.utc)) == "7 dic 2026, 20:51"
    # SQLite devuelve las fechas sin zona: se entienden en UTC
    assert formatear_fecha_hora(datetime(2026, 7, 1, 10, 5)) == "1 jul 2026, 12:05"
    assert formatear_fecha_hora(None) == ""


@pytest.mark.parametrize(
    ("visto", "resuelto", "estado"),
    [(False, False, "activo"), (True, False, "visto"), (True, True, "resuelto")],
)
def test_estado_de_cada_aviso_del_historial(visto, resuelto, estado):
    aviso = consultas.AvisoHistorial(
        id=7, type="HIGH", message="Temperatura alta", timestamp=datetime(2026, 12, 7, 19, 0, tzinfo=timezone.utc),
        resolved_at=datetime(2026, 12, 7, 20, 0, tzinfo=timezone.utc) if resuelto else None,
        seen=visto, resolved=resuelto, parcel_id=1, parcel_name="Invernadero", sector_id=2, sector_name="Sector 2",
    )

    fila = _mapear_aviso_historial(aviso)

    assert fila["state"] == estado
    assert fila["severity"] == "danger"
    assert fila["url"] == "/parcelas/1/sectores/2"
    assert fila["resolved_when"] == ("7 dic 2026, 21:00" if resuelto else "")


# ---------- Control a distancia en el panel ----------

@pytest.mark.parametrize(("tipo", "valor", "esperado"), [
    ("soil_moisture", "35", "35.0"),
    ("temperature", "22.5", "50.0"),  # escala de 0 a 45 ºC
    ("soil_moisture", "150", "100.0"),  # nunca se sale de la barra
    ("light", "", "0"),  # sin lectura
])
def test_porcentaje_de_la_barra(tipo, valor, esperado):
    assert porcentaje_barra(tipo, valor) == esperado


def test_tendencia_segun_la_orden_en_marcha():
    assert tendencia("soil_moisture", {"irrigation"}) == "up"
    assert tendencia("temperature", {"ventilation"}) == "down"
    assert tendencia("air_humidity", {"ventilation"}) == "down"
    assert tendencia("ph", {"irrigation"}) == ""


def test_reglas_de_automatizacion_de_exterior_e_interior():
    exterior = reglas_automatizacion("outdoor", ["soil_moisture", "temperature", "light", "ph"])
    assert [(r["when"], r["do"]) for r in exterior] == [("Tierra seca", "Regar"), ("Demasiada luz", "Sombrear")]

    interior = reglas_automatizacion("indoor", ["temperature"])
    assert [(r["when"], r["do"]) for r in interior] == [("Hace frío", "Calentar"), ("Hace calor", "Ventilar")]
