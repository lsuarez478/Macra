from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.models.meal_entry import MealType


class MealEntryCreate(BaseModel):
    food_id: int
    quantity_g: float = Field(gt=0, le=5000)
    meal_type: MealType
    eaten_on: date | None = Field(default=None, description="Por defecto, hoy")


class MealEntryUpdate(BaseModel):
    quantity_g: float | None = Field(default=None, gt=0, le=5000)
    meal_type: MealType | None = None


class MealEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    food_id: int | None
    food_name: str
    eaten_on: date
    meal_type: MealType
    quantity_g: float
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float


class NutritionTotals(BaseModel):
    calories: float = 0
    protein_g: float = 0
    carbs_g: float = 0
    fat_g: float = 0


class DaySummary(BaseModel):
    date: date
    calorie_goal: int | None
    remaining_calories: float | None
    totals: NutritionTotals
    entries: list[MealEntryRead]


class DayTotals(BaseModel):
    date: date
    totals: NutritionTotals


class WeekSummary(BaseModel):
    week_start: date
    week_end: date
    calorie_goal: int | None
    days_logged: int = Field(description="Días de la semana con al menos una comida registrada")
    totals: NutritionTotals
    daily_average: NutritionTotals = Field(description="Promedio de los días con registros")
    days: list[DayTotals]
