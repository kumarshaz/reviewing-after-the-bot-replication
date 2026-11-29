#!/usr/bin/env python3
"""
Milestone Results Snapshot Archiver
===================================
Creates an immutable timestamped backup of `replication/results/` inside
`replication/results/archive/` (gitignored) with SHA-256 verification before
running experimental recomputations.

Usage:
  python3 replication/scripts/archive_results.py --label pre_recompute
  python3 replication/scripts/archive_results.py --list
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import shutil
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPLICATION_DIR = SCRIPT_DIR.parent
RESULTS_DIR = REPLICATION_DIR / "results"
ARCHIVE_ROOT = RESULTS_DIR / "archive"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def list_archives() -> None:
    if not ARCHIVE_ROOT.exists():
        print("No archives found under", ARCHIVE_ROOT)
        return
    snaps = sorted(p for p in ARCHIVE_ROOT.iterdir() if p.is_dir())
    if not snaps:
        print("No archives found under", ARCHIVE_ROOT)
        return
    for snap in snaps:
        manifest = snap / "archive_manifest.json"
        count = 0
        if manifest.exists():
            count = len(json.loads(manifest.read_text(encoding="utf-8")).get("files", []))
        print(f"- {snap.name} ({count} files)")


def create_archive(label: str) -> Path:
    safe_label = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in label).strip("_") or "snapshot"
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = ARCHIVE_ROOT / f"{ts}_{safe_label}"
    (dest / "data_tables").mkdir(parents=True, exist_ok=True)

    archived: list[dict[str, str | int]] = []
    for item in sorted(RESULTS_DIR.iterdir()):
        if item.is_file() and item.suffix in (".json", ".md"):
            target = dest / item.name
            shutil.copy2(item, target)
            archived.append({"relative_path": item.name, "bytes": target.stat().st_size, "sha256": _sha256(target)})

    tables_dir = RESULTS_DIR / "data_tables"
    if tables_dir.exists():
        for csv_path in sorted(tables_dir.glob("*.csv")):
            target = dest / "data_tables" / csv_path.name
            shutil.copy2(csv_path, target)
            archived.append({"relative_path": f"data_tables/{csv_path.name}", "bytes": target.stat().st_size, "sha256": _sha256(target)})

    (dest / "archive_manifest.json").write_text(
        json.dumps({"archived_utc": ts, "label": safe_label, "files": archived}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Archived {len(archived)} canonical result files -> {dest}")
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="Snapshot replication/results/ into gitignored archive.")
    parser.add_argument("--label", default="milestone", help="Descriptive tag for snapshot folder.")
    parser.add_argument("--list", action="store_true", help="List existing result snapshots.")
    args = parser.parse_args()
    if args.list:
        list_archives()
    else:
        create_archive(args.label)


if __name__ == "__main__":
    main()
