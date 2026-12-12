# CineShelf — Project Plan

> **Offline-First Movie & TV Watchlist Catalogue**
> Universal Python Runner · Windows Installer · Android APK

## 1. Overview & Vision
**CineShelf** is a local-first, offline-capable movie and TV series catalogue & watchlist app. It scans user-assigned local folders for available movies and shows, enriches them with **no-key public metadata scrapers** when online, caches everything locally in SQLite, and lets users track `Watched`, `Unwatched`, and `Plan to Watch` titles—including searching and adding titles not yet in local storage.

### Core Requirements
- **Cross-Platform from One Codebase**:
  - Universal Python runner (`python main.py`)
  - Windows Installer (`CineShelf-Setup.exe`)
  - Android App (`CineShelf.apk`)
- **Local Folder Scanning**: Recursive scan of assigned folders with smart filename parsing (`guessit`) and local availability badges.
- **No-Key Metadata Scrapers**: Zero API key setup using TVMaze API + IMDb public suggestion/metadata endpoints, with full local SQLite + poster disk caching for offline use.
- **Portable JSON Import / Export**: Rich JSON v1 schema with `updated_at` timestamps supporting both **Merge** and **Replace** import modes.
- **Future-Ready**: Clean `LibraryRepository` abstraction ready for **Supabase** cloud sync, and `MediaPlayerService` ready for an embedded video player.

---

## 2. Brand Identity & Visual System

- **Name**: `CineShelf`
- **Color Theme ("Midnight & Crimson")**:
  - Background (Pitch Charcoal): `#0F0F13`
  - Surface (Dark Surface): `#1B1B22`
  - Elevated Card: `#24242E`
  - Primary Accent (Crimson): `#E50914`
  - Primary Text (Crisp White): `#F5F5F7`
  - Muted Text (Slate): `#9CA3AF`
  - Status Colors: Watched `#22C55E` · Unwatched `#64748B` · Plan to Watch `#F59E0B`
- **Brand Assets ("Layered Glassmorphic Play-Shelf")**:
  - Stacked translucent slate tiles with a crimson bookmark/play accent (`assets/icon.svg`, `icon.png`, `icon_adaptive_fg.png`, `splash.png`, `icon.ico`, `banner.svg`).

---

## 3. System Architecture

```mermaid
flowchart TD
    UI["Flet UI Layer (Material 3)<br/>Library · Discover · Watchlist · Detail · Settings"]
    Scanner["ScannerService<br/>(Recursive + guessit)"]
    Meta["MetadataService<br/>(TVMaze + IMDb Suggest + PosterCache)"]
    Player["MediaPlayerService<br/>(External Player now · Embedded later)"]
    JSON["ImportExportService<br/>(JSON v1 Merge / Replace)"]
    Repo["LibraryRepository (SQLite Offline Store)"]
    Supabase["Future: SupabaseSyncAdapter"]

    UI --> Scanner
    UI --> Meta
    UI --> Player
    UI --> JSON
    Scanner --> Repo
    Meta --> Repo
    JSON --> Repo
    Repo -.-> Supabase
```

### Directory Structure
```text
CineShelf/
├── main.py                        # Universal entry point
├── pyproject.toml                 # Dependencies & Flet build config (Windows/Android)
├── PLAN.md                        # This project plan
├── README.md                      # Project documentation
├── assets/                        # Layered Glassmorphic Play-Shelf icons & splash
├── cineshelf/
│   ├── __init__.py
│   ├── theme.py                   # Midnight & Crimson Material 3 theme
│   ├── models.py                  # MediaItem, LocalFile, WatchStatus, ExportPayload
│   ├── storage/
│   │   └── sqlite_repo.py         # Offline-first SQLite repository
│   ├── services/
│   │   ├── scanner.py             # Recursive folder scanner + guessit parser
│   │   ├── metadata.py            # No-key scrapers (TVMaze, IMDb Suggest) + PosterCache
│   │   ├── import_export.py       # JSON v1 export & Merge/Replace import
│   │   └── player.py              # External OS player launcher
│   └── ui/
│       ├── app.py                 # Navigation shell & state wiring
│       └── views/
│           ├── library_view.py    # Local scanned media grid
│           ├── discover_view.py   # Online search & add to Plan to Watch
│           ├── watchlist_view.py  # Watched / Unwatched / Plan to Watch tabs
│           ├── detail_sheet.py    # Details, rating, notes, external player launch
│           └── settings_view.py   # Folder picker, JSON I/O, theme, Supabase placeholder
├── packaging/
│   └── windows/
│       └── cineshelf.iss          # Inno Setup Windows installer script
└── tests/                         # Pytest suite
```

---

## 4. Implementation Phases

1. **Phase 1 — Foundation & Assets**: Initialize `pyproject.toml`, `theme.py`, `models.py`, SQLite repository, and Layered Glassmorphic Play-Shelf brand assets.
2. **Phase 2 — Core Services**: Implement `ScannerService` (`guessit`), `MetadataService` (TVMaze + IMDb Suggest + `PosterCache`), `ImportExportService` (JSON v1), and `MediaPlayerService`.
3. **Phase 3 — Flet UI**: Build responsive Material 3 views for Library, Discover, Watchlist, Detail Sheet, and Settings.
4. **Phase 4 — Verification & Packaging**: Write `pytest` unit tests, build & verify Windows installer (`flet build windows` + Inno Setup) and Android APK (`flet build apk`).
5. **Phase 5 — Future Extensions**: Add `SupabaseSyncAdapter` for cloud sync and an embedded Flet video player.
