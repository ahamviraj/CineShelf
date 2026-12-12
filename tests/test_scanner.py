"""Tests for ScannerService and filename parsing."""

from pathlib import Path

from cineshelf.models import MediaType
from cineshelf.services.scanner import ScannerService, parse_video_filename
from cineshelf.storage.sqlite_repo import LibraryRepository


def test_parse_movie_filename() -> None:
    parsed = parse_video_filename("Inception.2010.1080p.BluRay.mkv")
    assert parsed.media_type == MediaType.MOVIE
    assert parsed.title == "Inception"
    assert parsed.year == 2010
    assert parsed.season is None
    assert parsed.episode is None


def test_parse_series_filename() -> None:
    parsed = parse_video_filename("Breaking.Bad.S02E05.720p.mp4")
    assert parsed.media_type == MediaType.SERIES
    assert parsed.title == "Breaking Bad"
    assert parsed.season == 2
    assert parsed.episode == 5


def test_scan_folders_groups_series_and_ignores_non_video(tmp_path: Path) -> None:
    media_dir = tmp_path / "media"
    show_dir = media_dir / "Dark"
    show_dir.mkdir(parents=True)

    (media_dir / "Interstellar (2014).mkv").write_bytes(b"fake")
    (media_dir / "notes.txt").write_text("ignore me", encoding="utf-8")
    (show_dir / "Dark.S01E01.mp4").write_bytes(b"ep1")
    (show_dir / "Dark.S01E02.mp4").write_bytes(b"ep2")

    repo = LibraryRepository(tmp_path / "test.db")
    scanner = ScannerService(repo=repo, metadata_service=None)
    summary = scanner.scan_folders([media_dir], fetch_metadata=False)

    assert summary.folders_scanned == 1
    assert summary.files_found == 3
    assert summary.items_added == 2

    items = repo.list_items()
    assert len(items) == 2
    by_type = {i.media_type: i for i in items}
    assert by_type[MediaType.MOVIE].title == "Interstellar"
    assert by_type[MediaType.SERIES].title == "Dark"
    assert len(by_type[MediaType.SERIES].local_files) == 2
