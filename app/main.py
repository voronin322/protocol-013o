"""Точка входу програми «Протокол 013/о»."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from app.ui.main_window import CyrillicShortcutsFilter, MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    shortcut_filter = CyrillicShortcutsFilter(app)
    app.installEventFilter(shortcut_filter)

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
