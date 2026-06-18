from __future__ import annotations

import json
import os
from pathlib import Path

from app.ingest import classify_artifact, scan_releases


def test_classifies_current_html_artifacts(tmp_path: Path) -> None:
    pm10 = tmp_path / "PM10_ANACIM.html"
    rain = tmp_path / "Anacim_prevision_pluie.html"
    marine = tmp_path / "MARINE_ANACIM.html"
    marine_duplicate = tmp_path / "MARINE_ANACIM (1).html"
    marine_weather = tmp_path / "Weather_MARINE_ANACIM.html"
    marine_sap = tmp_path / "SAP_MARINE_ANACIM.html"

    for artifact in (pm10, rain, marine, marine_duplicate, marine_weather, marine_sap):
        artifact.write_text("<html></html>", encoding="utf-8")

    assert classify_artifact(pm10)[:3] == ("pm10", "PM10", "html")
    assert classify_artifact(rain)[:3] == ("rainfall", "Prévision de Pluie", "html")
    assert classify_artifact(marine)[:3] == ("marine", "Marine Product", "html")
    assert classify_artifact(marine_duplicate)[:3] == ("marine", "Marine Product", "html")
    assert classify_artifact(marine_weather)[:3] == ("marine", "Marine Product", "html")
    assert classify_artifact(marine_sap)[:3] == ("marine", "Marine Product", "html")


def test_scans_manifest_release(tmp_path: Path) -> None:
    release_dir = tmp_path / "2026-06-18T0600Z"
    release_dir.mkdir()
    report = release_dir / "rain.html"
    report.write_text("<html>rain</html>", encoding="utf-8")
    (release_dir / "forecast_manifest.json").write_text(
        json.dumps(
            {
                "run_id": "run-123",
                "issued_at": "2026-06-18T06:00:00Z",
                "products": [
                    {
                        "id": "rainfall",
                        "name": "Prévision de Pluie",
                    }
                ],
                "artifacts": [
                    {
                        "path": "rain.html",
                        "product_id": "rainfall",
                        "kind": "html",
                        "lead_time": "day-1",
                    }
                ],
                "metadata": {"model": "test"},
            }
        ),
        encoding="utf-8",
    )

    releases = scan_releases(tmp_path)

    assert len(releases) == 1
    assert releases[0].run_id == "run-123"
    assert releases[0].issued_at == "2026-06-18T06:00:00Z"
    assert releases[0].artifacts[0].metadata["lead_time"] == "day-1"
    assert releases[0].products == ["rainfall"]


def test_sorts_releases_by_issued_at_desc(tmp_path: Path) -> None:
    older = tmp_path / "older"
    newer = tmp_path / "newer"
    older.mkdir()
    newer.mkdir()

    for release_dir, issued_at in (
        (older, "2026-06-17T06:00:00Z"),
        (newer, "2026-06-18T06:00:00Z"),
    ):
        (release_dir / "PM10_ANACIM.html").write_text("<html></html>", encoding="utf-8")
        (release_dir / "forecast_manifest.json").write_text(
            json.dumps(
                {
                    "run_id": release_dir.name,
                    "issued_at": issued_at,
                    "artifacts": [
                        {
                            "path": "PM10_ANACIM.html",
                            "product_id": "pm10",
                            "product_name": "PM10",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

    assert [release.id for release in scan_releases(tmp_path)] == ["newer", "older"]


def test_scans_product_nested_manifest_artifacts(tmp_path: Path) -> None:
    release_dir = tmp_path / "nested"
    release_dir.mkdir()
    report = release_dir / "marine.html"
    report.write_text("<html>marine</html>", encoding="utf-8")
    (release_dir / "forecast_manifest.json").write_text(
        json.dumps(
            {
                "run_id": "nested",
                "issued_at": "2026-06-18T09:00:00Z",
                "products": {
                    "marine": {
                        "name": "Météo Marine",
                        "artifacts": [{"path": "marine.html", "kind": "html"}],
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    releases = scan_releases(tmp_path)

    assert len(releases) == 1
    assert releases[0].artifacts[0].product_id == "marine"
    assert releases[0].artifacts[0].product_name == "Météo Marine"


def test_scans_legacy_release_from_current_html_names(tmp_path: Path) -> None:
    release_dir = tmp_path / "legacy-run"
    release_dir.mkdir()
    (release_dir / "PM10_ANACIM.html").write_text("<html>pm10</html>", encoding="utf-8")
    (release_dir / "ignore.txt").write_text("ignored", encoding="utf-8")
    os.utime(release_dir, (1_800_000_000, 1_800_000_000))

    releases = scan_releases(tmp_path)

    assert len(releases) == 1
    assert releases[0].id == "legacy-run"
    assert releases[0].metadata["source"] == "legacy_html"
    assert releases[0].artifacts[0].product_id == "pm10"
