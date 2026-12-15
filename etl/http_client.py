import random
import time

import requests

URL_BASE = "https://api.mercadolibre.com"
CODIGOS_REINTENTABLES = {429, 500, 502, 503, 504}

ULTIMOS_CODIGOS = {}


def get(ruta, token=None, parametros=None, maximo=5, espera_base=1, espera_maxima=30):
    cabeceras = {}
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"

    for intento in range(1, maximo + 1):
        respuesta = requests.get(
            URL_BASE + ruta,
            headers=cabeceras,
            params=parametros,
            timeout=30,
        )
        if respuesta.status_code not in CODIGOS_REINTENTABLES:
            return respuesta
        if intento == maximo:
            return respuesta

        espera = respuesta.headers.get("Retry-After")
        if espera is not None and espera.isdigit():
            segundos = min(int(espera), espera_maxima)
        else:
            segundos = min(espera_base * 2 ** (intento - 1), espera_maxima)
            segundos += random.uniform(0, 1)
        time.sleep(segundos)


def get_registrado(ruta, **kwargs):
    respuesta = get(ruta, **kwargs)
    ULTIMOS_CODIGOS[ruta.split("?")[0]] = respuesta.status_code
    return respuesta