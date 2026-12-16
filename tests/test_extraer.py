import copy

import pytest

from etl.config import ErrorConfig, cargar_yaml, validar
from etl.extract import ErrorExtraccion, valor_cotizacion
from etl.extraer import extraer
from etl.fuentes import FuenteArchivos


@pytest.fixture
def config():
    return cargar_yaml()


def test_extraccion_cuenta_descartes(config):
    crudas, cotizacion, leidas, descartes = extraer(config, FuenteArchivos())
    assert leidas == 137
    assert len(crudas) == 114
    assert cotizacion == 0.0007
    assert descartes == {
        "sin_id": 0, "duplicadas": 6, "no_nuevas_busqueda": 6,
        "error_detalle": 3, "no_nuevas_detalle": 3, "otra_categoria": 5,
    }


def test_respeta_tope_de_registros(config):
    config = copy.deepcopy(config)
    config["extraccion"]["max_registros_por_corrida"] = 60
    _, _, leidas, _ = extraer(config, FuenteArchivos())
    assert leidas == 60


def test_cotizacion_acepta_rate_o_ratio_y_rechaza_vacia():
    assert valor_cotizacion({"rate": 0.0007}) == 0.0007
    assert valor_cotizacion({"ratio": "0.0007"}) == 0.0007
    with pytest.raises(ErrorExtraccion):
        valor_cotizacion({})


def test_pagina_distinta_de_50_corta(config):
    config = copy.deepcopy(config)
    config["extraccion"]["tamano_pagina"] = 40
    with pytest.raises(ErrorConfig, match="CFG-101"):
        validar(config)


def test_falta_archivo_da_ext_501(tmp_path, config):
    with pytest.raises(ErrorExtraccion) as error:
        extraer(config, FuenteArchivos(tmp_path))
    assert error.value.codigo == "EXT-501"