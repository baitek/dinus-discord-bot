from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from dinus_bot.dinosaurs.content import (
    CATALOG_RELATIVE_PATH,
    REPORT_RELATIVE_PATH,
    Catalog,
    CatalogEntry,
    CatalogError,
    ImageCredit,
    check_content,
    load_catalog,
    render_missing_report,
)

SOURCE_URL = "https://example.com/dinosaurs.txt"


def make_entry(entry_id: str, status: str = "draft", **overrides: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "id": entry_id,
        "source_name": entry_id.title(),
        "status": status,
        "display_name": None,
        "fact_pl": None,
        "basic_data": None,
        "image": None,
        "excluded_reason": None,
    }
    entry.update(overrides)
    return entry


def make_ready_entry(entry_id: str, image_path: str = "assets/dinosaurs/test.jpg") -> dict[str, Any]:
    return make_entry(
        entry_id,
        status="ready",
        display_name="Testozaur",
        fact_pl="Testowy fakt o dinozaurze.",
        basic_data={
            "time": "150-145 mln lat temu",
            "length": "9 m",
            "height": "4 m",
            "weight": "2 t",
            "diet": "rośliny",
        },
        image={
            "file": image_path,
            "author": "Test Author",
            "license": "CC BY 4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0",
            "source_url": "https://commons.wikimedia.org/wiki/File:Test.jpg",
        },
    )


def write_catalog(root: Path, entries: list[dict[str, Any]]) -> Catalog:
    catalog_dir = root / CATALOG_RELATIVE_PATH.parent
    catalog_dir.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": 1, "source_url": SOURCE_URL, "entries": entries}
    (root / CATALOG_RELATIVE_PATH).write_text(json.dumps(payload), encoding="utf-8")
    return load_catalog(root)


def write_report(root: Path, catalog: Catalog) -> None:
    report_path = root / REPORT_RELATIVE_PATH
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_missing_report(catalog), encoding="utf-8")


def write_image(root: Path, relative: str = "assets/dinosaurs/test.jpg", content: bytes = b"image") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def test_load_catalog_with_all_statuses(tmp_path: Path) -> None:
    write_image(tmp_path)
    entries = [
        make_ready_entry("ready-one"),
        make_entry(
            "needs-one",
            status="needs_image",
            display_name="Czekający",
            fact_pl="Fakt.",
        ),
        make_entry("draft-one"),
        make_entry("excluded-one", status="excluded", excluded_reason="Not a dinosaur"),
    ]
    write_catalog(tmp_path, entries)
    write_report(tmp_path, load_catalog(tmp_path))

    catalog = check_content(tmp_path)
    assert catalog.counts() == {"draft": 1, "needs_image": 1, "excluded": 1, "ready": 1}
    assert catalog.source_url == SOURCE_URL
    ready = catalog.ready_facts
    assert len(ready) == 1
    assert ready[0].id == "ready-one"
    assert ready[0].display_name == "Testozaur"
    assert ready[0].basic_data.time == "150-145 mln lat temu"
    assert ready[0].basic_data.diet == "rośliny"
    assert ready[0].image.file == "assets/dinosaurs/test.jpg"


def test_missing_catalog_is_reported(tmp_path: Path) -> None:
    with pytest.raises(CatalogError, match="not found"):
        load_catalog(tmp_path)


def test_invalid_json_is_reported(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / CATALOG_RELATIVE_PATH).write_text("{nope", encoding="utf-8")
    with pytest.raises(CatalogError, match="not valid JSON"):
        load_catalog(tmp_path)


