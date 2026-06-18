from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    output_root: Path
    webhook_token: str | None = None
    cors_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "https://anacim.netlify.app",
    )

    @classmethod
    def from_env(cls) -> "Settings":
        output_root = os.getenv("ANACIM_OUTPUT_ROOT")
        if not output_root:
            backend_root = Path(__file__).resolve().parents[1]
            output_root = str(backend_root / "data" / "releases")

        cors_origins = tuple(
            origin.strip()
            for origin in os.getenv(
                "ANACIM_CORS_ORIGINS",
                ",".join(cls.__dataclass_fields__["cors_origins"].default),
            ).split(",")
            if origin.strip()
        )
        return cls(
            output_root=Path(output_root),
            webhook_token=os.getenv("ANACIM_WEBHOOK_TOKEN") or None,
            cors_origins=cors_origins,
        )
