"""Точка входу програми «Протокол 013/о»."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.ui.main_window import AppEventFilter, MainWindow


def _set_windows_app_id() -> None:
    """Задає окремий AppUserModelID, щоб Windows показувала нашу іконку на панелі завдань."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "DmytroVoronin.Protocol013.App"
            )
        except Exception:
            pass


def _find_icon_path() -> Path | None:
    candidates = []
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        candidates.append(base / "app" / "assets" / "icon.ico")
        candidates.append(Path(sys.executable).resolve().parent / "_internal" / "app" / "assets" / "icon.ico")
    else:
        candidates.append(Path(__file__).resolve().parent / "assets" / "icon.ico")
    for p in candidates:
        if p.exists():
            return p
    return None


def main() -> int:
    _set_windows_app_id()

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    icon_path = _find_icon_path()
    icon = QIcon(str(icon_path)) if icon_path is not None else QIcon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    app_filter = AppEventFilter(app)
    app.installEventFilter(app_filter)

    window = MainWindow()
    if not icon.isNull():
        window.setWindowIcon(icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
