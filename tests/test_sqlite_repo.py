"""Tests for SQLite LibraryRepository."""

from pathlib import Path

from cineshelf.models import LocalFile, MediaItem, MediaType, SyncState, WatchStatus
from cineshelf.storage.sqlite_repo import LibraryRepository


def test_crud_and_filtering(tmp_path: Path) -> None:
    repo = LibraryRepository(tmp_path / "cineshelf.db")

    m1 = MediaItem(
        title="Dune",
        media_type=MediaType.MOVIE,
        year=2021,
        status=WatchStatus.WATCHED,
        rating=9.0,
        local_files=[LocalFile(path="/movies/Dune.2021.mkv", filename="Dune.2021.mkv")],
    )
    m2 = MediaItem(
        title="Severance",
        media_type=MediaType.SERIES,
        year=2022,
        status=WatchStatus.PLAN_TO_WATCH,
    )
    repo.upsert_item(m1)
    repo.upsert_item(m2)

    assert len(repo.list_items()) == 2
    assert len(repo.list_items(status=WatchStatus.WATCHED)) == 1
    assert len(repo.list_items(local_only=True)) == 1
    assert len(repo.list_items(search="sev")) == 1

    m1.sync_state = SyncState.SYNCED
    repo.upsert_item(m1)
    updated = repo.update_status(m1.id, WatchStatus.UNWATCHED, rating=8.5, notes="Rewatch")
    assert updated is not None
    assert updated.status == WatchStatus.UNWATCHED
    assert updated.sync_state == SyncState.DIRTY
    assert updated.notes == "Rewatch"


def test_assigned_folders_settings(tmp_path: Path) -> None:
    repo = LibraryRepository(tmp_path / "cineshelf.db")
    repo.set_assigned_folders([str(tmp_path / "A"), str(tmp_path / "B"), str(tmp_path / "A")])
    folders = repo.get_assigned_folders()
    assert len(folders) == 2
