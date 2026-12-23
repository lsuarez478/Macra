from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

DEFAULT_SECRET = "solo-para-desarrollo-cambiar-en-produccion"


class Settings(BaseSettings):
    """Configuración de la app, leída de variables de entorno o del archivo .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Macra API"
    environment: str = "local"
    timezone: str = "America/Argentina/Buenos_Aires"

    database_url: str = "postgresql+asyncpg://macra:macra@localhost:5432/macra"

    jwt_secret_key: str = DEFAULT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    cors_origins: list[str] = []

    # Si no se define, se usa una cache en memoria (sirve para desarrollar sin Redis).
    redis_url: str | None = None
    cache_ttl_search_seconds: int = 60 * 60  # 1 hora
    cache_ttl_missing_seconds: int = 60 * 60  # códigos de barras que no existen

    # Open Food Facts pide identificarse con un User-Agent descriptivo.
    off_base_url: str = "https://world.openfoodfacts.org"
    off_user_agent: str = "Macra/0.2 (https://github.com/lsuarez478/Macra)"
    off_timeout_seconds: float = 5.0

    @field_validator("database_url")
    @classmethod
    def use_asyncpg(cls, value: str) -> str:
        """Adapta las URLs que dan los proveedores (postgresql://...?sslmode=require).

        La app usa asyncpg, que necesita otro prefijo y no entiende los
        parámetros sslmode y channel_binding de libpq.
        """
        url = make_url(value)
        if url.drivername not in ("postgres", "postgresql"):
            return value
        query = dict(url.query)
        query.pop("channel_binding", None)
        if sslmode := query.pop("sslmode", None):
            query["ssl"] = sslmode
        url = url.set(drivername="postgresql+asyncpg", query=query)
        return url.render_as_string(hide_password=False)

    @model_validator(mode="after")
    def secret_is_safe_outside_local(self) -> "Settings":
        if self.environment not in ("local", "test") and self.jwt_secret_key == DEFAULT_SECRET:
            raise ValueError("Definí JWT_SECRET_KEY antes de correr fuera de local")
        if len(self.jwt_secret_key) < 32:
            raise ValueError("JWT_SECRET_KEY debe tener al menos 32 caracteres")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
