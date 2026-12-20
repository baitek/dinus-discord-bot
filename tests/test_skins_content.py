from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from dinus_bot.skins.catalog import (
    CATALOG_RELATIVE_PATH,
    SkinCatalogError,
    check_skin_content,
    load_skin_catalog,
)
from dinus_bot.skins.presentation import format_skin_identity

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_URL = "https://example.com/skins"
IMAGE_SOURCE_URL = "https://example.com/primordium-vandal.png"
IMAGE_PATH = "assets/skins/test.png"


def make_entry(entry_id: str = "test-skin", **overrides: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "id": entry_id,
        "display_name": "Test Skin",
        "release_date": "2024-03-05",
        "edition": "Exclusive",
        "image": {
            "file": IMAGE_PATH,
            "source_url": IMAGE_SOURCE_URL,
        },
    }
    entry.update(overrides)
    return entry


def write_image(root: Path, relative: str = IMAGE_PATH, content: bytes = b"image") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def write_catalog(root: Path, entries: list[dict[str, Any]]) -> None:
    path = root / CATALOG_RELATIVE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "release_dates_source_url": SOURCE_URL,
        "entries": entries,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_load_catalog_accepts_complete_and_missing_metadata(tmp_path: Path) -> None:
    write_image(tmp_path)
    entries = [
        make_entry("primordium-vandal", display_name="Primordium Vandal"),
        make_entry(
            "missing-metadata",
            release_date=None,
            edition=None,
        ),
    ]
    write_catalog(tmp_path, entries)

    catalog = check_skin_content(tmp_path)

    assert catalog.count == 2
    assert catalog.release_dates_source_url == SOURCE_URL
    primordium = catalog.entries[0]
    assert primordium.id == "primordium-vandal"
    assert primordium.display_name == "Primordium Vandal"
    assert primordium.release_date.isoformat() == "2024-03-05"
    assert primordium.edition == "Exclusive"
    assert primordium.image.file == IMAGE_PATH
    missing = catalog.entries[1]
    assert missing.release_date is None
    assert missing.edition is None


def test_missing_and_invalid_json_catalog_are_reported(tmp_path: Path) -> None:
    with pytest.raises(SkinCatalogError, match="not found"):
        load_skin_catalog(tmp_path)

    path = tmp_path / CATALOG_RELATIVE_PATH
    path.parent.mkdir(parents=True)
    path.write_text("{bad", encoding="utf-8")
    with pytest.raises(SkinCatalogError, match="not valid JSON"):
        load_skin_catalog(tmp_path)


@pytest.mark.parametrize(
    "entry,error,match",
    [
        (make_entry("Bad ID"), "invalid id", "invalid id"),
        (make_entry(display_name=" "), "display_name", "display_name must be a non-empty"),
        (make_entry(display_name="x" * 121), "display_name", "display_name exceeds 120"),
        (make_entry("one", release_date="2024-3-5"), "release_date", "ISO date"),
        (make_entry("one", release_date="2024-02-30"), "release_date", "valid calendar date"),
        (make_entry("one", edition=" "), "edition", "edition must be a non-empty"),
        (make_entry("one", edition="x" * 81), "edition", "edition exceeds 80"),
    ],
)
def test_entry_field_validation(
    tmp_path: Path,
    entry: dict[str, Any],
    error: str,
    match: str,
) -> None:
    write_image(tmp_path)
    write_catalog(tmp_path, [entry])
    with pytest.raises(SkinCatalogError, match=match) as exc_info:
        load_skin_catalog(tmp_path)
    assert error in str(exc_info.value)


@pytest.mark.parametrize(
    "image_path,match",
    [
        ("/etc/passwd", "relative path"),
        ("assets/skins/../secret.png", "relative path"),
        ("assets/dinosaurs/test.png", "must be under assets/skins/"),
        ("assets/skins/test.gif", "extensions"),
    ],
)
def test_image_path_validation(tmp_path: Path, image_path: str, match: str) -> None:
    write_catalog(tmp_path, [make_entry(image={"file": image_path, "source_url": IMAGE_SOURCE_URL})])
    with pytest.raises(SkinCatalogError, match=match):
        load_skin_catalog(tmp_path)


def test_image_must_exist_be_non_empty_and_bounded(tmp_path: Path) -> None:
    write_catalog(tmp_path, [make_entry()])
    with pytest.raises(SkinCatalogError, match="does not exist"):
        load_skin_catalog(tmp_path)

    write_image(tmp_path, content=b"")
    with pytest.raises(SkinCatalogError, match="is empty"):
        load_skin_catalog(tmp_path)

    write_image(tmp_path, content=b"x" * 1_048_577)
    with pytest.raises(SkinCatalogError, match="too large"):
        load_skin_catalog(tmp_path)


def test_image_source_url_must_be_http(tmp_path: Path) -> None:
    write_image(tmp_path)
    write_catalog(tmp_path, [make_entry(image={"file": IMAGE_PATH, "source_url": "ftp://example.com/a"})])
    with pytest.raises(SkinCatalogError, match="source_url must be an http"):
        load_skin_catalog(tmp_path)


def test_duplicate_ids_are_rejected(tmp_path: Path) -> None:
    write_image(tmp_path)
    write_catalog(tmp_path, [make_entry("same"), make_entry("same")])
    with pytest.raises(SkinCatalogError, match="duplicate id"):
        load_skin_catalog(tmp_path)


@pytest.mark.parametrize(
    "payload,error",
    [
        ({"schema_version": 2, "release_dates_source_url": SOURCE_URL, "entries": []}, "schema_version 1"),
        (
            {"schema_version": 1, "release_dates_source_url": "nope", "entries": []},
            "release_dates_source_url",
        ),
        ({"schema_version": 1, "release_dates_source_url": SOURCE_URL, "entries": {}}, "entries list"),
    ],
)
def test_catalog_header_validation(tmp_path: Path, payload: dict[str, Any], error: str) -> None:
    path = tmp_path / CATALOG_RELATIVE_PATH
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(SkinCatalogError, match=error):
        load_skin_catalog(tmp_path)


def test_empty_catalog_is_rejected_by_content_check(tmp_path: Path) -> None:
    write_catalog(tmp_path, [])
    with pytest.raises(SkinCatalogError, match="has no skins"):
        check_skin_content(tmp_path)


def test_repository_skin_content_is_valid_and_complete() -> None:
    catalog = check_skin_content(REPO_ROOT)
    assert catalog.count == 479
    by_id = {skin.id: skin for skin in catalog.entries}
    primordium = by_id["primordium-vandal"]
    assert primordium.display_name == "Primordium Vandal"
    assert primordium.release_date.isoformat() == "2024-03-05"
    assert primordium.edition == "Exclusive"
    assert primordium.image.file == "assets/skins/primordium-vandal.png"

    image_files = {skin.image.file for skin in catalog.entries}
    assert len(image_files) == 479
    for skin in catalog.entries:
        assert skin.display_name
        assert "\u2014" not in skin.display_name
        assert format_skin_identity(skin).startswith("Dzisiaj jesteś **")
        assert skin.image.source_url.startswith("https://media.valorant-api.com/")
        assert (REPO_ROOT / skin.image.file).is_file()

    asset_files = {
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "assets/skins").iterdir()
        if path.is_file()
    }
    assert asset_files == image_files
