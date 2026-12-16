import random
import time

import requests

CODIGOS_REINTENTABLES = {429, 500, 502, 503, 504}
ULTIMOS_CODIGOS = {}


def _espera(intento, espera_base, espera_maxima, retry_after=None):
    if retry_after is not None:
        try:
            return min(float(retry_after), espera_maxima)
        except ValueError:
            pass
    exponencial = min(espera_base * (2 ** intento), espera_maxima)
    return exponencial * random.uniform(0.5, 1.0)


def get(config, ruta, token=None, parametros=None, encabezados=None):
    url = config["api"]["base_url"] + ruta
    timeout = config["api"]["timeout_segundos"]
    maximo = config["reintentos"]["maximo"]
    espera_base = config["reintentos"]["espera_base_segundos"]
    espera_maxima = config["reintentos"]["espera_maxima_segundos"]
    cabeceras = {"Accept": "application/json"}
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    if encabezados:
        cabeceras.update(encabezados)

    for intento in range(maximo + 1):
        try:
            respuesta = requests.get(
                url, headers=cabeceras, params=parametros, timeout=timeout
            )
        except (requests.Timeout, requests.ConnectionError):
            if intento == maximo:
                raise
            time.sleep(_espera(intento, espera_base, espera_maxima))
            continue

        if respuesta.status_code not in CODIGOS_REINTENTABLES or intento == maximo:
            return respuesta

        time.sleep(
            _espera(
                intento,
                espera_base,
                espera_maxima,
                respuesta.headers.get("Retry-After"),
            )
        )


def get_registrado(config, ruta, **kwargs):
    respuesta = get(config, ruta, **kwargs)
    ULTIMOS_CODIGOS[ruta] = respuesta.status_code
    return respuesta