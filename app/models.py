from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Product(BaseModel):
    id: str
    name: str
    category: str
    description: str = ""


class ProductCategory(BaseModel):
    name: str
    products: list[Product] = Field(default_factory=list)


class Artifact(BaseModel):
    name: str
    product_id: str
    product_name: str
    kind: str
    size_bytes: int
    modified_at: str
    url: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReleaseSummary(BaseModel):
    id: str
    run_id: str
    issued_at: str
    modified_at: str
    artifact_count: int
    products: list[str]
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReleaseDetail(ReleaseSummary):
    artifacts: list[Artifact] = Field(default_factory=list)


class RefreshResult(BaseModel):
    status: str
    release_count: int
