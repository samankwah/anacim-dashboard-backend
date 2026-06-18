from __future__ import annotations

from dataclasses import dataclass


CATEGORIES: list[str] = [
    "Bulletins - Documents",
    "Meteo Meteograms",
    "Observations",
    "Subseasonal Forecast",
    "Short-term forecast",
    "Marine Products",
    "Assessment",
    "Training",
    "Archive - Old website",
]


@dataclass(frozen=True)
class ProductDefinition:
    id: str
    name: str
    category: str
    description: str
    artifact_names: tuple[str, ...]


PRODUCTS: tuple[ProductDefinition, ...] = (
    ProductDefinition(
        id="pm10",
        name="PM10",
        category="Observations",
        description="Air quality forecast output for PM10 particulate matter.",
        artifact_names=("PM10_ANACIM.html",),
    ),
    ProductDefinition(
        id="rainfall",
        name="Prévision de Pluie",
        category="Short-term forecast",
        description="Short-term rainfall forecast product.",
        artifact_names=("Anacim_prevision_pluie.html",),
    ),
    ProductDefinition(
        id="marine",
        name="Marine Product",
        category="Marine Products",
        description="Marine forecast product.",
        artifact_names=(
            "MARINE_ANACIM.html",
            "MARINE_ANACIM (1).html",
            "Weather_MARINE_ANACIM.html",
            "SAP_MARINE_ANACIM.html",
        ),
    ),
)


PRODUCTS_BY_ID = {product.id: product for product in PRODUCTS}
PRODUCTS_BY_ARTIFACT_NAME = {
    artifact_name.lower(): product
    for product in PRODUCTS
    for artifact_name in product.artifact_names
}


def catalog_payload() -> dict:
    products_by_category: dict[str, list[dict]] = {category: [] for category in CATEGORIES}
    for product in PRODUCTS:
        products_by_category[product.category].append(
            {
                "id": product.id,
                "name": product.name,
                "category": product.category,
                "description": product.description,
            }
        )

    return {
        "categories": [
            {"name": category, "products": products_by_category.get(category, [])}
            for category in CATEGORIES
        ],
        "products": [
            {
                "id": product.id,
                "name": product.name,
                "category": product.category,
                "description": product.description,
            }
            for product in PRODUCTS
        ],
    }
