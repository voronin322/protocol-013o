"""Вкладка «Епікриз в історію» — синхронізується з полями протоколу, показує повний текст,
має нежорсткий ліміт символів на 1 сторінку (червоним при перевищенні) та формує DOCX.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..epicrisis_renderer import extract_birth_year, render_epicrisis_history
from .widgets import NoWheelComboBox, SmartLineEdit

EPICRISIS_ONE_PAGE_SOFT_LIMIT = 4000


class EpicrisisHistoryTab(QWidget):
    changed = Signal()
    cert_num_changed = Signal(str)
    cert_date_changed = Signal(str)

    def __init__(
        self,
        get_protocol_values: Callable[[], dict[str, str]],
        get_export_dir: Callable[[], str],
        set_export_dir: Callable[[str], None],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._get_protocol_values = get_protocol_values
        self._get_export_dir = get_export_dir
        self._set_export_dir = set_export_dir
        self.last_output_path: Path | None = None
        self._syncing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        info = QLabel(
            "Епікриз для вкладення в історію хвороби. Усі спільні поля (номер і дата протоколу, "
            "історія хвороби, ПІБ, рік народження, свідоцтво про смерть, причина смерті, МКХ-10, "
            "патологоанатомічний діагноз, епікриз і підписи) <b>синхронізуються автоматично</b> з протоколом."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        form = QFormLayout()
        form.setVerticalSpacing(8)

        self.edit_cert_num = SmartLineEdit()
        self.edit_cert_num.setPlaceholderText("напр. 72 (синхронізується з п. 19 протоколу)")
        self.edit_cert_num.textChanged.connect(self._on_cert_num_edited)
        form.addRow("Лікарське свідоцтво про смерть №:", self.edit_cert_num)

        self.edit_cert_date = SmartLineEdit()
        self.edit_cert_date.setPlaceholderText("збігається з датою протоколу та розтину")
        self.edit_cert_date.textChanged.connect(self._on_cert_date_edited)
        form.addRow("Дата лікарського свідоцтва:", self.edit_cert_date)

        self.combo_diag_title = NoWheelComboBox()
        self.combo_diag_title.addItem("Патологоанатомічний діагноз:")
        self.combo_diag_title.addItem("Попередній патологоанатомічний діагноз:")
        self.combo_diag_title.currentIndexChanged.connect(self._on_option_changed)
        form.addRow("Заголовок діагнозу:", self.combo_diag_title)

        self.chk_head_sig = QCheckBox("Додати підпис завідувача відділення")
        self.chk_head_sig.setChecked(True)
        self.chk_head_sig.stateChanged.connect(self._on_option_changed)
        form.addRow("", self.chk_head_sig)

        layout.addLayout(form)

        # Індикатор нежорсткого ліміту символів на 1 сторінку
        self.lbl_char_limit = QLabel("")
        self.lbl_char_limit.setWordWrap(True)
        layout.addWidget(self.lbl_char_limit)

        # Повний попередній перегляд синхронізованих полів
        preview_row = QHBoxLayout()
        preview_row.addWidget(QLabel("<b>Повний перегляд синхронізованих даних із протоколу:</b>"))
        btn_refresh = QPushButton("Оновити перегляд")
        btn_refresh.clicked.connect(self.refresh_preview)
        preview_row.addStretch(1)
        preview_row.addWidget(btn_refresh)
        layout.addLayout(preview_row)

        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setMinimumHeight(240)
        layout.addWidget(self.preview, 1)

        btn_row = QHBoxLayout()
        self.btn_generate = QPushButton("Сформувати епікриз DOCX")
        self.btn_generate.setObjectName("primaryBtn")
        self.btn_generate.clicked.connect(self._on_generate)
        btn_row.addWidget(self.btn_generate)

        self.btn_open = QPushButton("Відкрити епікриз")
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(self._on_open)
        btn_row.addWidget(self.btn_open)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)

    def _on_cert_num_edited(self, text: str) -> None:
        if not self._syncing:
            self.cert_num_changed.emit(text)
            self.changed.emit()
            self.refresh_preview()

    def _on_cert_date_edited(self, text: str) -> None:
        if not self._syncing:
            self.cert_date_changed.emit(text)
            self.changed.emit()
            self.refresh_preview()

    def _on_option_changed(self) -> None:
        self.changed.emit()
        self.refresh_preview()

    def sync_cert_from_protocol(self, cert_num: str | None = None, cert_date: str | None = None) -> None:
        self._syncing = True
        try:
            if cert_num is not None and self.edit_cert_num.text() != cert_num:
                self.edit_cert_num.setText(cert_num)
            if cert_date is not None and self.edit_cert_date.text() != cert_date:
                self.edit_cert_date.setText(cert_date)
        finally:
            self._syncing = False

    def get_extra_values(self) -> dict[str, str]:
        return {
            "ЕПІКРИЗ_ЗАГОЛОВОК_ДІАГНОЗУ": self.combo_diag_title.currentText(),
            "ЕПІКРИЗ_ПІДПИС_ЗАВ": "1" if self.chk_head_sig.isChecked() else "0",
        }

    def set_extra_values(self, data: dict[str, str]) -> None:
        self._syncing = True
        try:
            if "СВІДОЦТВО_НОМЕР" in data:
                self.edit_cert_num.setText(str(data.get("СВІДОЦТВО_НОМЕР", "")))
            if "СВІДОЦТВО_ДАТА" in data:
                self.edit_cert_date.setText(str(data.get("СВІДОЦТВО_ДАТА", "")))
            title = str(data.get("ЕПІКРИЗ_ЗАГОЛОВОК_ДІАГНОЗУ", ""))
            idx = self.combo_diag_title.findText(title)
            self.combo_diag_title.setCurrentIndex(idx if idx >= 0 else 0)
            self.chk_head_sig.setChecked(str(data.get("ЕПІКРИЗ_ПІДПИС_ЗАВ", "1")) != "0")
        finally:
            self._syncing = False
        self.refresh_preview()

    def refresh_preview(self) -> None:
        vals = self._get_protocol_values()
        year = extract_birth_year(vals.get("ВІК", ""))
        diag_full = vals.get("ПАТОЛОГОАНАТОМІЧНИЙ_ДІАГНОЗ", "") or ""
        epic_full = vals.get("КП_ЕПІКРИЗ", "") or ""

        # Нежорсткий лічильник символів на 1 сторінку A4
        total_chars = len(diag_full.strip()) + len(epic_full.strip())
        if total_chars > EPICRISIS_ONE_PAGE_SOFT_LIMIT:
            self.lbl_char_limit.setStyleSheet("color: #dc2626; font-weight: bold;")
            self.lbl_char_limit.setText(
                f"Обсяг (діагноз + епікриз): {total_chars} / {EPICRISIS_ONE_PAGE_SOFT_LIMIT} символів — "
                "перевищено орієнтовний ліміт 1 сторінки (документ може перейти на 2 сторінки)."
            )
        else:
            self.lbl_char_limit.setStyleSheet("")
            self.lbl_char_limit.setText(
                f"Обсяг (діагноз + епікриз): {total_chars} / {EPICRISIS_ONE_PAGE_SOFT_LIMIT} символів "
                "(орієнтир для розміщення на 1 сторінці)."
            )

        cert_num = self.edit_cert_num.text().strip() or vals.get("СВІДОЦТВО_НОМЕР", "").strip()
        cert_date = self.edit_cert_date.text().strip() or vals.get("СВІДОЦТВО_ДАТА", "").strip()

        lines = [
            f"До протоколу розтину № {vals.get('НОМЕР_ПРОТОКОЛУ', '')} від {vals.get('ДАТА_ПРОТОКОЛУ', '')}",
            f"Історія хвороби № {vals.get('КАРТА_НОМЕР', '')}",
            f"ПІБ: {vals.get('ПІБ', '')}   ({year})",
            f"Лікарське свідоцтво про смерть № {cert_num}" + (f" (від {cert_date})" if cert_date else ""),
            f"Причини смерті (І): а) {vals.get('ПРИЧИНА_1А', '')} | б) {vals.get('ПРИЧИНА_1Б', '')} | в) {vals.get('ПРИЧИНА_1В', '')} | г) {vals.get('ПРИЧИНА_1Г', '')}",
            f"МКХ-10: {vals.get('МКХ10', '')} | ІІ: {vals.get('ПРИЧИНА_2', '')}",
            "",
            self.combo_diag_title.currentText(),
            diag_full or "— не заповнено —",
            "",
            "Клініко-патологоанатомічний епікриз:",
            epic_full or "— не заповнено —",
            "",
            f"Лікар-патологоанатом: {vals.get('ПАТОЛОГОАНАТОМ', '')}",
        ]
        if self.chk_head_sig.isChecked():
            lines.append(f"Зав. Патологоанатомічного відділення: {vals.get('ЗАВ_ВІДДІЛЕННЯ', '')}")
        self.preview.setPlainText("\n".join(lines))

    def _on_generate(self) -> None:
        vals = dict(self._get_protocol_values())
        vals.update(self.get_extra_values())
        if self.edit_cert_num.text().strip():
            vals["СВІДОЦТВО_НОМЕР"] = self.edit_cert_num.text().strip()
        if self.edit_cert_date.text().strip():
            vals["СВІДОЦТВО_ДАТА"] = self.edit_cert_date.text().strip()

        num = re.sub(r"[^\w\-]+", "_", vals.get("НОМЕР_ПРОТОКОЛУ", "").strip()).strip("_")
        pib = re.sub(r'[\\/:*?"<>|]+', "", vals.get("ПІБ", "").strip())
        fname = f"Епікриз №{num} - {pib}.docx" if (num and pib) else (f"Епікриз - {pib}.docx" if pib else "Епікриз.docx")

        default_dir = self._get_export_dir() or str(Path.home() / "Documents")
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            "Зберегти епікриз в історію хвороби (DOCX)",
            str(Path(default_dir) / fname),
            "Документ Word (*.docx)",
        )
        if not path_str:
            return
        out = Path(path_str)
        try:
            render_epicrisis_history(
                vals,
                out,
                diag_title=self.combo_diag_title.currentText(),
                include_head_signature=self.chk_head_sig.isChecked(),
            )
        except Exception as exc:
            QMessageBox.critical(self, "Помилка формування", f"Не вдалося сформувати епікриз:\n{exc}")
            return

        self.last_output_path = out
        self.btn_open.setEnabled(True)
        self._set_export_dir(str(out.parent))
        QMessageBox.information(self, "Готово", f"Епікриз в історію хвороби збережено:\n{out}")

    def _on_open(self) -> None:
        if not self.last_output_path or not self.last_output_path.exists():
            return
        try:
            os.startfile(str(self.last_output_path))
        except Exception as exc:
            QMessageBox.critical(self, "Помилка відкриття", f"Не вдалося відкрити файл:\n{exc}")
