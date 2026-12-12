"""Library view: scanned local media grid, filters, and quick scan trigger."""

from __future__ import annotations

from typing import Callable
import flet as ft

from cineshelf.models import MediaItem, MediaType, WatchStatus
from cineshelf.storage.sqlite_repo import LibraryRepository
from cineshelf.theme import CinePalette
from cineshelf.ui.components import build_media_card


class LibraryView(ft.Container):
    def __init__(
        self,
        repo: LibraryRepository,
        palette: CinePalette,
        on_open_item: Callable[[MediaItem], None],
        on_scan_requested: Callable[[], None],
    ) -> None:
        super().__init__(expand=True, padding=16)
        self.repo = repo
        self.palette = palette
        self.on_open_item = on_open_item
        self.on_scan_requested = on_scan_requested

        self.search_query = ""
        self.filter_key = "all"

        self.search_field = ft.TextField(
            hint_text="Search your CineShelf library...",
            prefix_icon=ft.Icons.SEARCH,
            border_radius=10,
            border_color=palette.border_subtle,
            focused_border_color=palette.accent_crimson,
            bgcolor=palette.surface,
            expand=True,
            on_change=self._on_search_change,
        )

        self.filter_row = ft.Row(wrap=True, spacing=8)
        self.grid = ft.GridView(
            expand=True,
            runs_count=5,
            max_extent=200,
            child_aspect_ratio=0.60,
            spacing=14,
            run_spacing=14,
        )
        self.empty_state = ft.Container(
            expand=True,
            alignment=ft.Alignment(0, 0),
            visible=False,
            content=ft.Column(
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=10,
                controls=[
                    ft.Icon(ft.Icons.VIDEO_LIBRARY_OUTLINED, size=54, color=palette.text_muted),
                    ft.Text(
                        "No movies or shows in your library yet",
                        size=16,
                        weight=ft.FontWeight.W_600,
                        color=palette.text_primary,
                    ),
                    ft.Text(
                        "Assign a local folder in Settings or search in Discover.",
                        size=13,
                        color=palette.text_muted,
                    ),
                ],
            ),
        )

        self.content = ft.Column(
            expand=True,
            spacing=14,
            controls=[
                ft.Row(
                    spacing=10,
                    controls=[
                        self.search_field,
                        ft.ElevatedButton(
                            content="Scan Folder",
                            icon=ft.Icons.REFRESH,
                            bgcolor=palette.accent_crimson,
                            color="#FFFFFF",
                            on_click=lambda _: self.on_scan_requested(),
                        ),
                    ],
                ),
                self.filter_row,
                ft.Stack(expand=True, controls=[self.grid, self.empty_state]),
            ],
        )
        self._build_filters()
        self.refresh()

    def _build_filters(self) -> None:
        options = [
            ("all", "All"),
            ("local", "Local Available"),
            ("movie", "Movies"),
            ("series", "TV Shows"),
            ("watched", "Watched"),
            ("plan", "Plan to Watch"),
        ]
        self.filter_row.controls = [
            ft.Chip(
                label=ft.Text(label, size=12),
                selected=self.filter_key == key,
                selected_color=self.palette.accent_crimson,
                on_select=lambda _, k=key: self._set_filter(k),
            )
            for key, label in options
        ]

    def _set_filter(self, key: str) -> None:
        self.filter_key = key
        self._build_filters()
        self.refresh()
        if self.page:
            self.update()

    def _on_search_change(self, e: ft.ControlEvent) -> None:
        self.search_query = str(e.control.value or "")
        self.refresh()
        if self.page:
            self.update()

    def refresh(self) -> None:
        media_type = None
        status = None
        local_only = False
        if self.filter_key == "local":
            local_only = True
        elif self.filter_key == "movie":
            media_type = MediaType.MOVIE
        elif self.filter_key == "series":
            media_type = MediaType.SERIES
        elif self.filter_key == "watched":
            status = WatchStatus.WATCHED
        elif self.filter_key == "plan":
            status = WatchStatus.PLAN_TO_WATCH

        items = self.repo.list_items(
            status=status,
            media_type=media_type,
            local_only=local_only,
            search=self.search_query,
        )
        self.grid.controls = [
            build_media_card(item, self.palette, self.on_open_item) for item in items
        ]
        self.empty_state.visible = len(items) == 0
        self.grid.visible = len(items) > 0
