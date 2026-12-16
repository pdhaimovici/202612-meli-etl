"""Genera respuestas SINTETICAS con la forma documentada de la API de Mercado Libre.

Sirve para probar la extraccion completa (paginado de 50, detalle por lote, filtros,
deduplicacion y errores) sin credenciales. Ningun dato describe el mercado real.

Uso:  python tools/generar_contratos.py
Sale: fixtures/api/*.json y fixtures/api/CASOS.md
"""
import json
import random
from pathlib import Path

SEMILLA = 42
SALIDA = Path("fixtures/api")
TASA_ARS_USD = 0.0007          # Estimacion propia (USD por ARS); no es dato de la API
PAGINA = 50
UNICAS = 131                   # publicaciones distintas
REPETIDAS = 6                  # apariciones extra, para probar la deduplicacion (total 137)
CATEGORIA = "MLA1055"
CATEGORIA_ACCESORIOS = "MLASIM-ACC"   # ficticia

# Referencia de precios del A17 en pesos (observada en seguidores de precios publicos, sep-dic 2026):
# 128 GB ~ 255.000 a 430.000; 256 GB ~ 380.000 a 600.000. Rangos usados aqui: estimacion propia.
RANGOS_PRECIO = {"128GB": (255_000, 430_000), "256GB": (380_000, 600_000)}

GARANTIAS = [
    {"warranty": None, "sale_terms": [
        {"id": "WARRANTY_TYPE", "value_id": "2230279", "value_name": "Garantía de fábrica"},
        {"id": "WARRANTY_TIME", "value_name": "12 meses"}]},
    {"warranty": None, "sale_terms": [
        {"id": "WARRANTY_TYPE", "value_id": "2230280", "value_name": "Garantía del vendedor"},
        {"id": "WARRANTY_TIME", "value_name": "6 meses"}]},
    {"warranty": "Sin garantía", "sale_terms": []},
    {"warranty": "SIN GARANTIA", "sale_terms": []},
    {"warranty": "Garantía de fábrica: 12 meses", "sale_terms": []},
    {"warranty": "No tiene garantía", "sale_terms": []},
    {"warranty": None, "sale_terms": []},
    {"warranty": "12 meses", "sale_terms": []},
]
LOGISTICAS = ["fulfillment", "cross_docking", "xd_drop_off", "self_service", "drop_off", "not_specified"]
PESOS_LOGISTICA = [18, 22, 14, 13, 15, 10]
CONDICIONES = {"used": ("2230581", "Usado"), "refurbished": ("2230582", "Reacondicionado"),
               "open_box": ("46759135", "Caja abierta"), "new": ("2230284", "Nuevo")}

# Rol de cada publicacion especial: (nombre, cantidad)
ROLES = [
    ("usado_en_busqueda", 4), ("usado_solo_en_detalle", 3), ("reacondicionado", 1), ("caja_abierta", 1),
    ("accesorio", 5), ("moneda_usd", 2), ("moneda_otra", 1), ("precio_cero", 1), ("precio_nulo", 1),
    ("sin_vendedor", 2), ("error_detalle", 3), ("sin_envio", 3), ("atipico_alto", 2),
]


