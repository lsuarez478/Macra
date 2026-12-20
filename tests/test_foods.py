from httpx import AsyncClient

from tests.conftest import create_user_and_login

FOODS = "/api/v1/foods"

MILANESA = {
    "name": "Milanesa de carne",
    "calories_per_100g": 250,
    "protein_per_100g": 20,
    "carbs_per_100g": 12,
    "fat_per_100g": 14,
}


async def test_create_and_get_food(client: AsyncClient, auth_headers):
    created = await client.post(FOODS, json=MILANESA, headers=auth_headers)
    assert created.status_code == 201
    food_id = created.json()["id"]

    response = await client.get(f"{FOODS}/{food_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Milanesa de carne"


async def test_macros_over_100g_are_rejected(client: AsyncClient, auth_headers):
    bad = {**MILANESA, "protein_per_100g": 60, "carbs_per_100g": 30, "fat_per_100g": 20}
    response = await client.post(FOODS, json=bad, headers=auth_headers)
    assert response.status_code == 422


async def test_list_with_search_and_pagination(client: AsyncClient, auth_headers):
    for name in ["Alfajor de maicena", "Alfajor triple", "Medialuna de manteca"]:
        await client.post(FOODS, json={**MILANESA, "name": name}, headers=auth_headers)

    response = await client.get(FOODS, params={"q": "alfajor", "limit": 1}, headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert len(body["items"]) == 1
    assert body["items"][0]["name"] == "Alfajor de maicena"


async def test_search_treats_percent_as_literal(client: AsyncClient, auth_headers):
    await client.post(FOODS, json={**MILANESA, "name": "Leche"}, headers=auth_headers)
    response = await client.get(FOODS, params={"q": "%"}, headers=auth_headers)
    assert response.json()["total"] == 0


async def test_update_food(client: AsyncClient, auth_headers):
    food_id = (await client.post(FOODS, json=MILANESA, headers=auth_headers)).json()["id"]
    response = await client.patch(
        f"{FOODS}/{food_id}", json={"calories_per_100g": 270}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["calories_per_100g"] == 270


async def test_update_cannot_null_required_field(client: AsyncClient, auth_headers):
    food_id = (await client.post(FOODS, json=MILANESA, headers=auth_headers)).json()["id"]
    response = await client.patch(f"{FOODS}/{food_id}", json={"name": None}, headers=auth_headers)
    assert response.status_code == 422


async def test_update_rejects_macros_over_100g(client: AsyncClient, auth_headers):
    food_id = (await client.post(FOODS, json=MILANESA, headers=auth_headers)).json()["id"]
    response = await client.patch(
        f"{FOODS}/{food_id}", json={"protein_per_100g": 90}, headers=auth_headers
    )
    assert response.status_code == 422


async def test_delete_food(client: AsyncClient, auth_headers):
    food_id = (await client.post(FOODS, json=MILANESA, headers=auth_headers)).json()["id"]
    assert (await client.delete(f"{FOODS}/{food_id}", headers=auth_headers)).status_code == 204
    assert (await client.get(f"{FOODS}/{food_id}", headers=auth_headers)).status_code == 404


async def test_users_cannot_see_each_others_foods(client: AsyncClient, auth_headers):
    food_id = (await client.post(FOODS, json=MILANESA, headers=auth_headers)).json()["id"]
    other = await create_user_and_login(client, email="beto@example.com")

    assert (await client.get(f"{FOODS}/{food_id}", headers=other)).status_code == 404
    assert (await client.delete(f"{FOODS}/{food_id}", headers=other)).status_code == 404
    assert (await client.get(FOODS, headers=other)).json()["total"] == 0
