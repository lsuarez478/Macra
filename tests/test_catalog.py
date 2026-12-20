import httpx
from httpx import AsyncClient

from app.core.cache import InMemoryCache, RedisCache
from tests.conftest import create_user_and_login

SEARCH = "/api/v1/catalog/search"
BARCODE = "/api/v1/catalog/barcode"

DULCE_DE_LECHE = {
    "code": "7790000000018",
    "product_name": "Dulce de leche clásico",
    "brands": "La Vaquita",
    "nutriments": {
        "energy-kcal_100g": 315,
        "proteins_100g": 6.8,
        "carbohydrates_100g": 54,
        "fat_100g": 7.5,
    },
}


# --- Importar por código de barras ---------------------------------------------------


async def test_import_creates_public_food(client: AsyncClient, auth_headers, fake_off):
    fake_off.products["7790000000018"] = DULCE_DE_LECHE

    response = await client.post(f"{BARCODE}/7790000000018", headers=auth_headers)
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Dulce de leche clásico"
    assert body["brand"] == "La Vaquita"
    assert body["is_public"] is True
    assert "owner_id" not in body


async def test_second_import_uses_database(client: AsyncClient, auth_headers, fake_off):
    fake_off.products["7790000000018"] = DULCE_DE_LECHE
    first = await client.post(f"{BARCODE}/7790000000018", headers=auth_headers)

    # Otro usuario importa el mismo producto: recibe el mismo alimento.
    other = await create_user_and_login(client, email="beto@example.com")
    second = await client.post(f"{BARCODE}/7790000000018", headers=other)

    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert len(fake_off.calls) == 1  # Open Food Facts se consultó una sola vez


async def test_unknown_barcode_is_404_and_cached(client: AsyncClient, auth_headers, fake_off):
    for _ in range(3):
        response = await client.post(f"{BARCODE}/7790000000099", headers=auth_headers)
        assert response.status_code == 404
    assert len(fake_off.calls) == 1


async def test_product_without_nutrition_is_422(client: AsyncClient, auth_headers, fake_off):
    fake_off.products["7790000000025"] = {**DULCE_DE_LECHE, "nutriments": {}}
    for _ in range(2):
        response = await client.post(f"{BARCODE}/7790000000025", headers=auth_headers)
        assert response.status_code == 422
        assert "información nutricional" in response.json()["detail"]
    assert len(fake_off.calls) == 1


async def test_invalid_barcode_format(client: AsyncClient, auth_headers, fake_off):
    for barcode in ["abc12345", "123", "1" * 15]:
        response = await client.post(f"{BARCODE}/{barcode}", headers=auth_headers)
        assert response.status_code == 422
    assert fake_off.calls == []


async def test_catalog_requires_auth(client: AsyncClient):
    assert (await client.post(f"{BARCODE}/7790000000018")).status_code == 401
    assert (await client.get(SEARCH, params={"q": "leche"})).status_code == 401


# --- Errores de Open Food Facts ------------------------------------------------------


async def test_external_errors_return_503(client: AsyncClient, auth_headers, fake_off):
    cases = [
        500,
        429,
        httpx.ReadTimeout("timeout"),
        httpx.ConnectError("sin conexión"),
    ]
    for failure in cases:
        fake_off.fail_with = failure
        response = await client.post(f"{BARCODE}/7790000000018", headers=auth_headers)
        assert response.status_code == 503, failure
        assert response.json()["detail"]


async def test_external_error_is_not_cached(client: AsyncClient, auth_headers, fake_off):
    fake_off.products["7790000000018"] = DULCE_DE_LECHE
    fake_off.fail_with = 500
    assert (await client.post(f"{BARCODE}/7790000000018", headers=auth_headers)).status_code == 503

    fake_off.fail_with = None  # Open Food Facts se recupera
    assert (await client.post(f"{BARCODE}/7790000000018", headers=auth_headers)).status_code == 201


# --- Uso de alimentos públicos -------------------------------------------------------


