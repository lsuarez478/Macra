from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.core.dates import today
from app.schemas.meal import (
    DaySummary,
    MealEntryCreate,
    MealEntryRead,
    MealEntryUpdate,
    WeekSummary,
)
from app.services.meal import MealService

router = APIRouter(prefix="/meals", tags=["meals"])


@router.post("", response_model=MealEntryRead, status_code=status.HTTP_201_CREATED)
async def log_meal(data: MealEntryCreate, user: CurrentUser, session: SessionDep):
    return await MealService(session).log(user, data)


@router.get("", response_model=DaySummary)
async def day_summary(
    user: CurrentUser,
    session: SessionDep,
    day: Annotated[date | None, Query(alias="date", description="Por defecto, hoy")] = None,
):
    return await MealService(session).day_summary(user, day or today())


@router.get("/week", response_model=WeekSummary)
async def week_summary(
    user: CurrentUser,
    session: SessionDep,
    day: Annotated[
        date | None,
        Query(
            alias="date",
            le=date(2100, 12, 31),
            description="Cualquier día de la semana que querés ver. Por defecto, hoy",
        ),
    ] = None,
):
    return await MealService(session).week_summary(user, day or today())


@router.patch("/{entry_id}", response_model=MealEntryRead)
async def update_meal(entry_id: int, data: MealEntryUpdate, user: CurrentUser, session: SessionDep):
    return await MealService(session).update(user, entry_id, data)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_meal(entry_id: int, user: CurrentUser, session: SessionDep) -> None:
    await MealService(session).delete(user, entry_id)
