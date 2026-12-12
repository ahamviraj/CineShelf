"""Tests for JSON v1 Import/Export (Merge & Replace)."""

from pathlib import Path

from cineshelf.models import LocalFile, MediaItem, MediaType, WatchStatus
from cineshelf.services.import_export import ImportExportService
from cineshelf.storage.sqlite_repo import LibraryRepository


def test_export_and_merge_newer_wins(tmp_path: Path) -> None:
    repo1 = LibraryRepository(tmp_path / "db1.db")
    item1 = MediaItem(
        title="Blade Runner 2049",
        media_type=MediaType.MOVIE,
        year=2017,
        status=WatchStatus.WATCHED,
        rating=9.5,
        updated_at="2026-12-12T10:00:00+00:00",
    )
    repo1.upsert_item(item1)

    export_file = tmp_path / "watchlist.json"
    ImportExportService(repo1).export_json(export_file)
    assert export_file.exists()

    # Target repo has an older version of the same movie WITH a local file
    repo2 = LibraryRepository(tmp_path / "db2.db")
    older = MediaItem(
        id="different-local-id",
        title="Blade Runner 2049",
        media_type=MediaType.MOVIE,
        year=2017,
        status=WatchStatus.UNWATCHED,
        updated_at="2026-12-01T10:00:00+00:00",
        local_files=[LocalFile(path="/films/br2049.mkv", filename="br2049.mkv")],
    )
    repo2.upsert_item(older)

    summary = ImportExportService(repo2).import_json(export_file, mode="merge")
    assert summary.updated == 1

    merged = repo2.list_items()[0]
    assert merged.status == WatchStatus.WATCHED
    assert merged.rating == 9.5
    assert merged.has_local_file is True


def test_import_replace_mode(tmp_path: Path) -> None:
    repo = LibraryRepository(tmp_path / "db.db")
    repo.upsert_item(MediaItem(title="Old Movie", year=2000))

    src = tmp_path / "in.json"
    src.write_text(
        '{"schema_version": 1, "items": [{"title": "New Movie", "media_type": "movie", "year": 2025, "status": "plan_to_watch"}]}',
        encoding="utf-8",
    )
    summary = ImportExportService(repo).import_json(src, mode="replace")
    assert summary.added == 1
    items = repo.list_items()
    assert len(items) == 1
    assert items[0].title == "New Movie"
    assert items[0].status == WatchStatus.PLAN_TO_WATCH
