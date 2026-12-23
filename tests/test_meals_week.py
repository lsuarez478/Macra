from httpx import AsyncClient

from tests.conftest import create_user_and_login

FOODS = "/api/v1/foods"
MEALS = "/api/v1/meals"
WEEK = "/api/v1/meals/week"

# 100 kcal cada 100 g, para que las cuentas sean fáciles de seguir.
AVENA = {
    "name": "Avena",
    "calories_per_100g": 100,
    "protein_per_100g": 10,
    "carbs_per_100g": 20,
    "fat_per_100g": 5,
}


async def _log(client: AsyncClient, headers, entries: list[tuple[str, float]]) -> None:
    """Crea un alimento y registra una comida por cada (fecha, gramos)."""
    food_id = (await client.post(FOODS, json=AVENA, headers=headers)).json()["id"]
    for day, quantity in entries:
        response = await client.post(
            MEALS,
            json={
                "food_id": food_id,
                "quantity_g": quantity,
                "meal_type": "lunch",
                "eaten_on": day,
            },
            headers=headers,
        )
        assert response.status_code == 201


async def test_week_goes_from_monday_to_sunday(client: AsyncClient, auth_headers):
    # El 14/12/2026 es lunes y el 20/12/2026 es domingo.
    for day in ("2026-12-14", "2026-12-16", "2026-12-20"):
        body = (await client.get(WEEK, params={"date": day}, headers=auth_headers)).json()
        assert body["week_start"] == "2026-12-14"
        assert body["week_end"] == "2026-12-20"
        assert len(body["days"]) == 7


async def test_week_totals_and_average(client: AsyncClient, auth_headers):
    await client.patch("/api/v1/users/me", json={"daily_calorie_goal": 2000}, headers=auth_headers)
    await _log(
        client,
        auth_headers,
        [
            ("2026-12-13", 900),  # domingo anterior: no cuenta
            ("2026-12-14", 100),
            ("2026-12-14", 200),
            ("2026-12-20", 500),
            ("2026-12-21", 900),  # lunes siguiente: no cuenta
        ],
    )

    response = await client.get(WEEK, params={"date": "2026-12-16"}, headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    calories = [day["totals"]["calories"] for day in body["days"]]
    assert calories == [300, 0, 0, 0, 0, 0, 500]
    assert body["totals"] == {"calories": 800, "protein_g": 80, "carbs_g": 160, "fat_g": 40}
    # Dos días con registros: 800 / 2, no 800 / 7.
    assert body["days_logged"] == 2
    assert body["daily_average"]["calories"] == 400
    assert body["calorie_goal"] == 2000


async def test_empty_week(client: AsyncClient, auth_headers):
    body = (await client.get(WEEK, params={"date": "2026-01-01"}, headers=auth_headers)).json()
    assert body["days_logged"] == 0
    assert body["totals"]["calories"] == 0
    assert body["daily_average"]["calories"] == 0


async def test_week_does_not_include_other_users(client: AsyncClient, auth_headers):
    other = await create_user_and_login(client, email="beto@example.com")
    await _log(client, other, [("2026-12-16", 500)])
    body = (await client.get(WEEK, params={"date": "2026-12-16"}, headers=auth_headers)).json()
    assert body["totals"]["calories"] == 0


async def test_week_requires_login(client: AsyncClient):
    assert (await client.get(WEEK)).status_code == 401


async def test_week_rejects_dates_out_of_range(client: AsyncClient, auth_headers):
    response = await client.get(WEEK, params={"date": "9999-12-31"}, headers=auth_headers)
    assert response.status_code == 422
