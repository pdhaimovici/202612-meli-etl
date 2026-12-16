import requests

from etl.http_client import get_registrado


class ErrorExtraccion(Exception):
    def __init__(self, codigo, mensaje):
        super().__init__(mensaje)
        self.codigo = codigo


def pedir(config, ruta, **kwargs):
    """GET con reintentos; un corte de conexión persistente se convierte en un error propio."""
    try:
        return get_registrado(config, ruta, **kwargs)
    except (requests.Timeout, requests.ConnectionError):
        raise ErrorExtraccion("EXT-503", "Timeout o sin conexión con la API")


def leer_json(respuesta, codigo="EXT-601", tipo_esperado=None):
    try:
        datos = respuesta.json()
    except ValueError:
        raise ErrorExtraccion(codigo, "La respuesta no es un JSON válido")
    if tipo_esperado is not None and not isinstance(datos, tipo_esperado):
        raise ErrorExtraccion(codigo, "La respuesta no tiene el formato esperado")
    return datos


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
    token = leer_json(respuesta, "AUT-104", dict).get("access_token")
    if not token:
        raise ErrorExtraccion("AUT-103", "Token ausente en la respuesta")
    return token


def valor_cotizacion(datos):
    if not isinstance(datos, dict):
        datos = {}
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
    respuesta = pedir(
        config,
        ruta,
        token=token,
        parametros={
            "from": config["moneda"]["origen"],
            "to": config["moneda"]["destino"],
        },
        encabezados={"x-format-new": "true"},
    )
    if respuesta.status_code != 200:
        raise ErrorExtraccion("EXT-101", f"Cotización: HTTP {respuesta.status_code}")
    return valor_cotizacion(leer_json(respuesta))


def buscar_pagina(config, offset, token):
    ml = config["mercadolibre"]
    ruta = config["api"]["endpoints"]["busqueda"].format(site_id=ml["site_id"])
    respuesta = pedir(
        config,
        ruta,
        token=token,
        parametros={
            "q": ml["busqueda"],
            "category": ml["categoria"],
            "condition": ml.get("condicion_valor", "new"),
            "limit": config["extraccion"]["tamano_pagina"],
            "offset": offset,
        },
    )
    if respuesta.status_code != 200:
        raise ErrorExtraccion("EXT-201", f"Búsqueda: HTTP {respuesta.status_code}")
    return leer_json(respuesta, tipo_esperado=dict).get("results", [])