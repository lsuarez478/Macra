from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models import Food, MealEntry, User
from app.repositories.food import FoodRepository
from app.repositories.meal import MealEntryRepository
from app.schemas.meal import DaySummary, MealEntryCreate, MealEntryRead, MealEntryUpdate


def _scale(value_per_100g: float, quantity_g: float) -> float:
    return round(value_per_100g * quantity_g / 100, 1)


def _apply_nutrition(entry: MealEntry, food: Food) -> None:
    """Copia los valores del alimento al registro, escalados por la cantidad."""
    entry.food_name = food.name
    entry.calories = _scale(food.calories_per_100g, entry.quantity_g)
    entry.protein_g = _scale(food.protein_per_100g, entry.quantity_g)
    entry.carbs_g = _scale(food.carbs_per_100g, entry.quantity_g)
    entry.fat_g = _scale(food.fat_per_100g, entry.quantity_g)


class MealService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.entries = MealEntryRepository(session)
        self.foods = FoodRepository(session)

    async def log(self, user: User, data: MealEntryCreate) -> MealEntry:
        food = await self.foods.get_accessible(data.food_id, user.id)
        if food is None:
            raise NotFoundError("Alimento no encontrado")

        entry = MealEntry(
            user_id=user.id,
            food_id=food.id,
            eaten_on=data.eaten_on or date.today(),
            meal_type=data.meal_type,
            quantity_g=data.quantity_g,
        )
        _apply_nutrition(entry, food)
        await self.entries.add(entry)
        await self.session.commit()
        await self.session.refresh(entry)
        return entry

    async def update(self, user: User, entry_id: int, data: MealEntryUpdate) -> MealEntry:
        entry = await self._get(user, entry_id)

        if data.meal_type is not None:
            entry.meal_type = data.meal_type

        if data.quantity_g is not None:
            old_quantity = entry.quantity_g
            entry.quantity_g = data.quantity_g
            # Reescalamos el snapshot existente: así no dependemos de que el
            # alimento original siga existiendo ni de que no lo hayan editado.
            factor = data.quantity_g / old_quantity
            entry.calories = round(entry.calories * factor, 1)
            entry.protein_g = round(entry.protein_g * factor, 1)
            entry.carbs_g = round(entry.carbs_g * factor, 1)
            entry.fat_g = round(entry.fat_g * factor, 1)

        await self.session.commit()
        await self.session.refresh(entry)
        return entry

    async def delete(self, user: User, entry_id: int) -> None:
        entry = await self._get(user, entry_id)
        await self.entries.delete(entry)
        await self.session.commit()

    async def day_summary(self, user: User, day: date) -> DaySummary:
        entries = await self.entries.list_for_day(user.id, day)
        totals = await self.entries.totals_for_day(user.id, day)
        goal = user.daily_calorie_goal
        return DaySummary(
            date=day,
            calorie_goal=goal,
            remaining_calories=round(goal - totals.calories, 1) if goal else None,
            totals=totals,
            entries=[MealEntryRead.model_validate(e) for e in entries],
        )

    async def _get(self, user: User, entry_id: int) -> MealEntry:
        entry = await self.entries.get_for_user(entry_id, user.id)
        if entry is None:
            raise NotFoundError("Registro no encontrado")
        return entry
