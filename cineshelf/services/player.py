"""Media playback service (external OS player now; embedded player hook later)."""

from __future__ import annotations

import os
from pathlib import Path
import platform
import subprocess


class MediaPlayerService:
    """Launches local video files using the OS default media player."""

    @staticmethod
    def open_external(file_path: str | Path) -> bool:
        path = Path(file_path)
        if not path.exists():
            return False

        system = platform.system().lower()
        try:
            if system == "windows":
                os.startfile(str(path))  # type: ignore[attr-defined]
            elif system == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
            return True
        except OSError:
            return False
