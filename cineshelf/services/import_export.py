"""Portable JSON v1 Watchlist Export & Import (Merge / Replace)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Literal

from cineshelf import __app_name__, __version__
from cineshelf.models import MediaItem, utc_now_iso
from cineshelf.storage.sqlite_repo import LibraryRepository

SCHEMA_VERSION = 1


@dataclass
class ImportSummary:
    mode: str
    total_in_file: int = 0
    added: int = 0
    updated: int = 0
    skipped: int = 0


class ImportExportService:
    """Exports and imports the CineShelf watchlist as portable JSON v1."""

    def __init__(self, repo: LibraryRepository) -> None:
        self.repo = repo

    def export_json(self, dest_path: str | Path) -> Path:
        path = Path(dest_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        items = self.repo.list_items()
        payload = {
            "schema_version": SCHEMA_VERSION,
            "app": __app_name__,
            "app_version": __version__,
            "exported_at": utc_now_iso(),
            "items": [item.to_export_dict() for item in items],
        }
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def import_json(
        self,
        src_path: str | Path,
        mode: Literal["merge", "replace"] = "merge",
    ) -> ImportSummary:
        path = Path(src_path)
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
            raise ValueError("Invalid CineShelf JSON format: missing 'items' list.")

        summary = ImportSummary(mode=mode, total_in_file=len(raw["items"]))
        if mode == "replace":
            self.repo.clear_all()

        for entry in raw["items"]:
            if not isinstance(entry, dict) or not entry.get("title"):
                summary.skipped += 1
                continue

            incoming = MediaItem.from_export_dict(entry)
            if mode == "replace":
                self.repo.upsert_item(incoming)
                summary.added += 1
                continue

            existing = self.repo.get_by_id(incoming.id) or self.repo.find_by_normalized_key(
                incoming.normalized_key
            )
            if existing is None:
                self.repo.upsert_item(incoming)
                summary.added += 1
            elif incoming.updated_at > existing.updated_at:
                # Preserve local files and cached poster while adopting newer watchlist state
                incoming.id = existing.id
                incoming.local_files = existing.local_files
                incoming.poster_local_path = existing.poster_local_path
                if not incoming.overview:
                    incoming.overview = existing.overview
                if not incoming.poster_url:
                    incoming.poster_url = existing.poster_url
                self.repo.upsert_item(incoming)
                summary.updated += 1
            else:
                summary.skipped += 1

        return summary
