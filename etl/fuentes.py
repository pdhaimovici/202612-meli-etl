import json
from pathlib import Path

from etl.extract import ErrorExtraccion, buscar_pagina, obtener_cotizacion, valor_cotizacion
from etl.http_client import get_registrado

MAXIMO_LOTE = 20
DIRECTORIO_PRUEBA = Path("fixtures/api")


class FuenteArchivos:
    """Lee respuestas con la forma de la API desde archivos locales."""

    def __init__(self, directorio=DIRECTORIO_PRUEBA):
        self.directorio = Path(directorio)
        self._detalle = None

    def _leer(self, nombre):
        ruta = self.directorio / nombre
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise ErrorExtraccion("EXT-501", f"No se encontró el archivo {ruta}")

    def monedas(self):
        return self._leer("currencies.json")

    def cotizacion(self):
        return valor_cotizacion(self._leer("currency_conversions.json"))

    def buscar(self, offset):
        ruta = self.directorio / f"search_offset_{offset}.json"
        if not ruta.exists():
            return []
        return self._leer(ruta.name).get("results", [])

    def detalle(self, ids):
        if len(ids) > MAXIMO_LOTE:
            raise ValueError(f"El detalle admite hasta {MAXIMO_LOTE} ids por llamada")
        if self._detalle is None:
            self._detalle = {e["id"]: e for e in self._leer("items_bulk.json")}
        faltante = {
            "status_code": 404,
            "body": {"message": "Item not found", "error": "not_found", "status": 404, "cause": []},
        }
        return [self._detalle.get(i, {"id": i, **faltante}) for i in ids]


class FuenteHTTP:
    """Llama a la API real con el mismo formato de salida que FuenteArchivos."""

    def __init__(self, config, token):
        self.config = config
        self.token = token

    def monedas(self):
        ruta = self.config["api"]["endpoints"]["monedas"]
        respuesta = get_registrado(self.config, ruta, token=self.token)
        if respuesta.status_code != 200:
            raise ErrorExtraccion("EXT-401", f"Monedas: HTTP {respuesta.status_code}")
        return respuesta.json()

    def cotizacion(self):
        return obtener_cotizacion(self.config, self.token)

    def buscar(self, offset):
        return buscar_pagina(self.config, offset, self.token)

    def detalle(self, ids):
        if len(ids) > MAXIMO_LOTE:
            raise ValueError(f"El detalle admite hasta {MAXIMO_LOTE} ids por llamada")
        ruta = self.config["api"]["endpoints"].get("items_bulk", "/items/bulk")
        respuesta = get_registrado(
            self.config, ruta, token=self.token, parametros={"ids": ",".join(ids)}
        )
        if respuesta.status_code != 200:
            raise ErrorExtraccion("EXT-301", f"Detalle: HTTP {respuesta.status_code}")
        datos = respuesta.json()
        if not isinstance(datos, list):
            raise ErrorExtraccion("EXT-302", "Detalle: formato inesperado")
        return datos