from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "solo-para-desarrollo-cambiar-en-produccion"


class Settings(BaseSettings):
    """Configuración de la app, leída de variables de entorno o del archivo .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Calorías API"
    environment: str = "local"

    database_url: str = "postgresql+asyncpg://calorias:calorias@localhost:5432/calorias"

    jwt_secret_key: str = DEFAULT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    cors_origins: list[str] = []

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