def escribir(nombre, contenido):
    ruta = SALIDA / nombre
    ruta.write_text(json.dumps(contenido, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def armar_publicaciones(rng):
    ids = [f"MLASIM{i:04d}" for i in range(1, UNICAS + 1)]
    orden = ids[:]
    rng.shuffle(orden)
    roles, cursor = {}, 0
    for rol, cantidad in ROLES:
        roles[rol] = orden[cursor:cursor + cantidad]
        cursor += cantidad
    rol_de = {i: r for r, lista in roles.items() for i in lista}
    vendedores = list(range(1000, 1030))
    pesos = [30 - i for i in range(30)]
    publicaciones = []
    for item_id in ids:
        rol = rol_de.get(item_id)
        red = rng.choice(["4G", "5G"])
        memoria = rng.choice(["128GB", "256GB"])
        ram = "4GB" if memoria == "128GB" else "8GB"
        color = rng.choice(["Negro", "Gris", "Celeste"])
        titulo = f"Samsung Galaxy A17 {red} {memoria} {ram} RAM {color}"
        minimo, maximo = RANGOS_PRECIO[memoria]
        precio = int(round(rng.uniform(minimo, maximo), -3))
        moneda, categoria, condicion = "ARS", CATEGORIA, "new"
        if rol == "accesorio":
            titulo = rng.choice(["Funda Protectora", "Vidrio Templado", "Cargador Rápido"]) + " Samsung Galaxy A17"
            precio, categoria = int(round(rng.uniform(8_000, 30_000), -2)), CATEGORIA_ACCESORIOS
        elif rol == "moneda_usd":
            precio, moneda = int(rng.uniform(220, 420)), "USD"
        elif rol == "moneda_otra":
            precio, moneda = int(rng.uniform(1_200, 2_200)), "BRL"
        elif rol == "precio_cero":
            precio = 0
        elif rol == "precio_nulo":
            precio = None
        elif rol == "atipico_alto":
            precio = rng.choice([1_350_000, 1_420_000])
        if rol in ("usado_en_busqueda", "usado_solo_en_detalle"):
            condicion = "used"
        elif rol == "reacondicionado":
            condicion = "refurbished"
        elif rol == "caja_abierta":
            condicion = "open_box"
        vendedor = None if rol == "sin_vendedor" else rng.choices(vendedores, weights=pesos)[0]
        logistica = rng.choices(LOGISTICAS, weights=PESOS_LOGISTICA)[0]
        envio = {"mode": "me2", "methods": [], "tags": [], "dimensions": None, "local_pick_up": False,
                 "free_shipping": rng.random() < 0.45, "logistic_type": logistica, "store_pick_up": False}
        if logistica == "not_specified":
            envio["mode"] = rng.choice(["not_specified", "custom", "me1"])
        if rol == "sin_envio":
            envio = None
        garantia = {"warranty": None, "sale_terms": []} if rol == "accesorio" else rng.choice(GARANTIAS)
        publicaciones.append({
            "id": item_id, "rol": rol, "titulo": titulo, "precio": precio, "moneda": moneda,
            "categoria": categoria, "condicion": condicion, "vendedor": vendedor, "envio": envio,
            "garantia": garantia, "sold_quantity": int(rng.expovariate(1 / 150)) if rng.random() < 0.7 else None,
            "original": int(precio * 1.25) if precio and rng.random() < 0.35 else None,
        })
    return publicaciones


def resultado_busqueda(p):
    condicion = "new" if p["rol"] == "usado_solo_en_detalle" else (
        "used" if p["condicion"] != "new" else "new")
    fila = {"id": p["id"], "title": p["titulo"], "price": p["precio"], "currency_id": p["moneda"],
            "condition": condicion, "category_id": p["categoria"]}
    fila["seller"] = {"id": p["vendedor"]} if p["vendedor"] is not None else {}
    return fila


def detalle(p):
    if p["rol"] == "error_detalle":
        return None
    valor = CONDICIONES[p["condicion"]]
    cuerpo = {
        "id": p["id"], "title": p["titulo"], "seller_id": p["vendedor"], "category_id": p["categoria"],
        "price": p["precio"], "base_price": p["precio"], "original_price": p["original"],
        "currency_id": p["moneda"], "condition": "new" if p["condicion"] == "new" else "used",
        "attributes": [
            {"id": "BRAND", "value_id": "206", "value_name": "Samsung"},
            {"id": "MODEL", "value_name": "A17"},
            {"id": "ITEM_CONDITION", "value_id": valor[0], "value_name": valor[1]},
        ],
        "sale_terms": p["garantia"]["sale_terms"], "warranty": p["garantia"]["warranty"],
        "shipping": p["envio"], "listing_type_id": "gold_pro",
        "catalog_product_id": None, "catalog_listing": False,
    }
    if p["sold_quantity"] is not None:
        cuerpo["sold_quantity"] = p["sold_quantity"]
    return {"id": p["id"], "status_code": 200, "body": cuerpo}


def main():
    rng = random.Random(SEMILLA)
    SALIDA.mkdir(parents=True, exist_ok=True)
    publicaciones = armar_publicaciones(rng)
    por_id = {p["id"]: p for p in publicaciones}

    # Busqueda: unicas + repetidas insertadas mas adelante (otra pagina)
    secuencia = [p["id"] for p in publicaciones]
    for k, posicion in enumerate((52, 58, 77, 104, 113, 125)[:REPETIDAS]):
        secuencia.insert(posicion, secuencia[k * 3])
    total = len(secuencia)
    for offset in range(0, total, PAGINA):
        pagina = [resultado_busqueda(por_id[i]) for i in secuencia[offset:offset + PAGINA]]
        escribir(f"search_offset_{offset}.json", {
            "site_id": "MLA", "query": "samsung galaxy a17",
            "paging": {"total": total, "primary_results": total, "offset": offset, "limit": PAGINA},
            "results": pagina})

    # Detalle: entradas de /items/bulk (una por publicacion distinta); algunas con error
    errores = [(404, "not_found", "Item not found"), (403, "forbidden", "forbidden"), (404, "not_found", "Item not found")]
    entradas, k = [], 0
    for p in publicaciones:
        entrada = detalle(p)
        if entrada is None:
            codigo, error, mensaje = errores[k % len(errores)]
            k += 1
            entrada = {"id": p["id"], "status_code": codigo,
                       "body": {"message": mensaje, "error": error, "status": codigo, "cause": []}}
        entradas.append(entrada)
    escribir("items_bulk.json", entradas)

    escribir("currencies.json", [
        {"id": "ARS", "symbol": "$", "description": "Peso argentino", "decimal_places": 2},
        {"id": "USD", "symbol": "US$", "description": "Dólar", "decimal_places": 2},
        {"id": "BRL", "symbol": "R$", "description": "Real", "decimal_places": 2}])
    escribir("currency_conversions.json", {
        "currency_base": "ARS", "currency_quote": "USD", "rate": TASA_ARS_USD,
        "inv_rate": round(1 / TASA_ARS_USD, 8), "creation_date": "2026-12-15T15:05:33.000+00:00"})
    escribir("currency_conversions_formato_anterior.json", {
        "currency_base": "ARS", "currency_quote": "USD", "ratio": TASA_ARS_USD})

    lineas = ["# Casos incluidos en los datos sinteticos", "",
              f"Total en la busqueda: {total} apariciones; publicaciones distintas: {len(publicaciones)}; "
              f"repetidas: {total - len(publicaciones)}.", "",
              "| Caso | Cantidad | Publicaciones |", "|---|---|---|"]
    for rol, _ in ROLES:
        ids = [p["id"] for p in publicaciones if p["rol"] == rol]
        lineas.append(f"| {rol} | {len(ids)} | {', '.join(ids)} |")
    repetidas = sorted({i for i in secuencia if secuencia.count(i) > 1})
    lineas.append(f"| repetida_en_busqueda | {len(repetidas)} | {', '.join(repetidas)} |")
    (SALIDA / "CASOS.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"Listo: {total} resultados de busqueda, {len(entradas)} entradas de detalle en {SALIDA}")


if __name__ == "__main__":
    main()
