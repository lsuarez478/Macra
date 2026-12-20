from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Food


class FoodRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_for_owner(self, food_id: int, owner_id: int) -> Food | None:
        result = await self.session.execute(
            select(Food).where(Food.id == food_id, Food.owner_id == owner_id)
        )
        return result.scalar_one_or_none()

    async def get_accessible(self, food_id: int, user_id: int) -> Food | None:
        """Un alimento que el usuario puede usar: propio o público."""
        result = await self.session.execute(
            select(Food).where(
                Food.id == food_id, or_(Food.owner_id == user_id, Food.owner_id.is_(None))
            )
        )
        return result.scalar_one_or_none()

    async def get_public_by_barcode(self, barcode: str) -> Food | None:
        result = await self.session.execute(
            select(Food).where(Food.barcode == barcode, Food.owner_id.is_(None))
        )
        return result.scalar_one_or_none()

    async def list_for_owner(
        self, owner_id: int, query: str | None, limit: int, offset: int
    ) -> tuple[list[Food], int]:
        stmt = select(Food).where(Food.owner_id == owner_id)
        if query:
            # Escapamos % y _ para que el usuario no pueda meter comodines propios.
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            stmt = stmt.where(Food.name.ilike(f"%{escaped}%", escape="\\"))

        total = await self.session.scalar(select(func.count()).select_from(stmt.subquery()))
        result = await self.session.execute(
            stmt.order_by(Food.name, Food.id).limit(limit).offset(offset)
        )
        return list(result.scalars()), total or 0

    async def add(self, food: Food) -> Food:
        self.session.add(food)
        await self.session.flush()
        return food

    async def delete(self, food: Food) -> None:
        await self.session.delete(food)
        await self.session.flush()
