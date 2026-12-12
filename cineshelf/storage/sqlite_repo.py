"""Offline-first SQLite repository for CineShelf."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
from typing import Iterable

from cineshelf.models import LocalFile, MediaItem, MediaType, SyncState, WatchStatus, utc_now_iso


class LibraryRepository:
    """Local SQLite persistence layer, structured for future Supabase sync."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS media_items (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    media_type TEXT NOT NULL,
                    year INTEGER,
                    status TEXT NOT NULL DEFAULT 'unwatched',
                    rating REAL,
                    notes TEXT NOT NULL DEFAULT '',
                    overview TEXT NOT NULL DEFAULT '',
                    genres_json TEXT NOT NULL DEFAULT '[]',
                    poster_url TEXT NOT NULL DEFAULT '',
                    poster_local_path TEXT NOT NULL DEFAULT '',
                    external_ids_json TEXT NOT NULL DEFAULT '{}',
                    normalized_key TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    sync_state TEXT NOT NULL DEFAULT 'local_only'
                );

                CREATE INDEX IF NOT EXISTS idx_media_normalized_key
                    ON media_items(normalized_key);

                CREATE TABLE IF NOT EXISTS local_files (
                    id TEXT PRIMARY KEY,
                    media_id TEXT NOT NULL,
                    path TEXT NOT NULL UNIQUE,
                    filename TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL DEFAULT 0,
                    season INTEGER,
                    episode INTEGER,
                    episode_title TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (media_id) REFERENCES media_items(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    def _row_to_item(self, row: sqlite3.Row, files: list[LocalFile]) -> MediaItem:
        return MediaItem(
            id=row["id"],
            title=row["title"],
            media_type=MediaType(row["media_type"]),
            year=row["year"],
            status=WatchStatus(row["status"]),
            rating=row["rating"],
            notes=row["notes"],
            overview=row["overview"],
            genres=json.loads(row["genres_json"] or "[]"),
            poster_url=row["poster_url"],
            poster_local_path=row["poster_local_path"],
            external_ids=json.loads(row["external_ids_json"] or "{}"),
            local_files=files,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            sync_state=SyncState(row["sync_state"]),
        )

    def _fetch_files_map(self, conn: sqlite3.Connection) -> dict[str, list[LocalFile]]:
        rows = conn.execute(
            "SELECT * FROM local_files ORDER BY COALESCE(season, 0), COALESCE(episode, 0), filename"
        ).fetchall()
        files_map: dict[str, list[LocalFile]] = {}
        for r in rows:
            lf = LocalFile(
                id=r["id"],
                path=r["path"],
                filename=r["filename"],
                size_bytes=r["size_bytes"],
                season=r["season"],
                episode=r["episode"],
                episode_title=r["episode_title"],
            )
            files_map.setdefault(r["media_id"], []).append(lf)
        return files_map

    def list_items(
        self,
        status: WatchStatus | None = None,
        media_type: MediaType | None = None,
        local_only: bool = False,
        search: str = "",
    ) -> list[MediaItem]:
        query = "SELECT * FROM media_items WHERE 1=1"
        params: list[object] = []
        if status is not None:
            query += " AND status = ?"
            params.append(status.value)
        if media_type is not None:
            query += " AND media_type = ?"
            params.append(media_type.value)
        if search.strip():
            query += " AND LOWER(title) LIKE ?"
            params.append(f"%{search.strip().lower()}%")
        query += " ORDER BY updated_at DESC, title ASC"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
            files_map = self._fetch_files_map(conn)

        items = [self._row_to_item(r, files_map.get(r["id"], [])) for r in rows]
        if local_only:
            items = [i for i in items if i.has_local_file]
        return items

    def get_by_id(self, item_id: str) -> MediaItem | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM media_items WHERE id = ?", (item_id,)).fetchone()
            if row is None:
                return None
            files_map = self._fetch_files_map(conn)
            return self._row_to_item(row, files_map.get(item_id, []))

    def find_by_normalized_key(self, normalized_key: str) -> MediaItem | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM media_items WHERE normalized_key = ? LIMIT 1",
                (normalized_key,),
            ).fetchone()
            if row is None:
                return None
            files_map = self._fetch_files_map(conn)
            return self._row_to_item(row, files_map.get(row["id"], []))

    def upsert_item(self, item: MediaItem, replace_local_files: bool = False) -> MediaItem:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO media_items (
                    id, title, media_type, year, status, rating, notes, overview,
                    genres_json, poster_url, poster_local_path, external_ids_json,
                    normalized_key, created_at, updated_at, sync_state
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    media_type = excluded.media_type,
                    year = excluded.year,
                    status = excluded.status,
                    rating = excluded.rating,
                    notes = excluded.notes,
                    overview = excluded.overview,
                    genres_json = excluded.genres_json,
                    poster_url = excluded.poster_url,
                    poster_local_path = excluded.poster_local_path,
                    external_ids_json = excluded.external_ids_json,
                    normalized_key = excluded.normalized_key,
                    updated_at = excluded.updated_at,
                    sync_state = excluded.sync_state
                """,
                (
                    item.id,
                    item.title,
                    item.media_type.value,
                    item.year,
                    item.status.value,
                    item.rating,
                    item.notes,
                    item.overview,
                    json.dumps(item.genres),
                    item.poster_url,
                    item.poster_local_path,
                    json.dumps(item.external_ids),
                    item.normalized_key,
                    item.created_at,
                    item.updated_at,
                    item.sync_state.value,
                ),
            )
            if replace_local_files:
                conn.execute("DELETE FROM local_files WHERE media_id = ?", (item.id,))
            for lf in item.local_files:
                conn.execute(
                    """
                    INSERT INTO local_files (id, media_id, path, filename, size_bytes, season, episode, episode_title)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(path) DO UPDATE SET
                        media_id = excluded.media_id,
                        filename = excluded.filename,
                        size_bytes = excluded.size_bytes,
                        season = excluded.season,
                        episode = excluded.episode,
                        episode_title = excluded.episode_title
                    """,
                    (
                        lf.id,
                        item.id,
                        lf.path,
                        lf.filename,
                        lf.size_bytes,
                        lf.season,
                        lf.episode,
                        lf.episode_title,
                    ),
                )
        return item

    def update_status(
        self,
        item_id: str,
        status: WatchStatus,
        rating: float | None = None,
        notes: str | None = None,
    ) -> MediaItem | None:
        item = self.get_by_id(item_id)
        if item is None:
            return None
        item.status = status
        if rating is not None:
            item.rating = rating
        if notes is not None:
            item.notes = notes
        item.updated_at = utc_now_iso()
        if item.sync_state == SyncState.SYNCED:
            item.sync_state = SyncState.DIRTY
        return self.upsert_item(item)

    def delete_item(self, item_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM media_items WHERE id = ?", (item_id,))

    def clear_all(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM local_files")
            conn.execute("DELETE FROM media_items")

    def prune_missing_local_files(self, existing_paths: Iterable[str]) -> int:
        existing_set = set(existing_paths)
        with self._connect() as conn:
            rows = conn.execute("SELECT id, path FROM local_files").fetchall()
            missing_ids = [r["id"] for r in rows if r["path"] not in existing_set]
            for fid in missing_ids:
                conn.execute("DELETE FROM local_files WHERE id = ?", (fid,))
            return len(missing_ids)

    def get_setting(self, key: str, default: str = "") -> str:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO app_settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )

    def get_assigned_folders(self) -> list[str]:
        raw = self.get_setting("assigned_folders", "[]")
        try:
            data = json.loads(raw)
            return [str(p) for p in data if str(p).strip()]
        except json.JSONDecodeError:
            return []

    def set_assigned_folders(self, folders: list[str]) -> None:
        cleaned = list(dict.fromkeys(str(Path(f)) for f in folders if str(f).strip()))
        self.set_setting("assigned_folders", json.dumps(cleaned))
