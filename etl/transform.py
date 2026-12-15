def clasificar_garantia(garantia_cruda):
    if garantia_cruda is None:
        return "desconocido"
    texto = garantia_cruda.lower()
    if "sin garantía" in texto:
        return "no"
    if "garantía" in texto:
        return "si"
    return "desconocido"


def calcular_precio_usd(precio_original, moneda_original, cotizacion_ars_usd):
    if moneda_original == "USD":
        return float(precio_original)
    if moneda_original == "ARS" and cotizacion_ars_usd:
        return round(precio_original * cotizacion_ars_usd, 2)
    return None

NOMBRES_LOGISTICA = {
    "fulfillment": "Full",
    "cross_docking": "Colecta",
    "xd_drop_off": "Places",
    "self_service": "Flex",
    "drop_off": "Drop off",
}


def traducir_logistica(envio_logistica):
    if envio_logistica is None:
        return None
    return NOMBRES_LOGISTICA.get(envio_logistica, "Otro")

def marcar_atipicos(precios_usd):
    validos = sorted(p for p in precios_usd if p is not None)
    if len(validos) < 4:
        return [False] * len(precios_usd)

    def cuantil(lista, q):
        posicion = (len(lista) - 1) * q
        base = int(posicion)
        resto = posicion - base
        if base + 1 < len(lista):
            return lista[base] + resto * (lista[base + 1] - lista[base])
        return lista[base]

    q1 = cuantil(validos, 0.25)
    q3 = cuantil(validos, 0.75)
    rango = q3 - q1
    minimo = q1 - 1.5 * rango
    maximo = q3 + 1.5 * rango
    return [p is not None and (p < minimo or p > maximo) for p in precios_usd]



def calcular_limites_atipicos(precios):
    validos = sorted(p for p in precios if p is not None)
    if len(validos) < 4:
        return None, None
    n = len(validos)
    q1 = validos[n // 4]
    q3 = validos[(3 * n) // 4]
    rango = q3 - q1
    return q1 - 1.5 * rango, q3 + 1.5 * rango


def marcar_atipico(precio, limite_inferior, limite_superior):
    if precio is None or limite_inferior is None:
        return False
    return precio < limite_inferior or precio > limite_superior


from datetime import datetime, timezone


def nuevo_job_run():
    return datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)


def transformar_publicacion(crudo, cotizacion_ars_usd, job_run, data_source, limites):
    precio_usd = calcular_precio_usd(
        crudo["precio_original"], crudo["moneda_original"], cotizacion_ars_usd
    )
    return {
        "job_run": job_run,
        "item_id": crudo["item_id"],
        "seller_id": crudo["seller_id"],
        "titulo": crudo["titulo"],
        "moneda_original": crudo["moneda_original"],
        "precio_original": crudo["precio_original"],
        "precio_usd": precio_usd,
        "condicion": crudo["condicion"],
        "garantia_estado": clasificar_garantia(crudo["garantia_cruda"]),
        "garantia_cruda": crudo["garantia_cruda"],
        "envio_logistica": traducir_logistica(crudo["envio_logistica"]),
        "envio_gratis": crudo["envio_gratis"],
        "ventas_declaradas": crudo["ventas_declaradas"],
        "es_atipico": marcar_atipico(precio_usd, *limites),
        "data_source": data_source,
    }