"""Settings view: assigned folders, JSON import/export, theme, and future Supabase card."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Literal
import flet as ft

from cineshelf.services.import_export import ImportExportService
from cineshelf.storage.sqlite_repo import LibraryRepository
from cineshelf.theme import CinePalette


class SettingsView(ft.Container):
    def __init__(
        self,
        repo: LibraryRepository,
        import_export: ImportExportService,
        palette: CinePalette,
        on_scan_requested: Callable[[], None],
        on_data_changed: Callable[[], None],
        on_toggle_theme: Callable[[], None],
        is_dark: bool = True,
    ) -> None:
        super().__init__(expand=True, padding=16)
        self.repo = repo
        self.import_export = import_export
        self.palette = palette
        self.on_scan_requested = on_scan_requested
        self.on_data_changed = on_data_changed
        self.on_toggle_theme = on_toggle_theme
        self.is_dark = is_dark

        self.import_mode: Literal["merge", "replace"] = "merge"
        self.folder_input = ft.TextField(
            hint_text="Add folder path (e.g. D:\\Movies)...",
            border_color=palette.border_subtle,
            focused_border_color=palette.accent_crimson,
            bgcolor=palette.surface,
            expand=True,
        )
        self.folders_column = ft.Column(spacing=6)
        self.status_banner = ft.Text("", size=12, color=palette.text_muted)

        self.dir_picker = ft.FilePicker(on_result=self._on_dir_picked)
        self.export_picker = ft.FilePicker(on_result=self._on_export_picked)
        self.import_picker = ft.FilePicker(on_result=self._on_import_picked)

        self.mode_dropdown = ft.Dropdown(
            label="Import Mode",
            value="merge",
            width=180,
            options=[
                ft.dropdown.Option("merge", "Merge (Newer wins)"),
                ft.dropdown.Option("replace", "Replace All"),
            ],
            on_change=lambda e: setattr(
                self, "import_mode", "replace" if e.control.value == "replace" else "merge"
            ),
        )

        self.content = ft.ListView(
            expand=True,
            spacing=16,
            controls=[
                self._section_card(
                    "Local Media Folders",
                    "Assign folders to scan recursively for movies and TV episodes.",
                    [
                        ft.Row(
                            spacing=8,
                            controls=[
                                self.folder_input,
                                ft.ElevatedButton(
                                    content="Add Path",
                                    bgcolor=palette.card_elevated,
                                    color=palette.text_primary,
                                    on_click=lambda _: self._add_manual_folder(),
                                ),
                                ft.ElevatedButton(
                                    content="Browse",
                                    icon=ft.Icons.FOLDER_OPEN,
                                    bgcolor=palette.accent_crimson,
                                    color="#FFFFFF",
                                    on_click=lambda _: self._browse_folder(),
                                ),
                            ],
                        ),
                        self.folders_column,
                        ft.ElevatedButton(
                            content="Scan Assigned Folders Now",
                            icon=ft.Icons.PLAYLIST_ADD_CHECK,
                            bgcolor=palette.accent_crimson,
                            color="#FFFFFF",
                            on_click=lambda _: self.on_scan_requested(),
                        ),
                    ],
                ),
                self._section_card(
                    "Watchlist JSON Backup",
                    "Export your watchlist to portable JSON v1 or import from another device.",
                    [
                        ft.Row(
                            wrap=True,
                            spacing=10,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.ElevatedButton(
                                    content="Export JSON",
                                    icon=ft.Icons.DOWNLOAD,
                                    bgcolor=palette.accent_crimson,
                                    color="#FFFFFF",
                                    on_click=lambda _: self._trigger_export(),
                                ),
                                self.mode_dropdown,
                                ft.OutlinedButton(
                                    content="Import JSON",
                                    icon=ft.Icons.UPLOAD_FILE,
                                    on_click=lambda _: self._trigger_import(),
                                ),
                            ],
                        ),
                        self.status_banner,
                    ],
                ),
                self._section_card(
                    "Appearance",
                    "Midnight & Crimson dark theme is active by default.",
                    [
                        ft.Switch(
                            label="Dark Mode (Midnight & Crimson)",
                            value=self.is_dark,
                            active_color=palette.accent_crimson,
                            on_change=lambda _: self.on_toggle_theme(),
                        )
                    ],
                ),
                self._section_card(
                    "Cloud Sync (Supabase — Coming Soon)",
                    "Your local SQLite items already track UUIDs and updated_at timestamps for seamless future Supabase sync.",
                    [
                        ft.Text(
                            "Status: Offline-First Local Mode",
                            size=12,
                            color=palette.status_plan,
                        )
                    ],
                ),
            ],
        )
        self.refresh_folders()

    def attach_pickers(self, page: ft.Page) -> None:
        for picker in (self.dir_picker, self.export_picker, self.import_picker):
            if picker not in page.overlay:
                page.overlay.append(picker)

    def _section_card(self, title: str, subtitle: str, controls: list[ft.Control]) -> ft.Container:
        return ft.Container(
            bgcolor=self.palette.surface,
            border_radius=12,
            border=ft.border.all(1, self.palette.border_subtle),
            padding=16,
            content=ft.Column(
                spacing=10,
                controls=[
                    ft.Text(title, size=16, weight=ft.FontWeight.BOLD, color=self.palette.text_primary),
                    ft.Text(subtitle, size=12, color=self.palette.text_muted),
                    *controls,
                ],
            ),
        )

    def refresh_folders(self) -> None:
        folders = self.repo.get_assigned_folders()
        if not folders:
            self.folders_column.controls = [
                ft.Text("No folders assigned yet.", size=12, color=self.palette.text_muted)
            ]
            return
        self.folders_column.controls = [
            ft.Container(
                bgcolor=self.palette.card_elevated,
                border_radius=8,
                padding=ft.padding.symmetric(horizontal=10, vertical=6),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(f, size=12, color=self.palette.text_primary, expand=True),
                        ft.IconButton(
                            icon=ft.Icons.DELETE_OUTLINE,
                            icon_color=self.palette.text_muted,
                            on_click=lambda _, path=f: self._remove_folder(path),
                        ),
                    ],
                ),
            )
            for f in folders
        ]

    def _add_folder_path(self, folder: str) -> None:
        folders = self.repo.get_assigned_folders()
        folders.append(folder)
        self.repo.set_assigned_folders(folders)
        self.refresh_folders()
        if self.page:
            self.update()

    def _add_manual_folder(self) -> None:
        val = (self.folder_input.value or "").strip()
        if not val:
            return
        self.folder_input.value = ""
        self._add_folder_path(val)

    def _remove_folder(self, folder: str) -> None:
        folders = [f for f in self.repo.get_assigned_folders() if f != folder]
        self.repo.set_assigned_folders(folders)
        self.refresh_folders()
        if self.page:
            self.update()

    def _browse_folder(self) -> None:
        if self.page:
            self.attach_pickers(self.page)
            self.dir_picker.get_directory_path(dialog_title="Select Movie/Series Folder")

    def _on_dir_picked(self, e: ft.FilePickerResultEvent) -> None:
        if e.path:
            self._add_folder_path(e.path)

    def _trigger_export(self) -> None:
        if self.page:
            self.attach_pickers(self.page)
            self.export_picker.save_file(
                dialog_title="Export CineShelf Watchlist JSON",
                file_name="cineshelf-watchlist.json",
                allowed_extensions=["json"],
            )

    def _on_export_picked(self, e: ft.FilePickerResultEvent) -> None:
        if not e.path:
            return
        out = self.import_export.export_json(e.path)
        self.status_banner.value = f"Exported watchlist to {Path(out).name}."
        if self.page:
            self.update()

    def _trigger_import(self) -> None:
        if self.page:
            self.attach_pickers(self.page)
            self.import_picker.pick_files(
                dialog_title="Import CineShelf Watchlist JSON",
                allowed_extensions=["json"],
                allow_multiple=False,
            )

    def _on_import_picked(self, e: ft.FilePickerResultEvent) -> None:
        if not e.files:
            return
        src = e.files[0].path
        if not src:
            return
        try:
            summary = self.import_export.import_json(src, mode=self.import_mode)
            self.status_banner.value = (
                f"Imported ({summary.mode}): +{summary.added} added, "
                f"{summary.updated} updated, {summary.skipped} skipped."
            )
            self.on_data_changed()
        except Exception as exc:
            self.status_banner.value = f"Import failed: {exc}"
        if self.page:
            self.update()
