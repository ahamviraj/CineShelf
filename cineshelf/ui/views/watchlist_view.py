"""Watchlist view: filterable tabs for All, Watched, Unwatched, and Plan to Watch."""

from __future__ import annotations

from typing import Callable
import flet as ft

from cineshelf.models import MediaItem, WatchStatus
from cineshelf.storage.sqlite_repo import LibraryRepository
from cineshelf.theme import CinePalette
from cineshelf.ui.components import build_media_card


class WatchlistView(ft.Container):
    def __init__(
        self,
        repo: LibraryRepository,
        palette: CinePalette,
        on_open_item: Callable[[MediaItem], None],
    ) -> None:
        super().__init__(expand=True, padding=16)
        self.repo = repo
        self.palette = palette
        self.on_open_item = on_open_item
        self.active_status: WatchStatus | None = None

        self.tabs_row = ft.Row(wrap=True, spacing=8)
        self.grid = ft.GridView(
            expand=True,
            runs_count=5,
            max_extent=200,
            child_aspect_ratio=0.60,
            spacing=14,
            run_spacing=14,
        )
        self.empty_label = ft.Container(
            expand=True,
            alignment=ft.Alignment(0, 0),
            visible=False,
            content=ft.Text(
                "No items in this watchlist category yet.",
                size=14,
                color=self.palette.text_muted,
            ),
        )
        self.content = ft.Column(
            expand=True,
            spacing=14,
            controls=[
                self.tabs_row,
                ft.Stack(expand=True, controls=[self.grid, self.empty_label]),
            ],
        )
        self.refresh()

    def _select_status(self, status: WatchStatus | None) -> None:
        self.active_status = status
        self.refresh()
        if self.page:
            self.update()

    def refresh(self) -> None:
        all_items = self.repo.list_items()
        counts = {
            None: len(all_items),
            WatchStatus.WATCHED: sum(1 for i in all_items if i.status == WatchStatus.WATCHED),
            WatchStatus.UNWATCHED: sum(1 for i in all_items if i.status == WatchStatus.UNWATCHED),
            WatchStatus.PLAN_TO_WATCH: sum(
                1 for i in all_items if i.status == WatchStatus.PLAN_TO_WATCH
            ),
        }
        tab_defs: list[tuple[WatchStatus | None, str]] = [
            (None, f"All ({counts[None]})"),
            (WatchStatus.WATCHED, f"Watched ({counts[WatchStatus.WATCHED]})"),
            (WatchStatus.UNWATCHED, f"Unwatched ({counts[WatchStatus.UNWATCHED]})"),
            (WatchStatus.PLAN_TO_WATCH, f"Plan to Watch ({counts[WatchStatus.PLAN_TO_WATCH]})"),
        ]
        self.tabs_row.controls = [
            ft.ElevatedButton(
                content=label,
                bgcolor=(
                    self.palette.accent_crimson
                    if self.active_status == st
                    else self.palette.surface
                ),
                color="#FFFFFF" if self.active_status == st else self.palette.text_primary,
                on_click=lambda _, s=st: self._select_status(s),
            )
            for st, label in tab_defs
        ]

        filtered = (
            all_items
            if self.active_status is None
            else [i for i in all_items if i.status == self.active_status]
        )
        self.grid.controls = [
            build_media_card(item, self.palette, self.on_open_item) for item in filtered
        ]
        self.empty_label.visible = len(filtered) == 0
        self.grid.visible = len(filtered) > 0
