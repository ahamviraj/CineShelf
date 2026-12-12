"""Midnight & Crimson visual tokens and Flet Material 3 themes."""

from dataclasses import dataclass
import flet as ft


@dataclass(frozen=True)
class CinePalette:
    bg_primary: str
    surface: str
    card_elevated: str
    accent_crimson: str
    accent_hover: str
    text_primary: str
    text_muted: str
    border_subtle: str
    status_watched: str = "#22C55E"
    status_unwatched: str = "#64748B"
    status_plan: str = "#F59E0B"
    local_badge: str = "#38BDF8"


MIDNIGHT_CRIMSON = CinePalette(
    bg_primary="#0F0F13",
    surface="#1B1B22",
    card_elevated="#24242E",
    accent_crimson="#E50914",
    accent_hover="#FF2A36",
    text_primary="#F5F5F7",
    text_muted="#9CA3AF",
    border_subtle="#2E2E3A",
)

CRIMSON_LIGHT = CinePalette(
    bg_primary="#F4F5F7",
    surface="#FFFFFF",
    card_elevated="#ECEEF2",
    accent_crimson="#E50914",
    accent_hover="#C80710",
    text_primary="#111827",
    text_muted="#6B7280",
    border_subtle="#E5E7EB",
)


def build_flet_theme(palette: CinePalette) -> ft.Theme:
    """Create a Material 3 Flet Theme from a CinePalette."""
    return ft.Theme(
        color_scheme_seed=palette.accent_crimson,
        use_material3=True,
    )
