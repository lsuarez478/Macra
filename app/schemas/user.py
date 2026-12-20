from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str | None = Field(default=None, max_length=200)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        # bcrypt solo usa los primeros 72 bytes; mejor rechazar que truncar en silencio.
        if len(value.encode()) > 72:
            raise ValueError("La contraseña no puede superar los 72 bytes")
        return value


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    daily_calorie_goal: int | None = Field(default=None, gt=0, le=10000)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str | None
    daily_calorie_goal: int | None
    created_at: datetime
