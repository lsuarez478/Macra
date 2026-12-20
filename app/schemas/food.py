from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

# 100 g de grasa pura tienen ~900 kcal: ningún alimento real supera ese valor.
MAX_KCAL_PER_100G = 900


class FoodCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    brand: str | None = Field(default=None, max_length=200)
    barcode: str | None = Field(default=None, max_length=32)
    calories_per_100g: float = Field(ge=0, le=MAX_KCAL_PER_100G)
    protein_per_100g: float = Field(default=0, ge=0, le=100)
    carbs_per_100g: float = Field(default=0, ge=0, le=100)
    fat_per_100g: float = Field(default=0, ge=0, le=100)

    @model_validator(mode="after")
    def macros_fit_in_100g(self) -> "FoodCreate":
        if self.protein_per_100g + self.carbs_per_100g + self.fat_per_100g > 100:
            raise ValueError("Proteínas + carbohidratos + grasas no pueden superar 100 g")
        return self


class FoodUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    brand: str | None = Field(default=None, max_length=200)
    barcode: str | None = Field(default=None, max_length=32)
    calories_per_100g: float | None = Field(default=None, ge=0, le=MAX_KCAL_PER_100G)
    protein_per_100g: float | None = Field(default=None, ge=0, le=100)
    carbs_per_100g: float | None = Field(default=None, ge=0, le=100)
    fat_per_100g: float | None = Field(default=None, ge=0, le=100)


class FoodRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    brand: str | None
    barcode: str | None
    calories_per_100g: float
    protein_per_100g: float
    carbs_per_100g: float
    fat_per_100g: float
    created_at: datetime
    owner_id: int | None = Field(exclude=True)

    @computed_field
    @property
    def is_public(self) -> bool:
        """True si es un alimento importado de Open Food Facts."""
        return self.owner_id is None
