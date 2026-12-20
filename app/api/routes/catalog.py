from typing import Annotated

from fastapi import APIRouter, Path, Query, Response, status

from app.api.deps import CacheDep, CurrentUser, OpenFoodFactsDep, SessionDep
from app.schemas.catalog import CatalogProduct
from app.schemas.food import FoodRead
from app.services.catalog import CatalogService

router = APIRouter(prefix="/catalog", tags=["catalog"])

Barcode = Annotated[
    str, Path(pattern=r"^\d{8,14}$", description="EAN-8, EAN-13, UPC o similar, solo dígitos")
]


@router.get("/search", response_model=list[CatalogProduct])
async def search_catalog(
    _: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
    off: OpenFoodFactsDep,
    q: Annotated[str, Query(min_length=2, max_length=100)],
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
):
    """Busca productos en Open Food Facts por nombre. Los resultados se cachean."""
    return await CatalogService(session, cache, off).search(q, page_size)


@router.post(
    "/barcode/{barcode}",
    response_model=FoodRead,
    status_code=status.HTTP_201_CREATED,
    responses={200: {"description": "El producto ya estaba importado"}},
)
async def import_by_barcode(
    barcode: Barcode,
    response: Response,
    _: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
    off: OpenFoodFactsDep,
):
    """Importa un producto por código de barras como alimento público.

    Si ya fue importado antes (por cualquier usuario) lo devuelve sin volver a
    consultar Open Food Facts. El `id` devuelto se puede usar en `POST /meals`.
    """
    food, created = await CatalogService(session, cache, off).import_by_barcode(barcode)
    if not created:
        response.status_code = status.HTTP_200_OK
    return food
