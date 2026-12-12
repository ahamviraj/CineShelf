"""Main CineShelf Flet application shell."""

from __future__ import annotations

from pathlib import Path
import flet as ft

from cineshelf.models import MediaItem
from cineshelf.services.import_export import ImportExportService
from cineshelf.services.metadata import MetadataService, PosterCache
from cineshelf.services.scanner import ScannerService
from cineshelf.storage.sqlite_repo import LibraryRepository
from cineshelf.theme import CRIMSON_LIGHT, MIDNIGHT_CRIMSON, CinePalette, build_flet_theme
from cineshelf.ui.views.detail_sheet import open_detail_dialog
from cineshelf.ui.views.discover_view import DiscoverView
from cineshelf.ui.views.library_view import LibraryView
from cineshelf.ui.views.settings_view import SettingsView
from cineshelf.ui.views.watchlist_view import WatchlistView


def default_data_dir() -> Path:
    data_dir = Path.home() / ".cineshelf"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


class CineShelfApp:
    """Coordinates services, views, responsive navigation, and theme state."""

    def __init__(self, page: ft.Page, data_dir: Path | None = None) -> None:
        self.page = page
        self.data_dir = data_dir or default_data_dir()
        self.repo = LibraryRepository(self.data_dir / "cineshelf.db")
        self.poster_cache = PosterCache(self.data_dir / "posters")
        self.metadata_service = MetadataService(poster_cache=self.poster_cache)
        self.scanner = ScannerService(repo=self.repo, metadata_service=self.metadata_service)
        self.import_export = ImportExportService(repo=self.repo)

        self.is_dark = self.repo.get_setting("theme_mode", "dark") != "light"
        self.active_index = 0

        self.page.title = "CineShelf"
        self.page.padding = 0
        self._apply_theme()
        self._build_ui()
        self.page.on_resize = lambda _: self._update_responsive_nav()

    @property
    def palette(self) -> CinePalette:
        return MIDNIGHT_CRIMSON if self.is_dark else CRIMSON_LIGHT

    def _apply_theme(self) -> None:
        self.page.theme_mode = ft.ThemeMode.DARK if self.is_dark else ft.ThemeMode.LIGHT
        self.page.theme = build_flet_theme(self.palette)
        self.page.bgcolor = self.palette.bg_primary

    def _build_ui(self) -> None:
        p = self.palette
        self.library_view = LibraryView(
            repo=self.repo,
            palette=p,
            on_open_item=self._open_item,
            on_scan_requested=self._run_scan,
        )
        self.discover_view = DiscoverView(
            repo=self.repo,
            metadata_service=self.metadata_service,
            palette=p,
            on_added=self._refresh_all,
        )
        self.watchlist_view = WatchlistView(
            repo=self.repo,
            palette=p,
            on_open_item=self._open_item,
        )
        self.settings_view = SettingsView(
            repo=self.repo,
            import_export=self.import_export,
            palette=p,
            on_scan_requested=self._run_scan,
            on_data_changed=self._refresh_all,
            on_toggle_theme=self._toggle_theme,
            is_dark=self.is_dark,
        )
        self.settings_view.attach_pickers(self.page)

        self.views = [
            self.library_view,
            self.discover_view,
            self.watchlist_view,
            self.settings_view,
        ]

        self.content_holder = ft.Container(
            expand=True,
            bgcolor=p.bg_primary,
            content=self.views[self.active_index],
        )

        self.rail = ft.NavigationRail(
            selected_index=self.active_index,
            label_type=ft.NavigationRailLabelType.ALL,
            min_width=82,
            bgcolor=p.surface,
            indicator_color=p.accent_crimson,
            leading=ft.Container(
                padding=ft.padding.symmetric(vertical=14),
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4,
                    controls=[
                        ft.Image(src="icon.png", width=40, height=40, border_radius=10),
                        ft.Text("CineShelf", size=11, weight=ft.FontWeight.BOLD, color=p.text_primary),
                    ],
                ),
            ),
            destinations=[
                ft.NavigationRailDestination(
                    icon=ft.Icons.VIDEO_LIBRARY_OUTLINED,
                    selected_icon=ft.Icons.VIDEO_LIBRARY,
                    label="Library",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.EXPLORE_OUTLINED,
                    selected_icon=ft.Icons.EXPLORE,
                    label="Discover",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.BOOKMARK_OUTLINE,
                    selected_icon=ft.Icons.BOOKMARK,
                    label="Watchlist",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.SETTINGS_OUTLINED,
                    selected_icon=ft.Icons.SETTINGS,
                    label="Settings",
                ),
            ],
            on_change=lambda e: self._switch_tab(int(e.control.selected_index)),
        )

        self.bottom_nav = ft.NavigationBar(
            selected_index=self.active_index,
            bgcolor=p.surface,
            indicator_color=p.accent_crimson,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.VIDEO_LIBRARY_OUTLINED, label="Library"),
                ft.NavigationBarDestination(icon=ft.Icons.EXPLORE_OUTLINED, label="Discover"),
                ft.NavigationBarDestination(icon=ft.Icons.BOOKMARK_OUTLINE, label="Watchlist"),
                ft.NavigationBarDestination(icon=ft.Icons.SETTINGS_OUTLINED, label="Settings"),
            ],
            on_change=lambda e: self._switch_tab(int(e.control.selected_index)),
        )

        self.page.controls.clear()
        self.page.add(
            ft.Row(
                expand=True,
                spacing=0,
                controls=[
                    self.rail,
                    ft.VerticalDivider(width=1, color=p.border_subtle),
                    self.content_holder,
                ],
            )
        )
        self._update_responsive_nav()

    def _update_responsive_nav(self) -> None:
        width = self.page.width or 1000
        is_mobile = width < 720
        self.rail.visible = not is_mobile
        self.page.navigation_bar = self.bottom_nav if is_mobile else None
        self.page.update()

    def _switch_tab(self, index: int) -> None:
        self.active_index = index
        self.rail.selected_index = index
        self.bottom_nav.selected_index = index
        self.content_holder.content = self.views[index]
        self._refresh_all()
        self.page.update()

    def _open_item(self, item: MediaItem) -> None:
        open_detail_dialog(
            page=self.page,
            item=item,
            repo=self.repo,
            palette=self.palette,
            on_changed=self._refresh_all,
        )

    def _run_scan(self) -> None:
        folders = self.repo.get_assigned_folders()
        if not folders:
            self._show_toast("Assign at least one local folder in Settings first.")
            return
        self._show_toast("Scanning assigned folders...")
        summary = self.scanner.scan_folders(folders, fetch_metadata=True)
        self._refresh_all()
        self._show_toast(
            f"Scan complete: {summary.files_found} files, "
            f"+{summary.items_added} added, {summary.items_updated} updated."
        )

    def _refresh_all(self) -> None:
        self.library_view.refresh()
        self.watchlist_view.refresh()
        self.settings_view.refresh_folders()
        self.page.update()

    def _toggle_theme(self) -> None:
        self.is_dark = not self.is_dark
        self.repo.set_setting("theme_mode", "dark" if self.is_dark else "light")
        self._apply_theme()
        self._build_ui()

    def _show_toast(self, message: str) -> None:
        self.page.snack_bar = ft.SnackBar(ft.Text(message))
        self.page.snack_bar.open = True
        self.page.update()


def app_main(page: ft.Page) -> None:
    CineShelfApp(page)
