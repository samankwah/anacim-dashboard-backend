from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _client(tmp_path: Path, token: str | None = None) -> TestClient:
    settings = Settings(
        output_root=tmp_path,
        webhook_token=token,
        cors_origins=("http://localhost:5173",),
    )
    return TestClient(create_app(settings))


def test_product_list_contains_misva_categories_and_anacim_products(tmp_path: Path) -> None:
    client = _client(tmp_path)

    response = client.get("/api/products")

    assert response.status_code == 200
    payload = response.json()
    category_names = [category["name"] for category in payload["categories"]]
    product_names = [product["name"] for product in payload["products"]]
    marine_category = next(category for category in payload["categories"] if category["name"] == "Marine Products")
    assert "Bulletins - Documents" in category_names
    assert "Meteo Meteograms" in category_names
    assert "Marine Products" in category_names
    assert "Archive - Old website" in category_names
    assert "PM10" in product_names
    assert "Prévision de Pluie" in product_names
    assert "Marine Product" in product_names
    assert [product["id"] for product in marine_category["products"]] == ["marine"]


def test_release_list_and_detail(tmp_path: Path) -> None:
    release_dir = tmp_path / "run-a"
    release_dir.mkdir()
    (release_dir / "MARINE_ANACIM.html").write_text("<html>marine</html>", encoding="utf-8")
    client = _client(tmp_path)

    releases = client.get("/api/releases")
    detail = client.get("/api/releases/run-a")

    assert releases.status_code == 200
    assert releases.json()[0]["id"] == "run-a"
    assert releases.json()[0]["products"] == ["marine"]
    assert detail.status_code == 200
    assert detail.json()["artifacts"][0]["url"] == "/api/artifacts/run-a/MARINE_ANACIM.html"


def test_artifact_serving_and_missing_file_behavior(tmp_path: Path) -> None:
    release_dir = tmp_path / "run-a"
    release_dir.mkdir()
    (release_dir / "PM10_ANACIM.html").write_text("<html>pm10</html>", encoding="utf-8")
    client = _client(tmp_path)

    found = client.get("/api/artifacts/run-a/PM10_ANACIM.html")
    missing = client.get("/api/artifacts/run-a/nope.html")

    assert found.status_code == 200
    assert b"pm10" in found.content
    assert missing.status_code == 404


def test_refresh_requires_token_when_configured(tmp_path: Path) -> None:
    client = _client(tmp_path, token="secret")

    unauthorized = client.post("/api/refresh")
    wrong = client.post("/api/refresh", headers={"Authorization": "Bearer wrong"})
    authorized = client.post("/api/refresh", headers={"Authorization": "Bearer secret"})

    assert unauthorized.status_code == 401
    assert wrong.status_code == 401
    assert authorized.status_code == 200
    assert authorized.json() == {"status": "ok", "release_count": 0}


def test_refresh_rescans_new_release(tmp_path: Path) -> None:
    client = _client(tmp_path)
    assert client.get("/api/releases").json() == []

    release_dir = tmp_path / "run-late"
    release_dir.mkdir()
    (release_dir / "Anacim_prevision_pluie.html").write_text("<html>rain</html>", encoding="utf-8")

    response = client.post("/api/refresh")

    assert response.status_code == 200
    assert response.json()["release_count"] == 1
    assert client.get("/api/releases").json()[0]["products"] == ["rainfall"]
