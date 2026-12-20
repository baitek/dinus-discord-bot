#!/usr/bin/env python3
"""Validate the Valorant skin catalog and its referenced images."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from dinus_bot.skins.catalog import SkinCatalogError, check_skin_content  # noqa: E402


def main() -> int:
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO_ROOT
    try:
        catalog = check_skin_content(root)
    except SkinCatalogError as exc:
        print("Skin content check failed:", file=sys.stderr)
        for error in exc.errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"OK: {catalog.count} skin entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
