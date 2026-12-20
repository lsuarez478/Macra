from httpx import AsyncClient

from app.core.security import create_token

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"
ME = "/api/v1/users/me"


async def test_health(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_register_returns_user_without_password(client: AsyncClient):
    response = await client.post(
        REGISTER, json={"email": "Ana@Example.com", "password": "12345678", "full_name": "Ana"}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "ana@example.com"  # se normaliza a minúsculas
    assert "password" not in body
    assert "hashed_password" not in body


async def test_register_duplicate_email_returns_409(client: AsyncClient):
    payload = {"email": "ana@example.com", "password": "12345678"}
    await client.post(REGISTER, json=payload)
    response = await client.post(REGISTER, json={**payload, "email": "ANA@example.com"})
    assert response.status_code == 409


async def test_register_rejects_short_password(client: AsyncClient):
    response = await client.post(REGISTER, json={"email": "a@example.com", "password": "123"})
    assert response.status_code == 422


async def test_login_with_wrong_password_returns_401(client: AsyncClient):
    await client.post(REGISTER, json={"email": "ana@example.com", "password": "12345678"})
    response = await client.post(LOGIN, data={"username": "ana@example.com", "password": "mal"})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


async def test_me_requires_token(client: AsyncClient):
    response = await client.get(ME)
    assert response.status_code == 401


async def test_me_with_valid_token(client: AsyncClient, auth_headers):
    response = await client.get(ME, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "ana@example.com"


async def test_refresh_token_cannot_be_used_as_access_token(client: AsyncClient):
    await client.post(REGISTER, json={"email": "ana@example.com", "password": "12345678"})
    tokens = (
        await client.post(LOGIN, data={"username": "ana@example.com", "password": "12345678"})
    ).json()
    response = await client.get(ME, headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert response.status_code == 401


async def test_refresh_returns_new_tokens(client: AsyncClient):
    await client.post(REGISTER, json={"email": "ana@example.com", "password": "12345678"})
    tokens = (
        await client.post(LOGIN, data={"username": "ana@example.com", "password": "12345678"})
    ).json()

    response = await client.post(REFRESH, json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 200
    new_access = response.json()["access_token"]
    me = await client.get(ME, headers={"Authorization": f"Bearer {new_access}"})
    assert me.status_code == 200


async def test_refresh_rejects_access_token(client: AsyncClient):
    response = await client.post(REFRESH, json={"refresh_token": create_token(1, "access")})
    assert response.status_code == 401


async def test_update_calorie_goal(client: AsyncClient, auth_headers):
    response = await client.patch(ME, json={"daily_calorie_goal": 2200}, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["daily_calorie_goal"] == 2200
