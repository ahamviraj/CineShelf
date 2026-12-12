"""Reusable Midnight & Crimson UI components for CineShelf."""

from __future__ import annotations

from pathlib import Path
from typing import Callable
import flet as ft

from cineshelf.models import MediaItem, WatchStatus
from cineshelf.theme import CinePalette


def status_color(status: WatchStatus, palette: CinePalette) -> str:
    return {
        WatchStatus.WATCHED: palette.status_watched,
        WatchStatus.UNWATCHED: palette.status_unwatched,
        WatchStatus.PLAN_TO_WATCH: palette.status_plan,
    }[status]


def build_poster_widget(
    item: MediaItem,
    palette: CinePalette,
    width: float = 160,
    height: float = 230,
) -> ft.Control:
    """Render cached local poster, remote poster URL, or a styled placeholder."""
    src = ""
    if item.poster_local_path and Path(item.poster_local_path).exists():
        src = item.poster_local_path
    elif item.poster_url:
        src = item.poster_url

    if src:
        return ft.Image(
            src=src,
            width=width,
            height=height,
            fit="cover",
            border_radius=ft.border_radius.all(10),
        )

    return ft.Container(
        width=width,
        height=height,
        bgcolor=palette.card_elevated,
        border_radius=10,
        border=ft.border.all(1, palette.border_subtle),
        alignment=ft.Alignment(0, 0),
        padding=12,
        content=ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
            controls=[
                ft.Icon(ft.Icons.MOVIE_OUTLINED, size=36, color=palette.accent_crimson),
                ft.Text(
                    item.title,
                    size=12,
                    weight=ft.FontWeight.W_600,
                    color=palette.text_primary,
                    text_align=ft.TextAlign.CENTER,
                    max_lines=3,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
        ),
    )


def build_media_card(
    item: MediaItem,
    palette: CinePalette,
    on_click: Callable[[MediaItem], None],
) -> ft.Control:
    """Poster card with status pill and local availability badge."""
    badge_color = status_color(item.status, palette)

    badges: list[ft.Control] = [
        ft.Container(
            bgcolor=badge_color,
            border_radius=6,
            padding=ft.padding.symmetric(horizontal=6, vertical=2),
            content=ft.Text(
                item.status.label,
                size=10,
                weight=ft.FontWeight.BOLD,
                color="#0F0F13",
            ),
        )
    ]
    if item.has_local_file:
        badges.append(
            ft.Container(
                bgcolor=palette.local_badge,
                border_radius=6,
                padding=ft.padding.symmetric(horizontal=6, vertical=2),
                content=ft.Text(
                    "LOCAL",
                    size=9,
                    weight=ft.FontWeight.BOLD,
                    color="#0F0F13",
                ),
            )
        )

    subtitle_parts = [item.media_type.label]
    if item.year:
        subtitle_parts.append(str(item.year))
    if item.rating is not None:
        subtitle_parts.append(f"★ {item.rating:.1f}")

    return ft.Container(
        bgcolor=palette.surface,
        border_radius=12,
        border=ft.border.all(1, palette.border_subtle),
        padding=8,
        ink=True,
        on_click=lambda _: on_click(item),
        content=ft.Column(
            spacing=6,
            controls=[
                ft.Stack(
                    controls=[
                        build_poster_widget(item, palette, width=180, height=235),
                        ft.Container(
                            left=6,
                            top=6,
                            content=ft.Row(spacing=4, controls=badges),
                        ),
                    ]
                ),
                ft.Text(
                    item.title,
                    size=13,
                    weight=ft.FontWeight.W_600,
                    color=palette.text_primary,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Text(
                    " · ".join(subtitle_parts),
                    size=11,
                    color=palette.text_muted,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
        ),
    )