async def test_public_food_can_be_logged_but_not_edited(
    client: AsyncClient, auth_headers, fake_off
):
    fake_off.products["7790000000018"] = DULCE_DE_LECHE
    food_id = (await client.post(f"{BARCODE}/7790000000018", headers=auth_headers)).json()["id"]

    meal = await client.post(
        "/api/v1/meals",
        json={"food_id": food_id, "quantity_g": 20, "meal_type": "snack"},
        headers=auth_headers,
    )
    assert meal.status_code == 201
    assert meal.json()["calories"] == 63

    # Nadie puede modificar ni borrar un alimento público.
    patch = await client.patch(
        f"/api/v1/foods/{food_id}", json={"calories_per_100g": 1}, headers=auth_headers
    )
    assert patch.status_code == 404
    assert (
        await client.delete(f"/api/v1/foods/{food_id}", headers=auth_headers)
    ).status_code == 404

    # Y no aparece mezclado con los alimentos propios.
    assert (await client.get("/api/v1/foods", headers=auth_headers)).json()["total"] == 0


# --- Búsqueda ------------------------------------------------------------------------


async def test_search_returns_only_usable_products(client: AsyncClient, auth_headers, fake_off):
    fake_off.search_results = [
        DULCE_DE_LECHE,
        {**DULCE_DE_LECHE, "code": "7790000000032", "nutriments": {}},  # sin datos
        {**DULCE_DE_LECHE, "code": "7790000000049", "product_name": ""},  # sin nombre
    ]
    response = await client.get(SEARCH, params={"q": "dulce de leche"}, headers=auth_headers)
    assert response.status_code == 200
    products = response.json()
    assert len(products) == 1
    assert products[0]["barcode"] == "7790000000018"


async def test_search_is_cached(client: AsyncClient, auth_headers, fake_off):
    fake_off.search_results = [DULCE_DE_LECHE]
    # Mayúsculas y espacios distintos cuentan como la misma búsqueda.
    for query in ["dulce de leche", "  Dulce  de LECHE "]:
        response = await client.get(SEARCH, params={"q": query}, headers=auth_headers)
        assert len(response.json()) == 1
    assert len(fake_off.calls) == 1


async def test_search_query_too_short(client: AsyncClient, auth_headers):
    response = await client.get(SEARCH, params={"q": "a"}, headers=auth_headers)
    assert response.status_code == 422


# --- Cache ---------------------------------------------------------------------------


async def test_in_memory_cache_expires():
    cache = InMemoryCache()
    await cache.set("clave", "valor", ttl_seconds=60)
    assert await cache.get("clave") == "valor"
    await cache.set("vencida", "valor", ttl_seconds=0)
    assert await cache.get("vencida") is None


async def test_redis_down_does_not_break_the_app():
    # Puerto donde no hay ningún Redis: la cache tiene que fallar sin lanzar errores.
    cache = RedisCache("redis://localhost:1/0")
    assert await cache.get("clave") is None
    await cache.set("clave", "valor", ttl_seconds=60)
    await cache.close()


async def test_concurrent_import_returns_existing_food(
    client: AsyncClient, auth_headers, fake_off, engine, monkeypatch
):
    """Simula dos pedidos simultáneos: los dos ven que el código no existe, pero
    otro pedido lo guarda primero. El índice único frena el duplicado y el
    segundo pedido devuelve el alimento que ya estaba."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app.models import Food
    from app.repositories.food import FoodRepository

    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    async with session_maker() as session:
        winner = Food(
            owner_id=None, barcode="7790000000018", name="Ya importado", calories_per_100g=315
        )
        session.add(winner)
        await session.commit()
        winner_id = winner.id

    original = FoodRepository.get_public_by_barcode
    calls = {"n": 0}

    async def first_lookup_misses(self, barcode):
        calls["n"] += 1
        return None if calls["n"] == 1 else await original(self, barcode)

    monkeypatch.setattr(FoodRepository, "get_public_by_barcode", first_lookup_misses)
    fake_off.products["7790000000018"] = DULCE_DE_LECHE

    response = await client.post(f"{BARCODE}/7790000000018", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == winner_id