@pytest.mark.parametrize(
    "status,overrides,match",
    [
        ("ready", {"display_name": None}, "display_name is required"),
        ("ready", {"fact_pl": None}, "fact_pl is required"),
        ("ready", {"basic_data": None}, "basic_data is required"),
        ("ready", {"excluded_reason": "nope"}, "excluded_reason is not allowed"),
        ("needs_image", {"display_name": None}, "display_name is required"),
        ("needs_image", {"fact_pl": None}, "fact_pl is required"),
        ("needs_image", {"excluded_reason": "nope"}, "excluded_reason is not allowed"),
        ("excluded", {"excluded_reason": None}, "excluded_reason is required"),
        ("unknown", {}, "status must be one of"),
    ],
)
def test_status_field_requirements(
    tmp_path: Path,
    status: str,
    overrides: dict[str, Any],
    match: str,
) -> None:
    write_image(tmp_path)
    if status == "ready":
        entry = make_ready_entry("one")
    elif status == "needs_image":
        entry = make_entry("one", status="needs_image", display_name="Test", fact_pl="Fakt.")
    else:
        entry = make_entry("one", status=status, excluded_reason="reason")
    entry.update(overrides)
    with pytest.raises(CatalogError, match=match):
        write_catalog(tmp_path, [entry])


def test_needs_image_draft_and_excluded_reject_images(tmp_path: Path) -> None:
    write_image(tmp_path)
    ready_image = make_ready_entry("one")["image"]
    for status, extra in (
        ("needs_image", {"display_name": "Test", "fact_pl": "Fakt."}),
        ("draft", {}),
        ("excluded", {"excluded_reason": "Nie dinozaur"}),
    ):
        entry = make_entry("one", status=status, image=ready_image, **extra)
        with pytest.raises(CatalogError, match="image must be null"):
            write_catalog(tmp_path, [entry])


def test_non_ready_statuses_reject_basic_data(tmp_path: Path) -> None:
    write_image(tmp_path)
    basic_data = make_ready_entry("one")["basic_data"]
    for status, extra in (
        ("needs_image", {"display_name": "Test", "fact_pl": "Fakt."}),
        ("draft", {}),
        ("excluded", {"excluded_reason": "Nie dinozaur"}),
    ):
        entry = make_entry("one", status=status, basic_data=basic_data, **extra)
        with pytest.raises(CatalogError, match="basic_data must be null"):
            write_catalog(tmp_path, [entry])


@pytest.mark.parametrize(
    "basic_data,match",
    [
        ("dane", "must be an object"),
        ({"time": "150 mya", "length": "9 m", "height": None, "weight": "2 t"}, "missing fields: diet"),
        (
            {
                "time": "150 mya",
                "length": "9 m",
                "height": None,
                "weight": "2 t",
                "diet": "rośliny",
                "extra": "x",
            },
            "unknown fields: extra",
        ),
        (
            {"time": " ", "length": "9 m", "height": None, "weight": "2 t", "diet": "rośliny"},
            ".time must be a non-empty string",
        ),
        (
            {"time": "150 mya", "length": "9 m", "height": 4, "weight": "2 t", "diet": "rośliny"},
            ".height must be a non-empty string or null",
        ),
        (
            {"time": "150 mya", "length": "x" * 121, "height": None, "weight": "2 t", "diet": "rośliny"},
            ".length exceeds 120 characters",
        ),
    ],
)
def test_basic_data_validation(tmp_path: Path, basic_data: Any, match: str) -> None:
    write_image(tmp_path)
    entry = make_ready_entry("one")
    entry["basic_data"] = basic_data
    with pytest.raises(CatalogError, match=match):
        write_catalog(tmp_path, [entry])


def test_basic_data_accepts_null_height_and_trims_values(tmp_path: Path) -> None:
    write_image(tmp_path)
    entry = make_ready_entry("one")
    entry["basic_data"]["height"] = None
    entry["basic_data"]["diet"] = "  mięso  "
    catalog = write_catalog(tmp_path, [entry])
    fact = catalog.ready_facts[0]
    assert fact.basic_data.height is None
    assert fact.basic_data.diet == "mięso"


@pytest.mark.parametrize(
    "image_path,match",
    [
        ("/etc/passwd", "relative path"),
        ("assets/dinosaurs/../secret.jpg", "relative path"),
        ("other/test.jpg", "must be under assets/dinosaurs/"),
        ("assets/dinosaurs/test.gif", "extensions"),
    ],
)
def test_image_path_validation(tmp_path: Path, image_path: str, match: str) -> None:
    with pytest.raises(CatalogError, match=match):
        write_catalog(tmp_path, [make_ready_entry("one", image_path=image_path)])


