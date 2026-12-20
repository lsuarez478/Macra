"""Cliente de Open Food Facts (https://world.openfoodfacts.org).

Los datos de Open Food Facts los carga la comunidad, así que pueden venir
incompletos o con errores. Todo lo que llega pasa por `parse_product`, que
descarta lo que no podemos usar en lugar de guardar datos inválidos.
"""

import logging
from typing import Any

import httpx

from app.core.exceptions import ExternalServiceError
from app.schemas.catalog import CatalogProduct
from app.schemas.food import MAX_KCAL_PER_100G

logger = logging.getLogger(__name__)

KJ_PER_KCAL = 4.184
FIELDS = "code,product_name,product_name_es,brands,nutriments"


def _number(nutriments: dict[str, Any], key: str) -> float | None:
    value = nutriments.get(key)
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def parse_product(raw: dict[str, Any]) -> CatalogProduct | None:
    """Convierte un producto de Open Food Facts a CatalogProduct.

    Devuelve None si le faltan datos imprescindibles o si son inconsistentes.
    """
    barcode = str(raw.get("code") or "").strip()
    name = (raw.get("product_name_es") or raw.get("product_name") or "").strip()
    if not barcode or not name:
        return None

    nutriments = raw.get("nutriments") or {}
    kcal = _number(nutriments, "energy-kcal_100g")
    if kcal is None:
        # Algunos productos solo tienen la energía en kilojoules.
        kj = _number(nutriments, "energy_100g")
        kcal = kj / KJ_PER_KCAL if kj is not None else None
    if kcal is None:
        return None

    protein = _number(nutriments, "proteins_100g") or 0.0
    carbs = _number(nutriments, "carbohydrates_100g") or 0.0
    fat = _number(nutriments, "fat_100g") or 0.0

    values_ok = (
        0 <= kcal <= MAX_KCAL_PER_100G
        and all(0 <= v <= 100 for v in (protein, carbs, fat))
        and protein + carbs + fat <= 100
    )
    if not values_ok:
        return None

    brands = (raw.get("brands") or "").split(",")
    brand = brands[0].strip() or None

    return CatalogProduct(
        barcode=barcode,
        name=name[:200],
        brand=brand[:200] if brand else None,
        calories_per_100g=round(kcal, 1),
        protein_per_100g=round(protein, 1),
        carbs_per_100g=round(carbs, 1),
        fat_per_100g=round(fat, 1),
    )


class OpenFoodFactsClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http

    async def get_product(self, barcode: str) -> dict[str, Any] | None:
        """Devuelve el producto crudo, o None si el código no existe."""
        response = await self._get(f"/api/v2/product/{barcode}.json", {"fields": FIELDS})
        if response.status_code == 404:
            return None
        data = self._json(response)
        if data.get("status") != 1:
            return None
        return data.get("product") or None

    async def search(self, query: str, page_size: int) -> list[dict[str, Any]]:
        # La búsqueda por texto libre solo existe en la API v1 (cgi/search.pl).
        params = {
            "search_terms": query,
            "search_simple": 1,
            "action": "process",
            "json": 1,
            "page_size": page_size,
            "fields": FIELDS,
        }
        response = await self._get("/cgi/search.pl", params)
        return self._json(response).get("products") or []

    async def _get(self, path: str, params: dict[str, Any]) -> httpx.Response:
        try:
            response = await self.http.get(path, params=params)
        except httpx.TimeoutException as exc:
            raise ExternalServiceError("Open Food Facts tardó demasiado en responder") from exc
        except httpx.HTTPError as exc:
            raise ExternalServiceError("No se pudo conectar con Open Food Facts") from exc

        if response.status_code == 429:
            raise ExternalServiceError(
                "Se superó el límite de consultas a Open Food Facts, probá en un minuto"
            )
        if response.status_code >= 500:
            raise ExternalServiceError("Open Food Facts no está disponible")
        return response

    @staticmethod
    def _json(response: httpx.Response) -> dict[str, Any]:
        try:
            data = response.json()
        except ValueError as exc:
            raise ExternalServiceError("Open Food Facts devolvió una respuesta inválida") from exc
        if not isinstance(data, dict):
            raise ExternalServiceError("Open Food Facts devolvió una respuesta inválida")
        return data


def build_http_client(base_url: str, user_agent: str, timeout: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=base_url, headers={"User-Agent": user_agent}, timeout=timeout)
