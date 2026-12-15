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