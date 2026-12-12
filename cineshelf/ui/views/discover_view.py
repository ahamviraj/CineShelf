"""Discover view: online search via no-key scrapers to add titles to watchlist."""

from __future__ import annotations

from typing import Callable
import flet as ft

from cineshelf.models import MediaItem, WatchStatus
from cineshelf.services.metadata import MetadataResult, MetadataService
from cineshelf.storage.sqlite_repo import LibraryRepository
from cineshelf.theme import CinePalette


class DiscoverView(ft.Container):
    def __init__(
        self,
        repo: LibraryRepository,
        metadata_service: MetadataService,
        palette: CinePalette,
        on_added: Callable[[], None],
    ) -> None:
        super().__init__(expand=True, padding=16)
        self.repo = repo
        self.metadata_service = metadata_service
        self.palette = palette
        self.on_added = on_added

        self.query_field = ft.TextField(
            hint_text="Search movies or TV shows online (TVMaze + IMDb)...",
            prefix_icon=ft.Icons.PUBLIC,
            border_radius=10,
            border_color=palette.border_subtle,
            focused_border_color=palette.accent_crimson,
            bgcolor=palette.surface,
            expand=True,
            on_submit=lambda _: self._run_search(),
        )
        self.status_text = ft.Text(
            "Search any movie or series to add it to your Plan to Watch or Watched list.",
            size=12,
            color=palette.text_muted,
        )
        self.results_list = ft.ListView(expand=True, spacing=10)

        self.content = ft.Column(
            expand=True,
            spacing=12,
            controls=[
                ft.Row(
                    spacing=10,
                    controls=[
                        self.query_field,
                        ft.ElevatedButton(
                            content="Search",
                            icon=ft.Icons.SEARCH,
                            bgcolor=palette.accent_crimson,
                            color="#FFFFFF",
                            on_click=lambda _: self._run_search(),
                        ),
                    ],
                ),
                self.status_text,
                self.results_list,
            ],
        )

    def _run_search(self) -> None:
        query = (self.query_field.value or "").strip()
        if not query:
            return
        self.status_text.value = f"Searching for '{query}'..."
        self.results_list.controls.clear()
        if self.page:
            self.update()

        results = self.metadata_service.search(query, limit=12)
        if not results:
            self.status_text.value = "No results found (or you are currently offline)."
        else:
            self.status_text.value = f"Found {len(results)} results for '{query}'."
            self.results_list.controls = [self._build_result_row(r) for r in results]
        if self.page:
            self.update()

    def _add_result(self, result: MetadataResult, status: WatchStatus) -> None:
        probe = MediaItem(
            title=result.title,
            media_type=result.media_type,
            year=result.year,
            status=status,
            overview=result.overview,
            genres=result.genres,
            poster_url=result.poster_url,
            external_ids=result.external_ids,
        )
        existing = self.repo.find_by_normalized_key(probe.normalized_key)
        if existing is not None:
            existing.status = status
            if not existing.overview and result.overview:
                existing.overview = result.overview
            if not existing.poster_url and result.poster_url:
                existing.poster_url = result.poster_url
            probe = existing

        if probe.poster_url and not probe.poster_local_path:
            probe.poster_local_path = self.metadata_service.poster_cache.get_or_download(probe.poster_url)

        self.repo.upsert_item(probe)
        self.on_added()
        if self.page:
            self.page.snack_bar = ft.SnackBar(
                ft.Text(f"Saved '{probe.title}' as {status.label}.")
            )
            self.page.snack_bar.open = True
            self.page.update()

    def _build_result_row(self, r: MetadataResult) -> ft.Control:
        poster = (
            ft.Image(src=r.poster_url, width=58, height=84, fit="cover", border_radius=6)
            if r.poster_url
            else ft.Container(
                width=58,
                height=84,
                bgcolor=self.palette.card_elevated,
                border_radius=6,
                alignment=ft.Alignment(0, 0),
                content=ft.Icon(ft.Icons.MOVIE_OUTLINED, color=self.palette.text_muted),
            )
        )
        meta = f"{r.media_type.label}" + (f" · {r.year}" if r.year else "")
        if r.genres:
            meta += " · " + ", ".join(r.genres[:3])

        return ft.Container(
            bgcolor=self.palette.surface,
            border_radius=10,
            border=ft.border.all(1, self.palette.border_subtle),
            padding=10,
            content=ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    poster,
                    ft.Expanded(
                        child=ft.Column(
                            spacing=4,
                            controls=[
                                ft.Text(
                                    r.title,
                                    size=15,
                                    weight=ft.FontWeight.W_600,
                                    color=self.palette.text_primary,
                                ),
                                ft.Text(meta, size=12, color=self.palette.text_muted),
                                ft.Text(
                                    r.overview or "Click to add to your watchlist.",
                                    size=12,
                                    color=self.palette.text_muted,
                                    max_lines=2,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                            ],
                        )
                    ),
                    ft.Column(
                        spacing=6,
                        controls=[
                            ft.ElevatedButton(
                                content="Plan to Watch",
                                bgcolor=self.palette.accent_crimson,
                                color="#FFFFFF",
                                on_click=lambda _, res=r: self._add_result(
                                    res, WatchStatus.PLAN_TO_WATCH
                                ),
                            ),
                            ft.OutlinedButton(
                                content="Mark Watched",
                                on_click=lambda _, res=r: self._add_result(
                                    res, WatchStatus.WATCHED
                                ),
                            ),
                        ],
                    ),
                ],
            ),
        )
