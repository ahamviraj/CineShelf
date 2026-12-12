"""Core domain models for CineShelf."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
import uuid


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class WatchStatus(str, Enum):
    UNWATCHED = "unwatched"
    WATCHED = "watched"
    PLAN_TO_WATCH = "plan_to_watch"

    @property
    def label(self) -> str:
        return {
            WatchStatus.UNWATCHED: "Unwatched",
            WatchStatus.WATCHED: "Watched",
            WatchStatus.PLAN_TO_WATCH: "Plan to Watch",
        }[self]


class MediaType(str, Enum):
    MOVIE = "movie"
    SERIES = "series"

    @property
    def label(self) -> str:
        return "Movie" if self == MediaType.MOVIE else "TV Series"


class SyncState(str, Enum):
    LOCAL_ONLY = "local_only"
    DIRTY = "dirty"
    SYNCED = "synced"


@dataclass
class LocalFile:
    """Represents a video file discovered in an assigned local folder."""

    path: str
    filename: str
    size_bytes: int = 0
    season: int | None = None
    episode: int | None = None
    episode_title: str = ""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "path": self.path,
            "filename": self.filename,
            "size_bytes": self.size_bytes,
            "season": self.season,
            "episode": self.episode,
            "episode_title": self.episode_title,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LocalFile:
        return cls(
            id=str(data.get("id") or uuid.uuid4()),
            path=str(data["path"]),
            filename=str(data.get("filename") or ""),
            size_bytes=int(data.get("size_bytes") or 0),
            season=data.get("season"),
            episode=data.get("episode"),
            episode_title=str(data.get("episode_title") or ""),
        )


@dataclass
class MediaItem:
    """Represents a movie or TV series in the CineShelf catalogue."""

    title: str
    media_type: MediaType = MediaType.MOVIE
    year: int | None = None
    status: WatchStatus = WatchStatus.UNWATCHED
    rating: float | None = None
    notes: str = ""
    overview: str = ""
    genres: list[str] = field(default_factory=list)
    poster_url: str = ""
    poster_local_path: str = ""
    external_ids: dict[str, str] = field(default_factory=dict)
    local_files: list[LocalFile] = field(default_factory=list)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    sync_state: SyncState = SyncState.LOCAL_ONLY

    @property
    def has_local_file(self) -> bool:
        return len(self.local_files) > 0

    @property
    def normalized_key(self) -> str:
        """Deterministic key for matching across scans and JSON imports."""
        clean = "".join(ch.lower() for ch in self.title if ch.isalnum() or ch.isspace()).strip()
        year_part = str(self.year) if self.year else ""
        return f"{self.media_type.value}:{clean}:{year_part}"

    def to_export_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "media_type": self.media_type.value,
            "year": self.year,
            "status": self.status.value,
            "rating": self.rating,
            "notes": self.notes,
            "overview": self.overview,
            "genres": list(self.genres),
            "poster_url": self.poster_url,
            "external_ids": dict(self.external_ids),
            "local_file_hints": [lf.filename for lf in self.local_files],
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_export_dict(cls, data: dict[str, Any]) -> MediaItem:
        raw_type = str(data.get("media_type") or "movie").lower()
        media_type = MediaType.SERIES if raw_type in ("series", "tv", "show") else MediaType.MOVIE
        raw_status = str(data.get("status") or "unwatched").lower()
        try:
            status = WatchStatus(raw_status)
        except ValueError:
            status = WatchStatus.UNWATCHED

        return cls(
            id=str(data.get("id") or uuid.uuid4()),
            title=str(data["title"]).strip(),
            media_type=media_type,
            year=int(data["year"]) if data.get("year") is not None else None,
            status=status,
            rating=float(data["rating"]) if data.get("rating") is not None else None,
            notes=str(data.get("notes") or ""),
            overview=str(data.get("overview") or ""),
            genres=[str(g) for g in (data.get("genres") or [])],
            poster_url=str(data.get("poster_url") or ""),
            external_ids={str(k): str(v) for k, v in (data.get("external_ids") or {}).items()},
            created_at=str(data.get("created_at") or utc_now_iso()),
            updated_at=str(data.get("updated_at") or utc_now_iso()),
        )
