"""Importar todos los modelos acá para que Alembic y los tests los registren."""

from app.models.food import Food
from app.models.meal_entry import MealEntry, MealType
from app.models.user import User

__all__ = ["Food", "MealEntry", "MealType", "User"]
