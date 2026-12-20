from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InvalidDataError, NotFoundError
from app.models import Food, User
from app.repositories.food import FoodRepository
from app.schemas.common import Page
from app.schemas.food import FoodCreate, FoodRead, FoodUpdate


class FoodService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.foods = FoodRepository(session)

    async def create(self, user: User, data: FoodCreate) -> Food:
        food = Food(owner_id=user.id, **data.model_dump())
        await self.foods.add(food)
        await self.session.commit()
        await self.session.refresh(food)
        return food

    async def get(self, user: User, food_id: int) -> Food:
        food = await self.foods.get_for_owner(food_id, user.id)
        if food is None:
            # 404 también si existe pero es de otro usuario: no revelamos su existencia.
            raise NotFoundError("Alimento no encontrado")
        return food

    async def list(self, user: User, query: str | None, limit: int, offset: int) -> Page[FoodRead]:
        items, total = await self.foods.list_for_owner(user.id, query, limit, offset)
        return Page[FoodRead](
            items=[FoodRead.model_validate(f) for f in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def update(self, user: User, food_id: int, data: FoodUpdate) -> Food:
        food = await self.get(user, food_id)
        changes = data.model_dump(exclude_unset=True)

        # Los campos obligatorios no se pueden "borrar" mandando null.
        for required in (
            "name",
            "calories_per_100g",
            "protein_per_100g",
            "carbs_per_100g",
            "fat_per_100g",
        ):
            if required in changes and changes[required] is None:
                raise InvalidDataError(f"El campo '{required}' no puede ser null")

        for field, value in changes.items():
            setattr(food, field, value)

        if food.protein_per_100g + food.carbs_per_100g + food.fat_per_100g > 100:
            await self.session.rollback()
            raise InvalidDataError("Proteínas + carbohidratos + grasas no pueden superar 100 g")

        await self.session.commit()
        await self.session.refresh(food)
        return food

    async def delete(self, user: User, food_id: int) -> None:
        food = await self.get(user, food_id)
        await self.foods.delete(food)
        await self.session.commit()
