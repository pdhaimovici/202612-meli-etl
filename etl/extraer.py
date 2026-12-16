from etl.extract import ErrorExtraccion
from etl.fuentes import MAXIMO_LOTE
from etl.mapeo import mapear_publicacion


def _validar_monedas(config, fuente):
    conocidas = {m.get("id") for m in fuente.monedas()}
    for clave in ("origen", "destino"):
        codigo = config["moneda"][clave]
        if codigo not in conocidas:
            raise ErrorExtraccion("EXT-402", f"Moneda no reconocida por la API: {codigo}")


def _listar_ids(config, fuente, descartes):
    """Recorre la búsqueda de a 50 y devuelve (ids a pedir, publicaciones leídas)."""
    extraccion = config["extraccion"]
    tamano = extraccion["tamano_pagina"]
    tope = extraccion.get("max_registros_por_corrida")
    condicion_nueva = config["mercadolibre"].get("condicion_valor", "new")

    ids, vistos = [], set()
    leidos, offset = 0, 0
    while tope is None or leidos < tope:
        pagina = fuente.buscar(offset)
        if tope is not None:
            pagina = pagina[: tope - leidos]
        for resultado in pagina:
            leidos += 1
            item_id = resultado.get("id")
            if not item_id:
                descartes["sin_id"] += 1
            elif item_id in vistos:
                descartes["duplicadas"] += 1
            else:
                vistos.add(item_id)
                if resultado.get("condition") == condicion_nueva:
                    ids.append(item_id)
                else:
                    descartes["no_nuevas_busqueda"] += 1
        if len(pagina) < tamano:
            break
        offset += tamano
    return ids, leidos


def extraer(config, fuente):
    """Extrae publicaciones nuevas con el mismo código para la API real y los archivos de prueba.

    Devuelve (filas crudas, cotización, publicaciones leídas, descartes por motivo).
    """
    ml = config["mercadolibre"]
    condicion_nueva = ml.get("condicion_valor", "new")
    id_nuevo = str(ml.get("condicion_nueva_id", ""))
    categoria = ml["categoria"]
    lote = min(config["extraccion"].get("tamano_lote_detalle", MAXIMO_LOTE), MAXIMO_LOTE)

    _validar_monedas(config, fuente)
    cotizacion = fuente.cotizacion()

    descartes = {
        "sin_id": 0,
        "duplicadas": 0,
        "no_nuevas_busqueda": 0,
        "error_detalle": 0,
        "no_nuevas_detalle": 0,
        "otra_categoria": 0,
    }
    ids, leidos = _listar_ids(config, fuente, descartes)

    crudas = []
    for inicio in range(0, len(ids), lote):
        for entrada in fuente.detalle(ids[inicio:inicio + lote]):
            cruda = mapear_publicacion(entrada, id_nuevo)
            if cruda is None:
                descartes["error_detalle"] += 1
            elif cruda["condicion"] != condicion_nueva:
                descartes["no_nuevas_detalle"] += 1
            elif cruda["category_id"] not in (None, categoria):
                descartes["otra_categoria"] += 1
            else:
                crudas.append(cruda)
    return crudas, cotizacion, leidos, descartes