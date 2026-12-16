import pytest
import requests

from etl import extract, http_client
from etl.extract import (
    ErrorExtraccion,
    buscar_pagina,
    obtener_cotizacion,
    obtener_token,
)
from etl.fuentes import FuenteHTTP


class Respuesta:
    def __init__(self, status_code, cuerpo=None, encabezados=None):
        self.status_code = status_code
        self._cuerpo = {} if cuerpo is None else cuerpo
        self.headers = encabezados or {}

    def json(self):
        if isinstance(self._cuerpo, Exception):
            raise self._cuerpo
        return self._cuerpo


@pytest.fixture
def config():
    return {
        "api": {
            "base_url": "https://api.ejemplo.test",
            "timeout_segundos": 5,
            "endpoints": {
                "token": "/oauth/token",
                "cotizacion": "/currency_conversions/search",
                "busqueda": "/sites/{site_id}/search",
                "monedas": "/currencies",
            },
        },
        "reintentos": {"maximo": 3, "espera_base_segundos": 1, "espera_maxima_segundos": 30},
        "moneda": {"origen": "ARS", "destino": "USD"},
        "mercadolibre": {
            "site_id": "MLA",
            "busqueda": "samsung galaxy A17",
            "categoria": "MLA1055",
            "condicion_valor": "new",
        },
        "extraccion": {"tamano_pagina": 50},
    }


@pytest.fixture
def red(monkeypatch):
    """Reemplaza la red: responde en orden lo que se cargue y registra llamadas y pausas."""

    class Red:
        def __init__(self):
            self.llamadas = []
            self.pausas = []
            self.respuestas = []

        def cargar(self, *respuestas):
            self.respuestas = list(respuestas)

    estado = Red()

    def falso_get(url, headers=None, params=None, timeout=None):
        estado.llamadas.append({"url": url, "headers": headers, "params": params, "timeout": timeout})
        respuesta = estado.respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta

    monkeypatch.setattr(http_client.requests, "get", falso_get)
    monkeypatch.setattr(http_client.time, "sleep", estado.pausas.append)
    return estado


def test_429_se_reintenta_y_respeta_retry_after(config, red):
    red.cargar(Respuesta(429, encabezados={"Retry-After": "2"}), Respuesta(200, {"results": []}))
    assert buscar_pagina(config, 0, "tok") == []
    assert len(red.llamadas) == 2
    assert red.pausas == [2.0]


def test_403_no_se_reintenta(config, red):
    red.cargar(Respuesta(403))
    with pytest.raises(ErrorExtraccion) as error:
        buscar_pagina(config, 0, "tok")
    assert error.value.codigo == "EXT-201"
    assert len(red.llamadas) == 1
    assert red.pausas == []


def test_5xx_agota_los_reintentos(config, red):
    red.cargar(*[Respuesta(500)] * 4)
    with pytest.raises(ErrorExtraccion) as error:
        buscar_pagina(config, 0, "tok")
    assert error.value.codigo == "EXT-201"
    assert len(red.llamadas) == 4
    assert len(red.pausas) == 3


def test_timeout_se_reintenta_y_luego_responde(config, red):
    red.cargar(requests.Timeout(), Respuesta(200, {"results": [{"id": "A"}]}))
    assert buscar_pagina(config, 0, "tok") == [{"id": "A"}]
    assert len(red.pausas) == 1


def test_timeout_persistente_da_error_controlado(config, red):
    red.cargar(*[requests.Timeout()] * 4)
    with pytest.raises(ErrorExtraccion) as error:
        buscar_pagina(config, 0, "tok")
    assert error.value.codigo == "EXT-503"
    assert len(red.llamadas) == 4


def test_corte_de_conexion_persistente_da_error_controlado(config, red):
    red.cargar(*[requests.ConnectionError()] * 4)
    with pytest.raises(ErrorExtraccion) as error:
        obtener_cotizacion(config, "tok")
    assert error.value.codigo == "EXT-503"


def test_json_invalido_da_error_controlado(config, red):
    red.cargar(Respuesta(200, ValueError()))
    with pytest.raises(ErrorExtraccion) as error:
        buscar_pagina(config, 0, "tok")
    assert error.value.codigo == "EXT-601"