def test_image_must_exist_and_be_bounded(tmp_path: Path) -> None:
    with pytest.raises(CatalogError, match="does not exist"):
        write_catalog(tmp_path, [make_ready_entry("one")])

    write_image(tmp_path, content=b"")
    with pytest.raises(CatalogError, match="is empty"):
        write_catalog(tmp_path, [make_ready_entry("one")])

    write_image(tmp_path, content=b"x" * (1_048_576 + 1))
    with pytest.raises(CatalogError, match="too large"):
        write_catalog(tmp_path, [make_ready_entry("one")])


def test_image_urls_and_credit_length_validation(tmp_path: Path) -> None:
    write_image(tmp_path)
    entry = make_ready_entry("one")
    entry["image"]["license_url"] = "ftp://example.com/license"
    with pytest.raises(CatalogError, match="license_url must be an http"):
        write_catalog(tmp_path, [entry])

    entry = make_ready_entry("one")
    entry["image"]["source_url"] = "not a url"
    with pytest.raises(CatalogError, match="source_url must be an http"):
        write_catalog(tmp_path, [entry])

    entry = make_ready_entry("one")
    entry["image"]["author"] = "A" * 300
    with pytest.raises(CatalogError, match="credit line is too long"):
        write_catalog(tmp_path, [entry])


def test_duplicate_id_and_field_lengths(tmp_path: Path) -> None:
    write_image(tmp_path)
    with pytest.raises(CatalogError, match="duplicate id"):
        write_catalog(tmp_path, [make_ready_entry("same"), make_ready_entry("same")])

    entry = make_ready_entry("one")
    entry["fact_pl"] = "x" * 601
    with pytest.raises(CatalogError, match="fact_pl exceeds"):
        write_catalog(tmp_path, [entry])


@pytest.mark.parametrize("schema_version", [None, 2, "1"])
def test_schema_version_and_source_url_required(tmp_path: Path, schema_version: Any) -> None:
    payload = {"schema_version": schema_version, "source_url": SOURCE_URL, "entries": []}
    (tmp_path / "data").mkdir()
    (tmp_path / CATALOG_RELATIVE_PATH).write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(CatalogError, match="schema_version 1"):
        load_catalog(tmp_path)


def test_missing_report_and_stale_report(tmp_path: Path) -> None:
    write_image(tmp_path)
    write_catalog(tmp_path, [make_ready_entry("one")])
    with pytest.raises(CatalogError, match="Missing image report"):
        check_content(tmp_path)

    write_report(tmp_path, load_catalog(tmp_path))
    check_content(tmp_path)

    (tmp_path / REPORT_RELATIVE_PATH).write_text("stale\n", encoding="utf-8")
    with pytest.raises(CatalogError, match="out of date"):
        check_content(tmp_path)


def test_report_lists_only_entries_without_images() -> None:
    image = ImageCredit(
        file="assets/dinosaurs/test.jpg",
        author="Author",
        license="CC0",
        license_url="https://creativecommons.org/publicdomain/zero/1.0/",
        source_url="https://commons.wikimedia.org/wiki/File:Test.jpg",
    )
    catalog = Catalog(
        source_url=SOURCE_URL,
        entries=(
            CatalogEntry(
                id="ready-one",
                source_name="Ready One",
                status="ready",
                display_name="Gotowy",
                fact_pl="Fakt.",
                image=image,
            ),
            CatalogEntry(
                id="excluded-one",
                source_name="Excluded One",
                status="excluded",
                excluded_reason="Not a dinosaur",
            ),
            CatalogEntry(id="beta", source_name="Beta", status="draft"),
            CatalogEntry(id="alpha", source_name="Alpha", status="draft"),
            CatalogEntry(
                id="gamma",
                source_name="Gamma",
                status="needs_image",
                display_name="Gamma",
                fact_pl="Fakt.",
            ),
        ),
    )
    report = render_missing_report(catalog)
    assert "needs_image (1)" in report
    assert "draft (2)" in report
    assert "- Beta (beta)" in report
    assert "- Alpha (alpha)" in report
    assert report.index("- Alpha (alpha)") < report.index("- Beta (beta)")
    assert "ready-one" not in report
    assert "excluded-one" not in report
