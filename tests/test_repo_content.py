from __future__ import annotations

from pathlib import Path

from dinus_bot.dinosaurs.content import check_content

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_repository_content_is_valid_and_complete() -> None:
    catalog = check_content(REPO_ROOT)
    counts = catalog.counts()

    assert len(catalog.entries) == 756
    assert counts == {"draft": 651, "needs_image": 0, "excluded": 0, "ready": 105}
    assert len(catalog.ready_facts) == 105

    image_files = {fact.image.file for fact in catalog.ready_facts}
    assert len(image_files) == 105
    for fact in catalog.ready_facts:
        assert fact.display_name
        assert fact.fact_pl
        assert "—" not in fact.fact_pl
        assert fact.basic_data.time
        assert fact.basic_data.length
        assert fact.basic_data.weight
        assert fact.basic_data.diet
        for value in (
            fact.basic_data.time,
            fact.basic_data.length,
            fact.basic_data.height,
            fact.basic_data.weight,
            fact.basic_data.diet,
        ):
            if value is not None:
                assert "—" not in value
        assert fact.image.author
        assert fact.image.license
        assert (REPO_ROOT / fact.image.file).is_file()

    asset_files = {
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "assets/dinosaurs").iterdir()
        if path.is_file()
    }
    assert asset_files == image_files
