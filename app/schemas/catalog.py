from pydantic import BaseModel


class CatalogProduct(BaseModel):
    """Un producto de Open Food Facts, ya normalizado a nuestro formato."""

    barcode: str
    name: str
    brand: str | None
    calories_per_100g: float
    protein_per_100g: float
    carbs_per_100g: float
    fat_per_100g: float
