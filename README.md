<p align="center">
  <img src="./assets/banner.png" alt="CineShelf Banner" width="100%" />
</p>

# CineShelf

**CineShelf** is an offline-first, cross-platform movie and TV watchlist catalogue built with **Flet** (Flutter + Python).

- **Universal Python Runner**: `python main.py`
- **Windows Installer**: `.exe` setup via `flet build windows` + Inno Setup
- **Android App**: `.apk` via `flet build apk`

## Planned Features
- Recursive local folder scanning with smart filename parsing (`guessit`)
- Zero-config, no-key public metadata scrapers (TVMaze + IMDb public endpoints) with local SQLite & poster caching
- Watchlist tracking: **Watched**, **Unwatched**, and **Plan to Watch** with ratings and notes
- Portable **JSON v1** Export & Import (Merge / Replace)
- **Midnight & Crimson** theme with Layered Glassmorphic Play-Shelf branding
- Designed for future **Supabase** cloud sync and embedded video playback

## Brand Assets & UI Inspiration
- Brand guidelines & assets: [`assets/`](./assets/) (`logo.svg`, `wordmark.svg`, `banner.svg`, `icon.png`, `icon.ico`, `icon_adaptive_fg.png`, `icon_adaptive_bg.png`, `splash.png`)
- Desktop & Mobile UI inspiration: [`inspiration/`](./inspiration/) (`desktop-library.jpg`, `desktop-detail.jpg`, `mobile-library.jpg`, `mobile-discover.jpg`)

See [PLAN.md](./PLAN.md) for the full architecture and roadmap.
