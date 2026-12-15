import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

RUTA_CONFIG = Path("config/config.yaml")

SECCIONES_OBLIGATORIAS = (
    "proyecto",
    "mercadolibre",
    "extraccion",
    "reintentos",
    "tablas",
)

SECRETOS_OBLIGATORIOS = ("MELI_CLIENT_ID", "MELI_CLIENT_SECRET")

class ErrorConfig(Exception):
    pass

def cargar_yaml(ruta=RUTA_CONFIG):
    with open(ruta, encoding="utf-8") as archivo:
        return yaml.safe_load(archivo)

def validar(config):
    for seccion in SECCIONES_OBLIGATORIAS:
        if seccion not in config:
            raise ErrorConfig(f"CFG-102: falta la sección {seccion}")
    if config["extraccion"].get("tamano_pagina") != 50:
        raise ErrorConfig("CFG-101: tamano_pagina debe ser 50")

def cargar_secretos():
    load_dotenv()
    secretos = {}
    for nombre in SECRETOS_OBLIGATORIOS:
        valor = os.getenv(nombre)
        if not valor:
            raise ErrorConfig(f"CFG-103: falta la variable de entorno {nombre}")
        secretos[nombre] = valor
    return secretos