#!/usr/bin/env python3
"""Import the upstream dinosaur list into data/catalog.json.

The script keeps existing entries and appends new upstream entries as drafts.
Usage: python scripts/import_source.py [--source-file PATH] [--source-url URL]
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from dinus_bot.dinosaurs.catalog_import import SOURCE_URL, merge_catalog, parse_source  # noqa: E402
from dinus_bot.dinosaurs.content import CATALOG_RELATIVE_PATH  # noqa: E402

USER_AGENT = "DinusDiscordBot/0.1 (content import)"


def fetch_source(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8")


def write_catalog(path: Path, catalog: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
    fd, temp_name = tempfile.mkstemp(prefix=".catalog.", suffix=".tmp", dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with open(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        temp_path.replace(path)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-file", type=Path, help="Read the source list from a local file")
    parser.add_argument("--source-url", default=SOURCE_URL)
    args = parser.parse_args()

    if args.source_file:
        source_text = args.source_file.read_text(encoding="utf-8")
    else:
        source_text = fetch_source(args.source_url)

    parsed = parse_source(source_text)
    catalog_path = REPO_ROOT / CATALOG_RELATIVE_PATH
    existing = None
    if catalog_path.exists():
        existing = json.loads(catalog_path.read_text(encoding="utf-8"))

    catalog, summary = merge_catalog(existing, parsed, source_url=args.source_url)
    write_catalog(catalog_path, catalog)
    print(
        f"Parsed {summary.parsed} source entries: "
        f"{summary.added} added, {summary.preserved} preserved. "
        f"Total entries: {len(catalog['entries'])}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
