"""Мінімалістичні світла та темна теми оформлення у стилі Obsidian для PySide6."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication

LIGHT_QSS = """
* {
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 9.5pt;
}
QWidget {
    background-color: #f6f6f8;
    color: #222226;
}
QMainWindow, QDialog {
    background-color: #f6f6f8;
}
QToolBar {
    background-color: #ffffff;
    border: none;
    border-bottom: 1px solid #e5e5ea;
    spacing: 6px;
    padding: 6px 10px;
}
QToolBar::separator {
    width: 1px;
    background-color: #e5e5ea;
    margin: 4px 6px;
}
QTabWidget::pane {
    border: 1px solid #e5e5ea;
    background-color: #ffffff;
    border-radius: 8px;
    top: -1px;
}
QTabBar::tab {
    background-color: transparent;
    color: #6b6b76;
    padding: 8px 14px;
    margin-right: 2px;
    border: none;
    border-bottom: 2px solid transparent;
    font-weight: 500;
}
QTabBar::tab:hover {
    color: #222226;
    background-color: #ededf2;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}
QTabBar::tab:selected {
    color: #6d28d9;
    font-weight: 600;
    border-bottom: 2px solid #7c3aed;
    background-color: transparent;
}
QScrollArea, QScrollArea > QWidget > QWidget {
    background-color: #ffffff;
    border: none;
}
QGroupBox {
    background-color: #fafafc;
    border: 1px solid #e7e7ec;
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px 10px 10px 10px;
    font-weight: 600;
    color: #3a3a44;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    background-color: #ffffff;
    color: #5b21b6;
}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QListWidget, QTableWidget {
    background-color: #ffffff;
    color: #222226;
    border: 1px solid #dcdce2;
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: #7c3aed;
    selection-color: #ffffff;
}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover {
    border-color: #c2c2ce;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {
    border: 1px solid #7c3aed;
    background-color: #ffffff;
}
QComboBox {
    padding-right: 26px;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
    border-left: 1px solid #e5e5ea;
}
QComboBox::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #5a5a66;
}
QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #222226;
    border: 1px solid #dcdce2;
    border-radius: 6px;
    selection-background-color: #ede9fe;
    selection-color: #4c1d95;
    padding: 4px;
}
QPushButton {
    background-color: #ffffff;
    color: #2a2a30;
    border: 1px solid #dcdce2;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #f3f2f8;
    border-color: #c4b5fd;
    color: #4c1d95;
}
QPushButton:pressed {
    background-color: #ede9fe;
}
QPushButton:disabled {
    background-color: #f4f4f6;
    color: #a1a1aa;
    border-color: #e7e7ec;
}
QPushButton#primaryBtn {
    background-color: #7c3aed;
    color: #ffffff;
    border: 1px solid #7c3aed;
    font-weight: 600;
    padding: 6px 15px;
}
QPushButton#primaryBtn:hover {
    background-color: #6d28d9;
    border-color: #6d28d9;
    color: #ffffff;
}
QPushButton#primaryBtn:pressed {
    background-color: #5b21b6;
}
QCheckBox {
    spacing: 8px;
    color: #222226;
}
QLabel {
    background-color: transparent;
    color: #222226;
}
QLabel#mutedLabel {
    color: #888894;
    font-size: 8.5pt;
}
QStatusBar {
    background-color: #f6f6f8;
    color: #6b6b76;
    border-top: 1px solid #e5e5ea;
    font-size: 8.5pt;
}
QStatusBar::item {
    border: none;
}
QHeaderView::section {
    background-color: #f4f4f7;
    color: #3a3a44;
    padding: 6px;
    border: none;
    border-bottom: 1px solid #e2e2e8;
    font-weight: 600;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #d4d4dc;
    border-radius: 5px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #b0b0be;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""

DARK_QSS = """
* {
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 9.5pt;
}
QWidget {
    background-color: #1e1e1e;
    color: #dcddde;
}
QMainWindow, QDialog {
    background-color: #1e1e1e;
}
QToolBar {
    background-color: #262626;
    border: none;
    border-bottom: 1px solid #333333;
    spacing: 6px;
    padding: 6px 10px;
}
QToolBar::separator {
    width: 1px;
    background-color: #363636;
    margin: 4px 6px;
}
QTabWidget::pane {
    border: 1px solid #333333;
    background-color: #242424;
    border-radius: 8px;
    top: -1px;
}
QTabBar::tab {
    background-color: transparent;
    color: #999999;
    padding: 8px 14px;
    margin-right: 2px;
    border: none;
    border-bottom: 2px solid transparent;
    font-weight: 500;
}
QTabBar::tab:hover {
    color: #e6e6e6;
    background-color: #2d2d2d;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}
QTabBar::tab:selected {
    color: #c4b5fd;
    font-weight: 600;
    border-bottom: 2px solid #8b5cf6;
    background-color: transparent;
}
QScrollArea, QScrollArea > QWidget > QWidget {
    background-color: #242424;
    border: none;
}
QGroupBox {
    background-color: #202020;
    border: 1px solid #343434;
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px 10px 10px 10px;
    font-weight: 600;
    color: #d4d4d8;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    background-color: #242424;
    color: #a78bfa;
}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QListWidget, QTableWidget {
    background-color: #191919;
    color: #e5e5e7;
    border: 1px solid #383838;
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: #7c3aed;
    selection-color: #ffffff;
}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover {
    border-color: #4d4d55;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {
    border: 1px solid #8b5cf6;
    background-color: #161618;
}
QComboBox {
    padding-right: 26px;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
    border-left: 1px solid #383838;
}
QComboBox::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #b4b4be;
}
QComboBox QAbstractItemView {
    background-color: #202020;
    color: #e5e5e7;
    border: 1px solid #3c3c44;
    border-radius: 6px;
    selection-background-color: #4c1d95;
    selection-color: #ffffff;
    padding: 4px;
}
QPushButton {
    background-color: #2d2d2d;
    color: #e0e0e4;
    border: 1px solid #3e3e44;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #36363c;
    border-color: #8b5cf6;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #403852;
}
QPushButton:disabled {
    background-color: #242426;
    color: #66666e;
    border-color: #303034;
}
QPushButton#primaryBtn {
    background-color: #7c3aed;
    color: #ffffff;
    border: 1px solid #7c3aed;
    font-weight: 600;
    padding: 6px 15px;
}
QPushButton#primaryBtn:hover {
    background-color: #8b5cf6;
    border-color: #8b5cf6;
}
QPushButton#primaryBtn:pressed {
    background-color: #6d28d9;
}
QCheckBox {
    spacing: 8px;
    color: #dcddde;
}
QLabel {
    background-color: transparent;
    color: #dcddde;
}
QLabel#mutedLabel {
    color: #7a7a85;
    font-size: 8.5pt;
}
QStatusBar {
    background-color: #1a1a1a;
    color: #8c8c96;
    border-top: 1px solid #303030;
    font-size: 8.5pt;
}
QStatusBar::item {
    border: none;
}
QHeaderView::section {
    background-color: #2a2a2e;
    color: #dcddde;
    padding: 6px;
    border: none;
    border-bottom: 1px solid #3a3a40;
    font-weight: 600;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #3e3e44;
    border-radius: 5px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #585862;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""


def apply_theme(app: QApplication, theme: str) -> None:
    app.setStyleSheet(DARK_QSS if theme == "dark" else LIGHT_QSS)
