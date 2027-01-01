"""Вікно «Про програму» з інформацією про автора та правилами користування."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from .. import APP_AUTHOR, APP_NAME, APP_VERSION, LICENSE_TEXT


class AboutDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Про програму — {APP_NAME}")
        self.resize(620, 440)

        layout = QVBoxLayout(self)

        title = QLabel(f"<h2>{APP_NAME}</h2>")
        layout.addWidget(title)

        meta = QLabel(
            f"<b>Версія:</b> {APP_VERSION}<br>"
            f"<b>Автор і власник авторського права:</b> {APP_AUTHOR}<br>"
            f"<b>Для відгуків, подяк і пропозицій:</b> "
            f'<a href="mailto:dmytrovoronin322@gmail.com">dmytrovoronin322@gmail.com</a><br><br>'
            "Офлайн-програма для формування протоколів патологоанатомічного розтину (форма № 013/о)."
        )
        meta.setOpenExternalLinks(True)
        meta.setWordWrap(True)
        layout.addWidget(meta)

        rules = QPlainTextEdit()
        rules.setReadOnly(True)
        rules.setPlainText(LICENSE_TEXT.strip())
        layout.addWidget(rules, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_ok = QPushButton("Закрити")
        btn_ok.setDefault(True)
        btn_ok.clicked.connect(self.accept)
        btn_row.addWidget(btn_ok)
        layout.addLayout(btn_row)
