"""Світла та темна теми оформлення для PySide6 (високий контраст і читабельність)."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication

LIGHT_QSS = """
QWidget {
    background-color: #f6f7f9;
    color: #1e2229;
    font-size: 10pt;
}
QMainWindow, QDialog {
    background-color: #f6f7f9;
}
QToolBar {
    background-color: #ffffff;
    border-bottom: 1px solid #d7dce2;
    spacing: 6px;
    padding: 4px 6px;
}
QTabWidget::pane {
    border: 1px solid #cfd6df;
    background-color: #ffffff;
    border-radius: 4px;
}
QTabBar::tab {
    background-color: #e8ecf1;
    color: #2b313c;
    padding: 7px 14px;
    margin-right: 2px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
}
QTabBar::tab:selected {
    background-color: #ffffff;
    color: #0b57d0;
    font-weight: bold;
    border: 1px solid #cfd6df;
    border-bottom: none;
}
QScrollArea, QScrollArea > QWidget > QWidget {
    background-color: #ffffff;
}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QListWidget, QTableWidget {
    background-color: #ffffff;
    color: #1e2229;
    border: 1px solid #c4cbd5;
    border-radius: 4px;
    padding: 4px 6px;
    selection-background-color: #1a73e8;
    selection-color: #ffffff;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {
    border: 1px solid #1a73e8;
}
QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #1e2229;
    selection-background-color: #1a73e8;
    selection-color: #ffffff;
}
QPushButton {
    background-color: #ffffff;
    color: #1e2229;
    border: 1px solid #c4cbd5;
    border-radius: 4px;
    padding: 5px 10px;
}
QPushButton:hover {
    background-color: #edf2fa;
    border-color: #9bb8e8;
}
QPushButton:disabled {
    background-color: #eef0f3;
    color: #8c95a3;
}
QPushButton#primaryBtn {
    background-color: #1a73e8;
    color: #ffffff;
    border: 1px solid #1a73e8;
    font-weight: bold;
    padding: 5px 14px;
}
QPushButton#primaryBtn:hover {
    background-color: #1558b0;
}
QLabel {
    background-color: transparent;
    color: #1e2229;
}
QLabel#mutedLabel {
    color: #5a6473;
}
QStatusBar {
    background-color: #eef1f5;
    color: #2b313c;
    border-top: 1px solid #d7dce2;
}
QHeaderView::section {
    background-color: #eef1f5;
    color: #1e2229;
    padding: 5px;
    border: 1px solid #d7dce2;
}
"""

DARK_QSS = """
QWidget {
    background-color: #1e2127;
    color: #e6eaf0;
    font-size: 10pt;
}
QMainWindow, QDialog {
    background-color: #1e2127;
}
QToolBar {
    background-color: #252932;
    border-bottom: 1px solid #3a404d;
    spacing: 6px;
    padding: 4px 6px;
}
QTabWidget::pane {
    border: 1px solid #3a404d;
    background-color: #252932;
    border-radius: 4px;
}
QTabBar::tab {
    background-color: #2c313c;
    color: #b8c0cc;
    padding: 7px 14px;
    margin-right: 2px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
}
QTabBar::tab:selected {
    background-color: #252932;
    color: #7ab3ff;
    font-weight: bold;
    border: 1px solid #3a404d;
    border-bottom: none;
}
QScrollArea, QScrollArea > QWidget > QWidget {
    background-color: #252932;
}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QListWidget, QTableWidget {
    background-color: #181b20;
    color: #eef1f6;
    border: 1px solid #434b59;
    border-radius: 4px;
    padding: 4px 6px;
    selection-background-color: #3b82f6;
    selection-color: #ffffff;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {
    border: 1px solid #60a5fa;
}
QComboBox QAbstractItemView {
    background-color: #181b20;
    color: #eef1f6;
    selection-background-color: #3b82f6;
    selection-color: #ffffff;
}
QPushButton {
    background-color: #2f3542;
    color: #eef1f6;
    border: 1px solid #485163;
    border-radius: 4px;
    padding: 5px 10px;
}
QPushButton:hover {
    background-color: #3a4252;
    border-color: #60a5fa;
}
QPushButton:disabled {
    background-color: #262a33;
    color: #6b7382;
}
QPushButton#primaryBtn {
    background-color: #2563eb;
    color: #ffffff;
    border: 1px solid #2563eb;
    font-weight: bold;
    padding: 5px 14px;
}
QPushButton#primaryBtn:hover {
    background-color: #1d4ed8;
}
QLabel {
    background-color: transparent;
    color: #e6eaf0;
}
QLabel#mutedLabel {
    color: #a0a8b8;
}
QStatusBar {
    background-color: #252932;
    color: #cfd5e0;
    border-top: 1px solid #3a404d;
}
QHeaderView::section {
    background-color: #2c313c;
    color: #e6eaf0;
    padding: 5px;
    border: 1px solid #3a404d;
}
"""


def apply_theme(app: QApplication, theme: str) -> None:
    app.setStyleSheet(DARK_QSS if theme == "dark" else LIGHT_QSS)
