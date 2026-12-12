"""Universal entry point for CineShelf (Python CLI, Windows .exe, Android .apk)."""

import flet as ft

from cineshelf.ui.app import app_main


def run_app() -> None:
    if hasattr(ft, "run"):
        ft.run(app_main, assets_dir="assets")
    else:
        ft.app(target=app_main, assets_dir="assets")


if __name__ == "__main__":
    run_app()
