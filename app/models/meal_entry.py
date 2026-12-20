import enum
from datetime import date

from sqlalchemy import Date, Enum, Float, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class MealType(enum.StrEnum):
    breakfast = "breakfast"
    lunch = "lunch"
    snack = "snack"
    dinner = "dinner"


class MealEntry(TimestampMixin, Base):
    """Un alimento que el usuario comió en un día concreto.

    Los valores nutricionales se guardan como snapshot al momento de registrar:
    si después alguien edita o borra el alimento, el historial no cambia.
    """

    __tablename__ = "meal_entries"
    # La consulta más frecuente es "las comidas de este usuario en este día".
    __table_args__ = (Index("ix_meal_entries_user_id_eaten_on", "user_id", "eaten_on"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    food_id: Mapped[int | None] = mapped_column(
        ForeignKey("foods.id", ondelete="SET NULL"), index=True
    )
    eaten_on: Mapped[date] = mapped_column(Date)
    meal_type: Mapped[MealType] = mapped_column(Enum(MealType, native_enum=False, length=20))
    quantity_g: Mapped[float] = mapped_column(Float)

    # Snapshot
    food_name: Mapped[str] = mapped_column(String(200))
    calories: Mapped[float] = mapped_column(Float)
    protein_g: Mapped[float] = mapped_column(Float)
    carbs_g: Mapped[float] = mapped_column(Float)
    fat_g: Mapped[float] = mapped_column(Float)
