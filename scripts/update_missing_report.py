#!/usr/bin/env python3
"""Regenerate data/missing_images.txt from data/catalog.json."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from dinus_bot.dinosaurs.content import (  # noqa: E402
    REPORT_RELATIVE_PATH,
    load_catalog,
    render_missing_report,
)


def main() -> int:
    catalog = load_catalog(REPO_ROOT)
    report_path = REPO_ROOT / REPORT_RELATIVE_PATH
    report_path.write_text(render_missing_report(catalog), encoding="utf-8")
    counts = catalog.counts()
    print(
        "Wrote "
        f"{REPORT_RELATIVE_PATH.as_posix()}: "
        f"draft={counts['draft']}, needs_image={counts['needs_image']}, "
        f"excluded={counts['excluded']}, ready={counts['ready']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
