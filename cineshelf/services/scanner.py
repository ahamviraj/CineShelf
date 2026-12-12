"""Local folder scanner and filename parser using guessit."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from guessit import guessit

from cineshelf.models import LocalFile, MediaItem, MediaType, utc_now_iso
from cineshelf.storage.sqlite_repo import LibraryRepository

if TYPE_CHECKING:
    from cineshelf.services.metadata import MetadataService

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".m4v"}


@dataclass
class ParsedMedia:
    title: str
    media_type: MediaType
    year: int | None = None
    season: int | None = None
    episode: int | None = None
    episode_title: str = ""


@dataclass
class ScanSummary:
    folders_scanned: int = 0
    files_found: int = 0
    items_added: int = 0
    items_updated: int = 0
    files_pruned: int = 0
    metadata_enriched: int = 0
    errors: list[str] = field(default_factory=list)


def parse_video_filename(file_path: str | Path) -> ParsedMedia:
    """Parse movie or TV episode metadata from a video file path."""
    path = Path(file_path)
    guess = guessit(path.name)

    raw_title = str(guess.get("title") or "").strip()
    if not raw_title and path.parent.name:
        parent_guess = guessit(path.parent.name)
        raw_title = str(parent_guess.get("title") or path.parent.name).strip()
    if not raw_title:
        raw_title = path.stem

    season = guess.get("season")
    episode = guess.get("episode")
    if isinstance(episode, list):
        episode = episode[0] if episode else None
    if isinstance(season, list):
        season = season[0] if season else None

    is_episode = (
        guess.get("type") == "episode"
        or season is not None
        or episode is not None
    )
    media_type = MediaType.SERIES if is_episode else MediaType.MOVIE

    year = guess.get("year")
    if isinstance(year, list):
        year = year[0] if year else None

    ep_title = str(guess.get("episode_title") or "").strip()
    return ParsedMedia(
        title=raw_title.title() if raw_title.islower() else raw_title,
        media_type=media_type,
        year=int(year) if year is not None else None,
        season=int(season) if season is not None else None,
        episode=int(episode) if episode is not None else None,
        episode_title=ep_title,
    )


class ScannerService:
    """Scans assigned local folders and syncs discovered media into SQLite."""

    def __init__(
        self,
        repo: LibraryRepository,
        metadata_service: MetadataService | None = None,
    ) -> None:
        self.repo = repo
        self.metadata_service = metadata_service

    def scan_folders(
        self,
        folders: list[str | Path],
        fetch_metadata: bool = True,
    ) -> ScanSummary:
        summary = ScanSummary()
        grouped: dict[str, tuple[ParsedMedia, list[LocalFile]]] = {}
        all_found_paths: list[str] = []

        for folder in folders:
            root = Path(folder)
            if not root.exists() or not root.is_dir():
                summary.errors.append(f"Folder not found: {root}")
                continue
            summary.folders_scanned += 1

            for file_path in root.rglob("*"):
                if not file_path.is_file() or file_path.suffix.lower() not in VIDEO_EXTENSIONS:
                    continue
                summary.files_found += 1
                resolved = str(file_path.resolve())
                all_found_paths.append(resolved)

                parsed = parse_video_filename(file_path)
                try:
                    size_bytes = file_path.stat().st_size
                except OSError:
                    size_bytes = 0

                lf = LocalFile(
                    path=resolved,
                    filename=file_path.name,
                    size_bytes=size_bytes,
                    season=parsed.season,
                    episode=parsed.episode,
                    episode_title=parsed.episode_title,
                )
                probe = MediaItem(
                    title=parsed.title,
                    media_type=parsed.media_type,
                    year=parsed.year,
                )
                key = probe.normalized_key
                if key not in grouped:
                    grouped[key] = (parsed, [])
                grouped[key][1].append(lf)

        for key, (parsed, local_files) in grouped.items():
            existing = self.repo.find_by_normalized_key(key)
            if existing is not None:
                existing_paths = {f.path for f in existing.local_files}
                merged_files = list(existing.local_files)
                for lf in local_files:
                    if lf.path not in existing_paths:
                        merged_files.append(lf)
                existing.local_files = merged_files
                existing.updated_at = utc_now_iso()
                item = existing
                summary.items_updated += 1
            else:
                item = MediaItem(
                    title=parsed.title,
                    media_type=parsed.media_type,
                    year=parsed.year,
                    local_files=local_files,
                )
                summary.items_added += 1

            if fetch_metadata and self.metadata_service is not None:
                if not item.poster_local_path or not item.overview:
                    if self.metadata_service.enrich_item(item):
                        summary.metadata_enriched += 1

            self.repo.upsert_item(item)

        if summary.folders_scanned > 0:
            summary.files_pruned = self.repo.prune_missing_local_files(all_found_paths)

        return summary
