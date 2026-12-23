from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import MealEntry
from app.schemas.meal import NutritionTotals


class MealEntryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_for_user(self, entry_id: int, user_id: int) -> MealEntry | None:
        result = await self.session.execute(
            select(MealEntry).where(MealEntry.id == entry_id, MealEntry.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_for_day(self, user_id: int, day: date) -> list[MealEntry]:
        result = await self.session.execute(
            select(MealEntry)
            .where(MealEntry.user_id == user_id, MealEntry.eaten_on == day)
            .order_by(MealEntry.created_at, MealEntry.id)
        )
        return list(result.scalars())

    async def totals_for_day(self, user_id: int, day: date) -> NutritionTotals:
        """Suma los nutrientes del día directamente en la base de datos."""
        result = await self.session.execute(
            select(
                func.coalesce(func.sum(MealEntry.calories), 0),
                func.coalesce(func.sum(MealEntry.protein_g), 0),
                func.coalesce(func.sum(MealEntry.carbs_g), 0),
                func.coalesce(func.sum(MealEntry.fat_g), 0),
            ).where(MealEntry.user_id == user_id, MealEntry.eaten_on == day)
        )
        calories, protein, carbs, fat = result.one()
        return NutritionTotals(
            calories=round(calories, 1),
            protein_g=round(protein, 1),
            carbs_g=round(carbs, 1),
            fat_g=round(fat, 1),
        )

    async def totals_by_day(
        self, user_id: int, start: date, end: date
    ) -> dict[date, NutritionTotals]:
        """Totales de cada día entre start y end (inclusive).

        Solo incluye los días que tienen registros.
        """
        result = await self.session.execute(
            select(
                MealEntry.eaten_on,
                func.sum(MealEntry.calories),
                func.sum(MealEntry.protein_g),
                func.sum(MealEntry.carbs_g),
                func.sum(MealEntry.fat_g),
            )
            .where(MealEntry.user_id == user_id, MealEntry.eaten_on.between(start, end))
            .group_by(MealEntry.eaten_on)
        )
        return {
            day: NutritionTotals(
                calories=round(calories, 1),
                protein_g=round(protein, 1),
                carbs_g=round(carbs, 1),
                fat_g=round(fat, 1),
            )
            for day, calories, protein, carbs, fat in result
        }

    async def add(self, entry: MealEntry) -> MealEntry:
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def delete(self, entry: MealEntry) -> None:
        await self.session.delete(entry)
        await self.session.flush()