def test_busqueda_envia_la_forma_esperada(config, red):
    red.cargar(Respuesta(200, {"results": []}))
    buscar_pagina(config, 100, "tok")
    llamada = red.llamadas[0]
    assert llamada["url"] == "https://api.ejemplo.test/sites/MLA/search"
    assert llamada["params"] == {
        "q": "samsung galaxy A17",
        "category": "MLA1055",
        "condition": "new",
        "limit": 50,
        "offset": 100,
    }
    assert llamada["headers"] == {"Accept": "application/json", "Authorization": "Bearer tok"}
    assert llamada["timeout"] == 5


def test_cotizacion_usa_el_encabezado_de_formato_nuevo(config, red):
    red.cargar(Respuesta(200, {"rate": 0.0007}))
    assert obtener_cotizacion(config, "tok") == 0.0007
    llamada = red.llamadas[0]
    assert llamada["params"] == {"from": "ARS", "to": "USD"}
    assert llamada["headers"]["x-format-new"] == "true"


def test_cotizacion_401_da_ext_101(config, red):
    red.cargar(Respuesta(401))
    with pytest.raises(ErrorExtraccion) as error:
        obtener_cotizacion(config, "tok")
    assert error.value.codigo == "EXT-101"


def test_detalle_vacio_no_hace_llamadas(config, red):
    assert FuenteHTTP(config, "tok").detalle([]) == []
    assert red.llamadas == []


def test_detalle_envia_los_ids_juntos(config, red):
    red.cargar(Respuesta(200, [{"id": "A", "status_code": 200}]))
    FuenteHTTP(config, "tok").detalle(["A", "B"])
    llamada = red.llamadas[0]
    assert llamada["url"] == "https://api.ejemplo.test/items/bulk"
    assert llamada["params"] == {"ids": "A,B"}


def test_detalle_errores_http_y_formato(config, red):
    fuente = FuenteHTTP(config, "tok")
    red.cargar(Respuesta(403))
    with pytest.raises(ErrorExtraccion) as http:
        fuente.detalle(["A"])
    assert http.value.codigo == "EXT-301"
    red.cargar(Respuesta(200, {"no": "es una lista"}))
    with pytest.raises(ErrorExtraccion) as formato:
        fuente.detalle(["A"])
    assert formato.value.codigo == "EXT-302"


def test_monedas_error_http(config, red):
    red.cargar(*[Respuesta(500)] * 4)
    with pytest.raises(ErrorExtraccion) as error:
        FuenteHTTP(config, "tok").monedas()
    assert error.value.codigo == "EXT-401"


def test_detalle_rechaza_mas_de_20_ids(config):
    with pytest.raises(ValueError):
        FuenteHTTP(config, "tok").detalle([str(i) for i in range(21)])


@pytest.fixture
def post(monkeypatch):
    llamadas = []

    def instalar(resultado):
        def falso_post(url, headers=None, data=None, timeout=None):
            llamadas.append({"url": url, "data": data})
            if isinstance(resultado, Exception):
                raise resultado
            return resultado

        monkeypatch.setattr(extract.requests, "post", falso_post)
        return llamadas

    return instalar


def test_token_ok(config, post):
    llamadas = post(Respuesta(200, {"access_token": "abc"}))
    assert obtener_token(config, "id", "secreto-de-prueba") == "abc"
    assert llamadas[0]["data"]["grant_type"] == "client_credentials"


@pytest.mark.parametrize(
    ("resultado", "codigo"),
    [
        (Respuesta(400), "AUT-101"),
        (requests.Timeout(), "AUT-102"),
        (Respuesta(200, {}), "AUT-103"),
        (Respuesta(200, ValueError()), "AUT-104"),
    ],
)
def test_token_errores_y_secreto_fuera_del_mensaje(config, post, resultado, codigo):
    post(resultado)
    with pytest.raises(ErrorExtraccion) as error:
        obtener_token(config, "id-de-prueba", "secreto-de-prueba")
    assert error.value.codigo == codigo
    assert "secreto-de-prueba" not in str(error.value)