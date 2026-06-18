from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from .ingest import IndexedArtifact, IndexedRelease, scan_releases


class ReleaseStore:
    def __init__(self, output_root: Path) -> None:
        self.output_root = output_root
        self._lock = asyncio.Lock()
        self._releases: list[IndexedRelease] = scan_releases(output_root)

    async def refresh(self) -> list[IndexedRelease]:
        async with self._lock:
            self._releases = scan_releases(self.output_root)
            return self._releases

    def list_releases(self) -> list[IndexedRelease]:
        return list(self._releases)

    def get_release(self, release_id: str) -> IndexedRelease | None:
        return next((release for release in self._releases if release.id == release_id), None)

    def get_artifact(self, release_id: str, artifact_name: str) -> IndexedArtifact | None:
        release = self.get_release(release_id)
        if not release:
            return None
        return next((artifact for artifact in release.artifacts if artifact.name == artifact_name), None)


class EventHub:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()

    async def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=20)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(queue)

    async def publish(self, payload: dict[str, Any]) -> None:
        stale: list[asyncio.Queue[dict[str, Any]]] = []
        for queue in self._subscribers:
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                stale.append(queue)
        for queue in stale:
            self.unsubscribe(queue)


def sse_message(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"
