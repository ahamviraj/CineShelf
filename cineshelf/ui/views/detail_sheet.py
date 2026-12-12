"""Media item detail dialog: status, rating, notes, and external player launch."""

from __future__ import annotations

from typing import Callable
import flet as ft

from cineshelf.models import MediaItem, WatchStatus
from cineshelf.services.player import MediaPlayerService
from cineshelf.storage.sqlite_repo import LibraryRepository
from cineshelf.theme import CinePalette
from cineshelf.ui.components import build_poster_widget, status_color


def open_detail_dialog(
    page: ft.Page,
    item: MediaItem,
    repo: LibraryRepository,
    palette: CinePalette,
    on_changed: Callable[[], None],
) -> None:
    """Open a modal detail sheet for inspecting and updating a MediaItem."""
    selected_status = item.status
    rating_slider = ft.Slider(
        min=0,
        max=10,
        divisions=20,
        value=item.rating if item.rating is not None else 0,
        label="{value}",
        active_color=palette.accent_crimson,
    )
    notes_field = ft.TextField(
        label="Personal Notes",
        value=item.notes,
        multiline=True,
        min_lines=2,
        max_lines=4,
        border_color=palette.border_subtle,
        focused_border_color=palette.accent_crimson,
    )

    status_buttons: dict[WatchStatus, ft.ElevatedButton] = {}

    def refresh_status_buttons() -> None:
        for st, btn in status_buttons.items():
            active = st == selected_status
            btn.bgcolor = status_color(st, palette) if active else palette.card_elevated
            btn.color = "#0F0F13" if active else palette.text_primary

    def pick_status(st: WatchStatus) -> None:
        nonlocal selected_status
        selected_status = st
        refresh_status_buttons()
        page.update()

    for st in (WatchStatus.WATCHED, WatchStatus.UNWATCHED, WatchStatus.PLAN_TO_WATCH):
        status_buttons[st] = ft.ElevatedButton(
            content=st.label,
            on_click=lambda _, s=st: pick_status(s),
        )
    refresh_status_buttons()

    local_controls: list[ft.Control] = []
    if item.has_local_file:
        first_file = item.local_files[0]

        def launch_file(path: str) -> None:
            ok = MediaPlayerService.open_external(path)
            if not ok:
                page.snack_bar = ft.SnackBar(ft.Text("Could not open local file."))
                page.snack_bar.open = True
                page.update()

        local_controls.append(
            ft.Container(
                bgcolor=palette.card_elevated,
                border_radius=8,
                padding=10,
                content=ft.Column(
                    spacing=6,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Text(
                                    f"Local Files ({len(item.local_files)})",
                                    size=12,
                                    weight=ft.FontWeight.BOLD,
                                    color=palette.local_badge,
                                ),
                                ft.ElevatedButton(
                                    content="Play in External Player",
                                    icon=ft.Icons.PLAY_ARROW,
                                    bgcolor=palette.accent_crimson,
                                    color="#FFFFFF",
                                    on_click=lambda _: launch_file(first_file.path),
                                ),
                            ],
                        ),
                        *[
                            ft.TextButton(
                                content=f"▶ {lf.filename}",
                                on_click=lambda _, p=lf.path: launch_file(p),
                            )
                            for lf in item.local_files[:5]
                        ],
                    ],
                ),
            )
        )

    def save_and_close(_) -> None:
        r_val = round(float(rating_slider.value), 1) if rating_slider.value and rating_slider.value > 0 else None
        repo.update_status(
            item.id,
            status=selected_status,
            rating=r_val,
            notes=notes_field.value or "",
        )
        dialog.open = False
        on_changed()
        page.update()

    def delete_and_close(_) -> None:
        repo.delete_item(item.id)
        dialog.open = False
        on_changed()
        page.update()

    meta_line = " · ".join(
        part
        for part in [
            item.media_type.label,
            str(item.year) if item.year else "",
            ", ".join(item.genres[:3]),
        ]
        if part
    )

    dialog = ft.AlertDialog(
        modal=True,
        bgcolor=palette.surface,
        title=ft.Text(item.title, color=palette.text_primary, weight=ft.FontWeight.BOLD),
        content=ft.Container(
            width=540,
            content=ft.Column(
                scroll=ft.ScrollMode.AUTO,
                tight=True,
                spacing=12,
                controls=[
                    ft.Row(
                        spacing=14,
                        vertical_alignment=ft.CrossAxisAlignment.START,
                        controls=[
                            build_poster_widget(item, palette, width=120, height=175),
                            ft.Expanded(
                                child=ft.Column(
                                    spacing=6,
                                    controls=[
                                        ft.Text(meta_line, size=12, color=palette.text_muted),
                                        ft.Text(
                                            item.overview or "No synopsis cached yet.",
                                            size=12,
                                            color=palette.text_primary,
                                            max_lines=6,
                                            overflow=ft.TextOverflow.ELLIPSIS,
                                        ),
                                    ],
                                )
                            ),
                        ],
                    ),
                    *local_controls,
                    ft.Text("Watch Status", size=12, weight=ft.FontWeight.BOLD, color=palette.text_muted),
                    ft.Row(wrap=True, spacing=8, controls=list(status_buttons.values())),
                    ft.Text("Rating (0 = unrated)", size=12, weight=ft.FontWeight.BOLD, color=palette.text_muted),
                    rating_slider,
                    notes_field,
                ],
            ),
        ),
        actions=[
            ft.TextButton(
                content="Delete",
                on_click=delete_and_close,
            ),
            ft.TextButton(
                content="Cancel",
                on_click=lambda _: (setattr(dialog, "open", False), page.update()),
            ),
            ft.ElevatedButton(
                content="Save",
                bgcolor=palette.accent_crimson,
                color="#FFFFFF",
                on_click=save_and_close,
            ),
        ],
    )
    page.overlay.append(dialog)
    dialog.open = True
    page.update()
