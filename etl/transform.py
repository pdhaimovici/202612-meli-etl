import unicodedata

def _normalizar(texto):
    sin_tildes = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sin_tildes if not unicodedata.combining(c)).lower().strip()


def clasificar_garantia(garantia_cruda):
    if garantia_cruda is None or not str(garantia_cruda).strip():
        return "desconocido"
    texto = _normalizar(str(garantia_cruda))
    negaciones = ("sin garantia", "no tiene garantia", "no incluye garantia", "no posee garantia")
    if any(n in texto for n in negaciones):
        return "no"
    if "garantia" in texto:
        return "si"
    return "desconocido"


def calcular_precio_usd(precio_publicacion, moneda_publicacion, cotizacion_ars_usd):
    if precio_publicacion is None:
        return None
    if moneda_publicacion == "USD":
        return round(float(precio_publicacion), 2)
    if moneda_publicacion == "ARS" and cotizacion_ars_usd:
        return round(precio_publicacion * cotizacion_ars_usd, 2)
    return None


def calcular_precio_ars(precio_publicacion, moneda_publicacion, cotizacion_ars_usd):
    if precio_publicacion is None:
        return None
    if moneda_publicacion == "ARS":
        return round(float(precio_publicacion), 2)
    if moneda_publicacion == "USD" and cotizacion_ars_usd:
        return round(precio_publicacion / cotizacion_ars_usd, 2)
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
    moneda = crudo["moneda_publicacion"]
    precio = crudo.get("precio_publicacion")
    precio = precio if isinstance(precio, (int, float)) and precio > 0 else None
    precio_usd = calcular_precio_usd(precio, moneda, cotizacion_ars_usd)
    return {
        "job_run": job_run,
        "item_id": crudo["item_id"],
        "seller_id": crudo["seller_id"],
        "titulo": crudo["titulo"],
        "modelo": crudo.get("modelo"),
        "category_id": crudo.get("category_id"),
        "ventas_crudas": crudo.get("ventas_crudas"),
        "moneda_publicacion": moneda,
        "precio_publicacion": precio,
        "tipo_cambio_ars_usd": cotizacion_ars_usd,
        "precio_ars": calcular_precio_ars(precio, moneda, cotizacion_ars_usd),
        "precio_usd": precio_usd,
        "es_atipico": marcar_atipico(precio_usd, *limites),
        "condicion": crudo["condicion"],
        "garantia_estado": clasificar_garantia(crudo["garantia_cruda"]),
        "garantia_cruda": crudo["garantia_cruda"],
        "envio_modo": crudo.get("envio_modo"),
        "envio_logistica": traducir_logistica(crudo["envio_logistica"]),
        "envio_gratis": crudo["envio_gratis"],
        "ventas_declaradas": crudo["ventas_declaradas"],
        "data_source": data_source,
    }

def deduplicar(crudas):
    vistos = set()
    unicas = []
    for c in crudas:
        clave = c.get("item_id")
        if clave is None or clave in vistos:
            continue
        vistos.add(clave)
        unicas.append(c)
    return unicas, len(crudas) - len(unicas)