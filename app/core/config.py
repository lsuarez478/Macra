from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "solo-para-desarrollo-cambiar-en-produccion"


class Settings(BaseSettings):
    """Configuración de la app, leída de variables de entorno o del archivo .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Macra API"
    environment: str = "local"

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
