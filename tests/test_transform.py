from etl.transform import (
    calcular_limites_atipicos,
    calcular_precio_usd,
    clasificar_garantia,
    marcar_atipico,
    traducir_logistica,
)


def test_garantia_tres_estados():
    assert clasificar_garantia("Sin garantía") == "no"
    assert clasificar_garantia("Garantía de fábrica: 12 meses") == "si"
    assert clasificar_garantia(None) == "desconocido"


def test_logistica_traduce_y_no_inventa():
    assert traducir_logistica("fulfillment") == "Full"
    assert traducir_logistica(None) is None
    assert traducir_logistica("valor_nuevo") == "Otro"


def test_precio_usd():
    assert calcular_precio_usd(1000000, "ARS", 0.0007) == 700.0
    assert calcular_precio_usd(500, "USD", 0.0007) == 500.0
    assert calcular_precio_usd(1000, "ARS", None) is None
    assert calcular_precio_usd(1000, "EUR", 0.0007) is None


def test_atipicos():
    inferior, superior = calcular_limites_atipicos([100, 105, 110, 108, 102, 5000])
    assert marcar_atipico(5000, inferior, superior) is True
    assert marcar_atipico(105, inferior, superior) is False

def test_garantia_normaliza_y_niega():
    assert clasificar_garantia("SIN GARANTIA") == "no"
    assert clasificar_garantia("Sin garantia") == "no"
    assert clasificar_garantia("No tiene garantía") == "no"
    assert clasificar_garantia("Garantia de fabrica") == "si"
    assert clasificar_garantia("12 meses") == "desconocido"
    assert clasificar_garantia("   ") == "desconocido"


def test_deduplicar():
    from etl.transform import deduplicar
    unicas, descartadas = deduplicar(
        [{"item_id": "A"}, {"item_id": "A"}, {"item_id": None}, {"item_id": "B"}]
    )
    assert [u["item_id"] for u in unicas] == ["A", "B"]
    assert descartadas == 2