from __future__ import annotations

from collections.abc import AsyncGenerator

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

from .catalog import catalog_payload
from .config import Settings
from .ingest import IndexedRelease
from .models import Artifact, ProductCategory, RefreshResult, ReleaseDetail, ReleaseSummary
from .store import EventHub, ReleaseStore, sse_message


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title="ANACIM Forecast Dashboard API", version="0.1.0")
    app.state.settings = settings
    app.state.store = ReleaseStore(settings.output_root)
    app.state.events = EventHub()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/products")
    async def products() -> dict[str, list[ProductCategory]]:
        return catalog_payload()

    @app.get("/api/releases", response_model=list[ReleaseSummary])
    async def releases() -> list[ReleaseSummary]:
        return [_release_summary(release) for release in app.state.store.list_releases()]

    @app.get("/api/releases/{release_id}", response_model=ReleaseDetail)
    async def release_detail(release_id: str) -> ReleaseDetail:
        release = app.state.store.get_release(release_id)
        if not release:
            raise HTTPException(status_code=404, detail="Release not found")
        return _release_detail(release)

    @app.get("/api/artifacts/{release_id}/{artifact_name}")
    async def artifact(release_id: str, artifact_name: str) -> FileResponse:
        indexed_artifact = app.state.store.get_artifact(release_id, artifact_name)
        if not indexed_artifact:
            raise HTTPException(status_code=404, detail="Artifact not found")
        return FileResponse(indexed_artifact.path)

    @app.post("/api/refresh", response_model=RefreshResult)
    async def refresh(authorization: str | None = Header(default=None)) -> RefreshResult:
        token = app.state.settings.webhook_token
        if token and authorization != f"Bearer {token}":
            raise HTTPException(status_code=401, detail="Invalid refresh token")

        refreshed = await app.state.store.refresh()
        payload = {"status": "ok", "release_count": len(refreshed)}
        await app.state.events.publish(payload)
        return RefreshResult(**payload)

    @app.get("/api/events")
    async def events(request: Request) -> StreamingResponse:
        async def event_stream() -> AsyncGenerator[str, None]:
            queue = await app.state.events.subscribe()
            yield sse_message("connected", {"status": "ok"})
            try:
                while not await request.is_disconnected():
                    payload = await queue.get()
                    yield sse_message("refresh", payload)
            finally:
                app.state.events.unsubscribe(queue)

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    return app


def _release_summary(release: IndexedRelease) -> ReleaseSummary:
    return ReleaseSummary(
        id=release.id,
        run_id=release.run_id,
        issued_at=release.issued_at,
        modified_at=release.modified_at,
        artifact_count=len(release.artifacts),
        products=release.products,
        metadata=release.metadata,
    )


def _release_detail(release: IndexedRelease) -> ReleaseDetail:
    summary = _release_summary(release)
    summary_payload = summary.model_dump() if hasattr(summary, "model_dump") else summary.dict()
    return ReleaseDetail(
        **summary_payload,
        artifacts=[
            Artifact(
                name=artifact.name,
                product_id=artifact.product_id,
                product_name=artifact.product_name,
                kind=artifact.kind,
                size_bytes=artifact.size_bytes,
                modified_at=artifact.modified_at,
                url=f"/api/artifacts/{release.id}/{artifact.name}",
                metadata=artifact.metadata,
            )
            for artifact in release.artifacts
        ],
    )


app = create_app()
