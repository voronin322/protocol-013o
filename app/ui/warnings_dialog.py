"""Неблокуючий діалог попереджень перед формуванням DOCX."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)


class WarningsDialog(QDialog):
    def __init__(self, warnings: list[str], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Перевірка перед формуванням DOCX")
        self.resize(620, 380)

        layout = QVBoxLayout(self)
        header = QLabel(
            "Виявлено попередження. Ви можете повернутися до редагування або "
            "сформувати документ як є (тексти не змінюються автоматично):"
        )
        header.setWordWrap(True)
        layout.addWidget(header)

        lst = QListWidget()
        lst.setWordWrap(True)
        for w in warnings:
            lst.addItem(f"• {w}")
        layout.addWidget(lst, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        btn_back = QPushButton("Повернутися до редагування")
        btn_back.clicked.connect(self.reject)
        btn_row.addWidget(btn_back)

        btn_continue = QPushButton("Сформувати DOCX")
        btn_continue.setDefault(True)
        btn_continue.clicked.connect(self.accept)
        btn_row.addWidget(btn_continue)

        layout.addLayout(btn_row)
