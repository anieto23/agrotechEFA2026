from agrotechEFA2026.services import municipios


def test_estan_todas_las_provincias_y_municipios_del_ine():
    provincias = municipios.provincias()

    assert len(provincias) == 52  # 50 provincias más Ceuta y Melilla
    assert sum(len(municipios.municipios_de(p)) for p in provincias) > 8000


def test_municipios_de_una_provincia_en_orden_y_con_el_articulo_delante():
    almeria = municipios.municipios_de("Almería")

    assert "El Ejido" in almeria  # el INE lo escribe «Ejido, El»
    assert almeria[:3] == ["Abla", "Abrucena", "Adra"]


def test_ubicacion_valida_solo_con_municipio_de_esa_provincia():
    assert municipios.ubicacion_valida("Motril", "Granada")
    assert not municipios.ubicacion_valida("Motril", "Almería")
    assert not municipios.ubicacion_valida("Motril", "Provincia inventada")
    assert municipios.municipios_de("Provincia inventada") == []
