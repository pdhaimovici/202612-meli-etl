import random

DATA_SOURCE = "SIMULATED"

LOGISTICAS = ["fulfillment", "cross_docking", "xd_drop_off", "self_service", "drop_off", None]
GARANTIAS = [
    "Garantía de fábrica: 12 meses",
    "Garantía del vendedor: 6 meses",
    "Sin garantía",
    None,
]


def generar_vendedores(cantidad=30, semilla=42):
    azar = random.Random(semilla)
    vendedores = []
    for i in range(cantidad):
        vendedores.append(
            {
                "seller_id": 1000 + i,
                "apodo": f"VENDEDOR_SIM_{i}",
                "nivel_reputacion": azar.choice(["green", "yellow", "orange", None]),
                "transacciones_total": azar.choice([azar.randint(10, 5000), None]),
            }
        )
    return vendedores


def generar_publicaciones(vendedores, cantidad=120, semilla=42):
    azar = random.Random(semilla)
    publicaciones = []
    for i in range(cantidad):
        vendedor = azar.choice(vendedores)
        publicaciones.append(
            {
                "item_id": f"MLASIM{i:06d}",
                "seller_id": vendedor["seller_id"],
                "titulo": f"Samsung Galaxy A17 128GB simulado {i}",
                "moneda_publicacion": "ARS",
                "precio_publicacion": azar.randint(900000, 1800000),
                "condicion": "new",
                "garantia_cruda": azar.choice(GARANTIAS),
                "envio_logistica": azar.choice(LOGISTICAS),
                "envio_gratis": azar.choice([True, False]),
                "ventas_declaradas": azar.choice([azar.randint(0, 300), None]),
            }
        )
    return publicaciones