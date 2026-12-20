from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.schemas.common import Page
from app.schemas.food import FoodCreate, FoodRead, FoodUpdate
from app.services.food import FoodService

router = APIRouter(prefix="/foods", tags=["foods"])


@router.post("", response_model=FoodRead, status_code=status.HTTP_201_CREATED)
async def create_food(data: FoodCreate, user: CurrentUser, session: SessionDep):
    return await FoodService(session).create(user, data)


@router.get("", response_model=Page[FoodRead])
async def list_foods(
    user: CurrentUser,
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=100, description="Buscar por nombre")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return await FoodService(session).list(user, q, limit, offset)


@router.get("/{food_id}", response_model=FoodRead)
async def get_food(food_id: int, user: CurrentUser, session: SessionDep):
    return await FoodService(session).get(user, food_id)


@router.patch("/{food_id}", response_model=FoodRead)
async def update_food(food_id: int, data: FoodUpdate, user: CurrentUser, session: SessionDep):
    return await FoodService(session).update(user, food_id, data)


@router.delete("/{food_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_food(food_id: int, user: CurrentUser, session: SessionDep) -> None:
    await FoodService(session).delete(user, food_id)
