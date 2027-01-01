"""Діалог «Оновити шаблони» (HTTPS manifest.json + перевірка GitHub Releases)."""

from __future__ import annotations

import webbrowser

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from .. import APP_VERSION
from ..models import AppSettings
from ..updater import check_app_release, update_templates_from_manifest


class UpdateDialog(QDialog):
    def __init__(self, settings: AppSettings, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Оновлення шаблонів, заготовок і програми")
        self.resize(680, 440)
        self.settings = settings
        self.templates_changed = False

        layout = QVBoxLayout(self)

        desc = QLabel(
            "Програма завантажує оновлення шаблонів і спільних заготовок по HTTPS за файлом "
            "manifest.json (перевіряються версія та SHA-256, перед заміною створюється бекап) "
            "та перевіряє нові версії програми в GitHub Releases. "
            "Особисті заготовки, налаштування, чернетки й дані пацієнтів не змінюються й нікуди не надсилаються."
        )
        desc.setWordWrap(True)
        layout.addWidget(desc)

        form = QFormLayout()
        self.edit_url = QLineEdit(settings.manifest_url)
        self.edit_url.setPlaceholderText(
            "https://raw.githubusercontent.com/<user>/protocol-013o/main/manifest.json"
        )
        form.addRow("Адреса manifest.json (HTTPS):", self.edit_url)

        self.edit_repo = QLineEdit(settings.github_repo)
        self.edit_repo.setPlaceholderText("<user>/protocol-013o")
        form.addRow("GitHub-репозиторій (для Releases):", self.edit_repo)
        layout.addLayout(form)

        self.chk_force = QCheckBox("Перезаписати шаблони/заготовки навіть якщо версія не новіша")
        layout.addWidget(self.chk_force)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Журнал перевірки оновлень...")
        layout.addWidget(self.log, 1)

        btn_row = QHBoxLayout()
        btn_save_url = QPushButton("Зберегти налаштування")
        btn_save_url.clicked.connect(self._save_settings)
        btn_row.addWidget(btn_save_url)

        btn_row.addStretch(1)

        self.btn_update = QPushButton("Перевірити та оновити")
        self.btn_update.setObjectName("primaryBtn")
        self.btn_update.setDefault(True)
        self.btn_update.clicked.connect(self._run_update)
        btn_row.addWidget(self.btn_update)

        btn_close = QPushButton("Закрити")
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)

        layout.addLayout(btn_row)

    def _save_settings(self) -> None:
        self.settings.manifest_url = self.edit_url.text().strip()
        self.settings.github_repo = self.edit_repo.text().strip()
        self.settings.save()
        self.log.appendPlainText("Налаштування оновлень збережено.")

    def _run_update(self) -> None:
        url = self.edit_url.text().strip()
        repo = self.edit_repo.text().strip()
        self.settings.manifest_url = url
        self.settings.github_repo = repo
        self.settings.save()

        self.btn_update.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            if url:
                self.log.appendPlainText(f"Перевірка manifest.json: {url} ...")
                res = update_templates_from_manifest(url, force=self.chk_force.isChecked())
                if res.updated:
                    self.templates_changed = True
                    self.log.appendPlainText("Оновлено:")
                    for item in res.updated:
                        self.log.appendPlainText(f"  ✓ {item}")
                if res.skipped:
                    self.log.appendPlainText("Без змін (актуальна версія):")
                    for item in res.skipped:
                        self.log.appendPlainText(f"  • {item}")
                if res.errors:
                    self.log.appendPlainText("Помилки:")
                    for err in res.errors:
                        self.log.appendPlainText(f"  ✗ {err}")
            else:
                self.log.appendPlainText("Адреса manifest.json не задана.")

            if repo:
                self.log.appendPlainText(f"Перевірка нової версії програми ({repo}) ...")
                rel = check_app_release(repo, APP_VERSION)
                if rel:
                    self.log.appendPlainText(
                        f"  ★ Доступна нова версія програми: v{rel.version} ({rel.download_url})"
                    )
                    parent_win = self.parent()
                    if parent_win is not None and hasattr(parent_win, "_prompt_in_app_update"):
                        parent_win._prompt_in_app_update(rel)
                    else:
                        ans = QMessageBox.question(
                            self,
                            "Доступне оновлення програми",
                            f"Доступна нова версія програми: v{rel.version} (поточна: v{APP_VERSION}).\n"
                            "Відкрити сторінку завантаження?",
                            QMessageBox.Yes | QMessageBox.No,
                        )
                        if ans == QMessageBox.Yes:
                            webbrowser.open(rel.download_url or rel.html_url)
                else:
                    self.log.appendPlainText(f"  • Версія програми v{APP_VERSION} актуальна (або немає зв’язку).")
        finally:
            QApplication.restoreOverrideCursor()
            self.btn_update.setEnabled(True)
