#!/usr/bin/env python3
"""Validate catalog content, referenced images, and the generated missing-image report."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from dinus_bot.dinosaurs.content import CatalogError, check_content  # noqa: E402


def main() -> int:
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO_ROOT
    try:
        catalog = check_content(root)
    except CatalogError as exc:
        print("Content check failed:", file=sys.stderr)
        for error in exc.errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    counts = catalog.counts()
    print(
        f"OK: {len(catalog.entries)} entries. "
        f"draft={counts['draft']}, needs_image={counts['needs_image']}, "
        f"excluded={counts['excluded']}, ready={counts['ready']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
