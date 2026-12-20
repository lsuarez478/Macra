from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import auth, catalog, foods, meals, users
from app.core.cache import build_cache
from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, DomainError
from app.integrations.openfoodfacts import OpenFoodFactsClient, build_http_client

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Crea los recursos compartidos al iniciar y los cierra al apagar."""
    app.state.cache = build_cache(settings.redis_url)
    http = build_http_client(
        settings.off_base_url, settings.off_user_agent, settings.off_timeout_seconds
    )
    app.state.off_client = OpenFoodFactsClient(http)
    yield
    await http.aclose()
    await app.state.cache.close()


app = FastAPI(
    lifespan=lifespan,
    title=settings.app_name,
    version="0.2.0",
    description="API para registrar comidas y llevar la cuenta de calorías y macros.",
)

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.exception_handler(DomainError)
async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if isinstance(exc, AuthenticationError) else None
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=headers)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(auth.router)
api_v1.include_router(users.router)
api_v1.include_router(foods.router)
api_v1.include_router(meals.router)
api_v1.include_router(catalog.router)
app.include_router(api_v1)
