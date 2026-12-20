from httpx import AsyncClient

from tests.conftest import create_user_and_login

FOODS = "/api/v1/foods"
MEALS = "/api/v1/meals"

ARROZ = {
    "name": "Arroz blanco cocido",
    "calories_per_100g": 130,
    "protein_per_100g": 2.7,
    "carbs_per_100g": 28,
    "fat_per_100g": 0.3,
}


async def _create_food(client: AsyncClient, headers, data=ARROZ) -> int:
    response = await client.post(FOODS, json=data, headers=headers)
    return response.json()["id"]


async def test_log_meal_scales_nutrition(client: AsyncClient, auth_headers):
    food_id = await _create_food(client, auth_headers)
    response = await client.post(
        MEALS,
        json={
            "food_id": food_id,
            "quantity_g": 200,
            "meal_type": "lunch",
            "eaten_on": "2026-12-20",
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["calories"] == 260
    assert body["carbs_g"] == 56
    assert body["food_name"] == "Arroz blanco cocido"


async def test_day_summary_totals_and_goal(client: AsyncClient, auth_headers):
    await client.patch("/api/v1/users/me", json={"daily_calorie_goal": 2000}, headers=auth_headers)
    food_id = await _create_food(client, auth_headers)
    for quantity, meal in [(100, "lunch"), (150, "dinner")]:
        await client.post(
            MEALS,
            json={
                "food_id": food_id,
                "quantity_g": quantity,
                "meal_type": meal,
                "eaten_on": "2026-12-20",
            },
            headers=auth_headers,
        )
    # Otro día: no tiene que sumar.
    await client.post(
        MEALS,
        json={
            "food_id": food_id,
            "quantity_g": 500,
            "meal_type": "lunch",
            "eaten_on": "2026-12-19",
        },
        headers=auth_headers,
    )

    response = await client.get(MEALS, params={"date": "2026-12-20"}, headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert len(body["entries"]) == 2
    assert body["totals"]["calories"] == 325  # 130 + 195
    assert body["calorie_goal"] == 2000
    assert body["remaining_calories"] == 1675


async def test_empty_day(client: AsyncClient, auth_headers):
    response = await client.get(MEALS, params={"date": "2026-01-01"}, headers=auth_headers)
    body = response.json()
    assert body["entries"] == []
    assert body["totals"]["calories"] == 0
    assert body["remaining_calories"] is None  # sin objetivo definido


async def test_history_survives_food_edit_and_delete(client: AsyncClient, auth_headers):
    food_id = await _create_food(client, auth_headers)
    await client.post(
        MEALS,
        json={
            "food_id": food_id,
            "quantity_g": 100,
            "meal_type": "lunch",
            "eaten_on": "2026-12-20",
        },
        headers=auth_headers,
    )
    await client.patch(f"{FOODS}/{food_id}", json={"calories_per_100g": 300}, headers=auth_headers)
    await client.delete(f"{FOODS}/{food_id}", headers=auth_headers)

    body = (await client.get(MEALS, params={"date": "2026-12-20"}, headers=auth_headers)).json()
    assert body["entries"][0]["calories"] == 130
    assert body["entries"][0]["food_name"] == "Arroz blanco cocido"


async def test_update_quantity_rescales(client: AsyncClient, auth_headers):
    food_id = await _create_food(client, auth_headers)
    entry_id = (
        await client.post(
            MEALS,
            json={"food_id": food_id, "quantity_g": 100, "meal_type": "lunch"},
            headers=auth_headers,
        )
    ).json()["id"]

    response = await client.patch(
        f"{MEALS}/{entry_id}", json={"quantity_g": 50}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["calories"] == 65


async def test_cannot_log_other_users_food(client: AsyncClient, auth_headers):
    food_id = await _create_food(client, auth_headers)
    other = await create_user_and_login(client, email="beto@example.com")
    response = await client.post(
        MEALS, json={"food_id": food_id, "quantity_g": 100, "meal_type": "lunch"}, headers=other
    )
    assert response.status_code == 404


async def test_delete_entry(client: AsyncClient, auth_headers):
    food_id = await _create_food(client, auth_headers)
    entry_id = (
        await client.post(
            MEALS,
            json={"food_id": food_id, "quantity_g": 100, "meal_type": "snack"},
            headers=auth_headers,
        )
    ).json()["id"]
    assert (await client.delete(f"{MEALS}/{entry_id}", headers=auth_headers)).status_code == 204
    assert (await client.delete(f"{MEALS}/{entry_id}", headers=auth_headers)).status_code == 404


async def test_invalid_meal_type_is_rejected(client: AsyncClient, auth_headers):
    food_id = await _create_food(client, auth_headers)
    response = await client.post(
        MEALS,
        json={"food_id": food_id, "quantity_g": 100, "meal_type": "brunch"},
        headers=auth_headers,
    )
    assert response.status_code == 422
