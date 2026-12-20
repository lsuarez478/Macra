from sqlalchemy import Float, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Food(TimestampMixin, Base):
    """Un alimento con sus valores nutricionales cada 100 g.

    - owner_id con valor: alimento propio de un usuario, solo lo ve él.
    - owner_id NULL: alimento público importado de Open Food Facts, lo pueden
      usar todos pero nadie lo puede editar ni borrar.
    """

    __tablename__ = "foods"
    __table_args__ = (
        # Un mismo código de barras solo puede importarse una vez como alimento público.
        Index(
            "uq_foods_public_barcode",
            "barcode",
            unique=True,
            postgresql_where=text("owner_id IS NULL"),
            sqlite_where=text("owner_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200), index=True)
    brand: Mapped[str | None] = mapped_column(String(200))
    barcode: Mapped[str | None] = mapped_column(String(32), index=True)

    calories_per_100g: Mapped[float] = mapped_column(Float)
    protein_per_100g: Mapped[float] = mapped_column(Float, default=0)
    carbs_per_100g: Mapped[float] = mapped_column(Float, default=0)
    fat_per_100g: Mapped[float] = mapped_column(Float, default=0)
