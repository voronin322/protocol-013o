"""Точка входу програми «Протокол 013/о»."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.ui.main_window import AppEventFilter, MainWindow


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
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    icon_path = _find_icon_path()
    if icon_path is not None:
        app.setWindowIcon(QIcon(str(icon_path)))

    app_filter = AppEventFilter(app)
    app.installEventFilter(app_filter)

    window = MainWindow()
    if icon_path is not None:
        window.setWindowIcon(QIcon(str(icon_path)))
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
