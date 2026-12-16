def _atributo(cuerpo, id_atributo):
    for atributo in cuerpo.get("attributes") or []:
        if atributo.get("id") == id_atributo:
            return atributo
    return None


def _termino_de_venta(cuerpo, id_termino):
    for termino in cuerpo.get("sale_terms") or []:
        if termino.get("id") == id_termino:
            return termino.get("value_name")
    return None


def garantia_cruda(cuerpo):
    tipo = _termino_de_venta(cuerpo, "WARRANTY_TYPE")
    if tipo:
        tiempo = _termino_de_venta(cuerpo, "WARRANTY_TIME")
        return f"{tipo}: {tiempo}" if tiempo else tipo
    texto = cuerpo.get("warranty")
    return texto if texto else None


def condicion(cuerpo, id_nuevo):
    declarada = cuerpo.get("condition")
    atributo = _atributo(cuerpo, "ITEM_CONDITION")
    if atributo and atributo.get("value_id") not in (None, id_nuevo):
        return declarada if declarada not in (None, "new") else "used"
    return declarada


def ventas(cuerpo):
    valor = cuerpo.get("sold_quantity")
    if valor is None:
        return None, None
    exacto = valor if isinstance(valor, int) and not isinstance(valor, bool) and valor >= 0 else None
    return exacto, str(valor)


def mapear_publicacion(entrada, id_nuevo):
    """Convierte una entrada del detalle (/items/bulk) a la fila cruda de listings.

    Devuelve None si la entrada no trae el cuerpo de la publicación (error en el lote).
    """
    cuerpo = entrada.get("body")
    if entrada.get("status_code") != 200 or not isinstance(cuerpo, dict):
        return None
    envio = cuerpo.get("shipping") or {}
    modelo = _atributo(cuerpo, "MODEL") or {}
    ventas_declaradas, ventas_crudas = ventas(cuerpo)
    return {
        "item_id": cuerpo.get("id") or entrada.get("id"),
        "seller_id": cuerpo.get("seller_id"),
        "titulo": cuerpo.get("title"),
        "modelo": modelo.get("value_name"),
        "category_id": cuerpo.get("category_id"),
        "condicion": condicion(cuerpo, id_nuevo),
        "moneda_publicacion": cuerpo.get("currency_id"),
        "precio_publicacion": cuerpo.get("price"),
        "garantia_cruda": garantia_cruda(cuerpo),
        "envio_modo": envio.get("mode"),
        "envio_logistica": envio.get("logistic_type"),
        "envio_gratis": envio.get("free_shipping"),
        "ventas_declaradas": ventas_declaradas,
        "ventas_crudas": ventas_crudas,
    }