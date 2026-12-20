from pydantic import TypeAdapter
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import Cache
from app.core.config import get_settings
from app.core.exceptions import InvalidDataError, NotFoundError
from app.integrations.openfoodfacts import OpenFoodFactsClient, parse_product
from app.models import Food
from app.repositories.food import FoodRepository
from app.schemas.catalog import CatalogProduct

_products_adapter = TypeAdapter(list[CatalogProduct])

# Motivos por los que un código de barras no se puede importar. Se guardan en la
# cache para no volver a consultar Open Food Facts por el mismo código enseguida.
NOT_FOUND = "not_found"
INCOMPLETE = "incomplete"


class CatalogService:
    def __init__(self, session: AsyncSession, cache: Cache, off: OpenFoodFactsClient) -> None:
        self.session = session
        self.cache = cache
        self.off = off
        self.foods = FoodRepository(session)
        self.settings = get_settings()

    async def search(self, query: str, page_size: int) -> list[CatalogProduct]:
        normalized = " ".join(query.lower().split())
        key = f"off:search:{page_size}:{normalized}"

        cached = await self.cache.get(key)
        if cached is not None:
            return _products_adapter.validate_json(cached)

        raw_products = await self.off.search(normalized, page_size)
        products = [p for raw in raw_products if (p := parse_product(raw)) is not None]

        await self.cache.set(
            key,
            _products_adapter.dump_json(products).decode(),
            self.settings.cache_ttl_search_seconds,
        )
        return products

    async def import_by_barcode(self, barcode: str) -> tuple[Food, bool]:
        """Devuelve el alimento público para ese código y si se acaba de crear.

        Orden de búsqueda: base de datos → cache de códigos fallidos → Open Food Facts.
        """
        existing = await self.foods.get_public_by_barcode(barcode)
        if existing is not None:
            return existing, False

        missing_key = f"off:missing:{barcode}"
        reason = await self.cache.get(missing_key)
        if reason is None:
            product, reason = await self._fetch(barcode)
            if product is None:
                await self.cache.set(missing_key, reason, self.settings.cache_ttl_missing_seconds)
        else:
            product = None

        if product is None:
            if reason == INCOMPLETE:
                raise InvalidDataError(
                    "El producto existe en Open Food Facts pero no tiene "
                    "información nutricional completa"
                )
            raise NotFoundError("No encontramos ese código de barras en Open Food Facts")

        food = Food(
            owner_id=None,
            barcode=barcode,
            name=product.name,
            brand=product.brand,
            calories_per_100g=product.calories_per_100g,
            protein_per_100g=product.protein_per_100g,
            carbs_per_100g=product.carbs_per_100g,
            fat_per_100g=product.fat_per_100g,
        )
        try:
            await self.foods.add(food)
            await self.session.commit()
        except IntegrityError:
            # Dos pedidos importaron el mismo código al mismo tiempo: el índice
            # único frenó al segundo, así que devolvemos el que ya se guardó.
            await self.session.rollback()
            existing = await self.foods.get_public_by_barcode(barcode)
            if existing is None:
                raise
            return existing, False

        await self.session.refresh(food)
        return food, True

    async def _fetch(self, barcode: str) -> tuple[CatalogProduct | None, str]:
        raw = await self.off.get_product(barcode)
        if raw is None:
            return None, NOT_FOUND
        product = parse_product(raw)
        if product is None:
            return None, INCOMPLETE
        return product, ""
