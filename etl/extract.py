from etl.http_client import get_registrado


class ErrorExtraccion(Exception):
    def __init__(self, codigo, mensaje):
        super().__init__(mensaje)
        self.codigo = codigo


def obtener_cotizacion(token):
    respuesta = get_registrado(
        "/currency_conversions/search",
        token=token,
        parametros={"from": "ARS", "to": "USD"},
    )
    if respuesta.status_code != 200:
        raise ErrorExtraccion("EXT-101", f"Cotización: HTTP {respuesta.status_code}")
    datos = respuesta.json()
    valor = datos.get("rate") or datos.get("ratio")
    try:
        valor = float(valor)
    except (TypeError, ValueError):
        valor = 0
    if valor <= 0:
        raise ErrorExtraccion("EXT-102", "Cotización ausente o inválida")
    return valor


def buscar_pagina(config_ml, offset, token, limite=50):
    respuesta = get_registrado(
        f"/sites/{config_ml['site_id']}/search",
        token=token,
        parametros={
            "q": config_ml["busqueda"],
            "category": config_ml["categoria"],
            "limit": limite,
            "offset": offset,
        },
    )
    if respuesta.status_code != 200:
        raise ErrorExtraccion("EXT-201", f"Búsqueda: HTTP {respuesta.status_code}")
    return respuesta.json().get("results", [])