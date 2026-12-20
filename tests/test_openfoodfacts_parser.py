"""Tests unitarios del parseo de productos de Open Food Facts."""

from app.integrations.openfoodfacts import parse_product


def _raw(**overrides):
    product = {
        "code": "7790000000001",
        "product_name": "Alfajor de chocolate",
        "brands": "Marca Uno, Marca Dos",
        "nutriments": {
            "energy-kcal_100g": 450,
            "proteins_100g": 5.2,
            "carbohydrates_100g": 62.4,
            "fat_100g": 20.1,
        },
    }
    product.update(overrides)
    return product


def test_parses_complete_product():
    product = parse_product(_raw())
    assert product is not None
    assert product.name == "Alfajor de chocolate"
    assert product.brand == "Marca Uno"  # nos quedamos con la primera marca
    assert product.calories_per_100g == 450
    assert product.carbs_per_100g == 62.4


def test_prefers_spanish_name():
    product = parse_product(_raw(product_name="Chocolate alfajor", product_name_es="Alfajor"))
    assert product.name == "Alfajor"


def test_converts_kilojoules_when_kcal_is_missing():
    product = parse_product(_raw(nutriments={"energy_100g": 1046, "fat_100g": 10}))
    assert product.calories_per_100g == 250.0
    assert product.protein_per_100g == 0  # macros faltantes cuentan como 0


def test_values_as_strings_are_accepted():
    product = parse_product(_raw(nutriments={"energy-kcal_100g": "120", "proteins_100g": "3"}))
    assert product.calories_per_100g == 120
    assert product.protein_per_100g == 3


def test_without_energy_returns_none():
    assert parse_product(_raw(nutriments={"proteins_100g": 10})) is None


def test_without_name_returns_none():
    assert parse_product(_raw(product_name="", product_name_es=None)) is None


def test_inconsistent_values_return_none():
    # Datos cargados mal: más de 100 g de macros en 100 g de producto.
    bad = {"energy-kcal_100g": 400, "proteins_100g": 60, "carbohydrates_100g": 60}
    assert parse_product(_raw(nutriments=bad)) is None
    assert parse_product(_raw(nutriments={"energy-kcal_100g": 5000})) is None
    assert parse_product(_raw(nutriments={"energy-kcal_100g": "mucho"})) is None
