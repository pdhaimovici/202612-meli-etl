import requests

from etl.http_client import get_registrado


class ErrorExtraccion(Exception):
    def __init__(self, codigo, mensaje):
        super().__init__(mensaje)
        self.codigo = codigo


def obtener_token(config, client_id, client_secret):
    api = config["api"]
    try:
        respuesta = requests.post(
            api["base_url"] + api["endpoints"]["token"],
            headers={"accept": "application/json"},
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
            },
            timeout=api["timeout_segundos"],
        )
    except (requests.Timeout, requests.ConnectionError):
        raise ErrorExtraccion("AUT-102", "Token: timeout o sin conexión")
    if respuesta.status_code != 200:
        raise ErrorExtraccion("AUT-101", f"Token: HTTP {respuesta.status_code}")
    token = respuesta.json().get("access_token")
    if not token:
        raise ErrorExtraccion("AUT-103", "Token ausente en la respuesta")
    return token


def valor_cotizacion(datos):
    valor = datos.get("rate") or datos.get("ratio")
    try:
        valor = float(valor)
    except (TypeError, ValueError):
        valor = 0
    if valor <= 0:
        raise ErrorExtraccion("EXT-102", "Cotización ausente o inválida")
    return valor


def obtener_cotizacion(config, token):
    ruta = config["api"]["endpoints"]["cotizacion"]
    respuesta = get_registrado(
        config,
        ruta,
        token=token,
        parametros={
            "from": config["moneda"]["origen"],
            "to": config["moneda"]["destino"],
        },
    )
    if respuesta.status_code != 200:
        raise ErrorExtraccion("EXT-101", f"Cotización: HTTP {respuesta.status_code}")
    return valor_cotizacion(respuesta.json())


def buscar_pagina(config, offset, token):
    ml = config["mercadolibre"]
    ruta = config["api"]["endpoints"]["busqueda"].format(site_id=ml["site_id"])
    respuesta = get_registrado(
        config,
        ruta,
        token=token,
        parametros={
            "q": ml["busqueda"],
            "category": ml["categoria"],
            "limit": config["extraccion"]["tamano_pagina"],
            "offset": offset,
        },
    )
    if respuesta.status_code != 200:
        raise ErrorExtraccion("EXT-201", f"Búsqueda: HTTP {respuesta.status_code}")
    return respuesta.json().get("results", [])