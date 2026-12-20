"""Fixtures compartidas.

Por defecto los tests corren contra SQLite en memoria (rápido, sin dependencias).
En CI se usa Postgres real definiendo TEST_DATABASE_URL, por ejemplo:
    TEST_DATABASE_URL=postgresql+asyncpg://macra:macra@localhost:5432/macra_test
"""

import os
from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (registra los modelos en Base.metadata)
from app.api.deps import get_cache, get_off_client
from app.core.cache import InMemoryCache
from app.db.base import Base
from app.db.session import get_session
from app.integrations.openfoodfacts import OpenFoodFactsClient
from app.main import app

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite+aiosqlite:///:memory:")


@pytest_asyncio.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    kwargs = {}
    if TEST_DATABASE_URL.startswith("sqlite"):
        kwargs = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
    test_engine = create_async_engine(TEST_DATABASE_URL, **kwargs)

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield test_engine
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


class FakeOpenFoodFacts:
    """Simula la API de Open Food Facts y cuenta cuántas veces se la llamó.

    Usa httpx.MockTransport, así que el cliente real (con su parseo y manejo de
    errores) se ejecuta igual que en producción, sin salir a internet.
    """

    def __init__(self) -> None:
        self.products: dict[str, dict] = {}
        self.search_results: list[dict] = []
        self.calls: list[str] = []
        self.fail_with: int | Exception | None = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request.url.path)
        if isinstance(self.fail_with, Exception):
            raise self.fail_with
        if isinstance(self.fail_with, int):
            return httpx.Response(self.fail_with, json={})

        if request.url.path == "/cgi/search.pl":
            return httpx.Response(200, json={"count": 1, "products": self.search_results})

        barcode = request.url.path.rsplit("/", 1)[-1].removesuffix(".json")
        if barcode in self.products:
            return httpx.Response(200, json={"status": 1, "product": self.products[barcode]})
        return httpx.Response(404, json={"status": 0, "status_verbose": "product not found"})

    def client(self) -> OpenFoodFactsClient:
        http = httpx.AsyncClient(
            transport=httpx.MockTransport(self.handler), base_url="https://off.test"
        )
        return OpenFoodFactsClient(http)


@pytest.fixture
def fake_off() -> FakeOpenFoodFacts:
    return FakeOpenFoodFacts()


@pytest_asyncio.fixture
async def client(engine: AsyncEngine, fake_off: FakeOpenFoodFacts) -> AsyncIterator[AsyncClient]:
    session_maker = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_session():
        async with session_maker() as session:
            yield session

    cache = InMemoryCache()
    off_client = fake_off.client()
    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_cache] = lambda: cache
    app.dependency_overrides[get_off_client] = lambda: off_client
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()
    await off_client.http.aclose()


async def create_user_and_login(
    client: AsyncClient, email: str = "ana@example.com", password: str = "contraseña-segura"
) -> dict[str, str]:
    """Registra un usuario y devuelve los headers de autenticación."""
    response = await client.post(
        "/api/v1/auth/register", json={"email": email, "password": password}
    )
    assert response.status_code == 201, response.text
    response = await client.post(
        "/api/v1/auth/login", data={"username": email, "password": password}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest_asyncio.fixture
async def auth_headers(client: AsyncClient) -> dict[str, str]:
    return await create_user_and_login(client)
