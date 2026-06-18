from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .catalog import PRODUCTS_BY_ARTIFACT_NAME, PRODUCTS_BY_ID


SUPPORTED_EXTENSIONS = {".html", ".htm", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".pdf"}


@dataclass(frozen=True)
class IndexedArtifact:
    name: str
    path: Path
    product_id: str
    product_name: str
    kind: str
    size_bytes: int
    modified_at: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class IndexedRelease:
    id: str
    run_id: str
    issued_at: str
    modified_at: str
    artifacts: tuple[IndexedArtifact, ...]
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def products(self) -> list[str]:
        return sorted({artifact.product_id for artifact in self.artifacts})


def scan_releases(output_root: Path) -> list[IndexedRelease]:
    output_root = output_root.resolve()
    if not output_root.exists():
        return []

    releases: list[IndexedRelease] = []
    for release_dir in output_root.iterdir():
        if not release_dir.is_dir():
            continue
        release = parse_release_dir(release_dir)
        if release and release.artifacts:
            releases.append(release)

    return sorted(releases, key=_release_sort_key, reverse=True)


def parse_release_dir(release_dir: Path) -> IndexedRelease | None:
    manifest_path = release_dir / "forecast_manifest.json"
    if manifest_path.exists():
        return _parse_manifest_release(release_dir, manifest_path)
    return _parse_legacy_html_release(release_dir)


def classify_artifact(path: Path) -> tuple[str, str, str, dict[str, Any]] | None:
    product = PRODUCTS_BY_ARTIFACT_NAME.get(path.name.lower())
    if not product:
        return None

    return product.id, product.name, _artifact_kind(path), {}


def _parse_legacy_html_release(release_dir: Path) -> IndexedRelease | None:
    artifacts: list[IndexedArtifact] = []
    for path in sorted(release_dir.iterdir(), key=lambda item: item.name.lower()):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        classified = classify_artifact(path)
        if not classified:
            continue
        product_id, product_name, kind, metadata = classified
        artifacts.append(_artifact_from_path(path, product_id, product_name, kind, metadata))

    if not artifacts:
        return None

    modified_at = _datetime_from_timestamp(release_dir.stat().st_mtime)
    return IndexedRelease(
        id=release_dir.name,
        run_id=release_dir.name,
        issued_at=modified_at,
        modified_at=modified_at,
        artifacts=tuple(artifacts),
        metadata={"source": "legacy_html"},
    )


def _parse_manifest_release(release_dir: Path, manifest_path: Path) -> IndexedRelease | None:
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    manifest_products = _manifest_products(manifest)
    artifacts: list[IndexedArtifact] = []
    for artifact_spec in _manifest_artifacts(manifest):
        path_value = artifact_spec.get("path") or artifact_spec.get("file") or artifact_spec.get("name")
        if not isinstance(path_value, str) or not path_value:
            continue

        artifact_path = (release_dir / path_value).resolve()
        try:
            artifact_path.relative_to(release_dir.resolve())
        except ValueError:
            continue
        if not artifact_path.is_file():
            continue

        product_id = artifact_spec.get("product_id") or artifact_spec.get("product")
        product_name = artifact_spec.get("product_name")
        if product_id in manifest_products:
            product_name = product_name or manifest_products[product_id].get("name")
        if product_id in PRODUCTS_BY_ID:
            product_name = product_name or PRODUCTS_BY_ID[product_id].name

        if not isinstance(product_id, str) or not isinstance(product_name, str):
            classified = classify_artifact(artifact_path)
            if not classified:
                continue
            product_id, product_name, kind, fallback_metadata = classified
        else:
            kind = str(artifact_spec.get("kind") or artifact_spec.get("type") or _artifact_kind(artifact_path))
            fallback_metadata = {}

        metadata = {
            **fallback_metadata,
            **{
                key: value
                for key, value in artifact_spec.items()
                if key not in {"path", "file", "name", "product", "product_id", "product_name", "kind", "type"}
            },
        }
        artifacts.append(_artifact_from_path(artifact_path, product_id, product_name, kind, metadata))

    if not artifacts:
        return None

    modified_at = _datetime_from_timestamp(max(manifest_path.stat().st_mtime, release_dir.stat().st_mtime))
    issued_at = _normalize_datetime(manifest.get("issued_at")) or modified_at
    run_id = str(manifest.get("run_id") or release_dir.name)
    return IndexedRelease(
        id=release_dir.name,
        run_id=run_id,
        issued_at=issued_at,
        modified_at=modified_at,
        artifacts=tuple(artifacts),
        metadata={
            "source": "forecast_manifest",
            **{
                key: value
                for key, value in manifest.items()
                if key not in {"products", "artifacts", "run_id", "issued_at"}
            },
        },
    )


def _manifest_products(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    products = manifest.get("products", {})
    if isinstance(products, dict):
        return {
            str(product_id): product_spec
            for product_id, product_spec in products.items()
            if isinstance(product_spec, dict)
        }
    if isinstance(products, list):
        return {
            str(product_spec["id"]): product_spec
            for product_spec in products
            if isinstance(product_spec, dict) and "id" in product_spec
        }
    return {}


def _manifest_artifacts(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    artifacts = manifest.get("artifacts")
    if isinstance(artifacts, list):
        return [artifact for artifact in artifacts if isinstance(artifact, dict)]

    product_artifacts: list[dict[str, Any]] = []
    products = manifest.get("products", [])
    if isinstance(products, dict):
        product_items = products.items()
    elif isinstance(products, list):
        product_items = (
            (product_spec.get("id"), product_spec)
            for product_spec in products
            if isinstance(product_spec, dict)
        )
    else:
        product_items = []

    for fallback_product_id, product_spec in product_items:
        if not isinstance(product_spec, dict):
            continue
        product_id = product_spec.get("id") or fallback_product_id
        product_name = product_spec.get("name")
        for artifact in product_spec.get("artifacts", []):
            if isinstance(artifact, dict):
                product_artifacts.append(
                    {
                        "product_id": product_id,
                        "product_name": product_name,
                        **artifact,
                    }
                )
    return product_artifacts


def _artifact_from_path(
    path: Path,
    product_id: str,
    product_name: str,
    kind: str,
    metadata: dict[str, Any],
) -> IndexedArtifact:
    stat = path.stat()
    return IndexedArtifact(
        name=path.name,
        path=path,
        product_id=product_id,
        product_name=product_name,
        kind=kind,
        size_bytes=stat.st_size,
        modified_at=_datetime_from_timestamp(stat.st_mtime),
        metadata=metadata,
    )


def _artifact_kind(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".html", ".htm"}:
        return "html"
    if suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        return "image"
    if suffix == ".pdf":
        return "document"
    return "unknown"


def _datetime_from_timestamp(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, tz=UTC).isoformat().replace("+00:00", "Z")


def _normalize_datetime(value: Any) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    normalized = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return value
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _release_sort_key(release: IndexedRelease) -> tuple[datetime, str]:
    normalized = release.issued_at.replace("Z", "+00:00")
    try:
        issued_at = datetime.fromisoformat(normalized)
    except ValueError:
        issued_at = datetime.min.replace(tzinfo=UTC)
    if issued_at.tzinfo is None:
        issued_at = issued_at.replace(tzinfo=UTC)
    return issued_at, release.id
