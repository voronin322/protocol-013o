"""Вкладка «Епікриз в історію» з окремими редагованими полями та 100% двосторонньою
синхронізацією з усіма вкладками протоколу + точний нежорсткий лічильник на 1 сторінку A4.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..epicrisis_renderer import render_epicrisis_history
from .widgets import NoWheelComboBox, SmartLineEdit, SmartPlainTextEdit

# Емпірично перевірений орієнтир для 1 сторінки A4 разом із шапкою, свідоцтвом і підписами:
# ~3200 "еквівалентних" символів (кожен додатковий абзац займає ~70 символів по висоті).
EPICRISIS_ONE_PAGE_SOFT_LIMIT = 3200

SYNCED_LINE_TAGS = (
    "НОМЕР_ПРОТОКОЛУ",
    "ДАТА_ПРОТОКОЛУ",
    "КАРТА_НОМЕР",
    "ПІБ",
    "ВІК",
    "СВІДОЦТВО_НОМЕР",
    "СВІДОЦТВО_ДАТА",
    "ПРИЧИНА_1А",
    "ПРИЧИНА_1Б",
    "ПРИЧИНА_1В",
    "ПРИЧИНА_1Г",
    "ПРИЧИНА_2",
    "МКХ10",
    "ПАТОЛОГОАНАТОМ",
    "ЗАВ_ВІДДІЛЕННЯ",
)

SYNCED_TEXT_TAGS = (
    "ПАТОЛОГОАНАТОМІЧНИЙ_ДІАГНОЗ",
    "КП_ЕПІКРИЗ",
)

ALL_SYNCED_TAGS = SYNCED_LINE_TAGS + SYNCED_TEXT_TAGS


def estimate_one_page_chars(diag_text: str, epic_text: str) -> tuple[int, int]:
    """Повертає (фактичних_символів, ефективних_символів_з_урахуванням_абзаців)."""
    d = (diag_text or "").strip()
    e = (epic_text or "").strip()
    raw_len = len(d) + len(e)
    extra_paras = max(0, len([ln for ln in d.splitlines() if ln.strip()]) - 1) + max(
        0, len([ln for ln in e.splitlines() if ln.strip()]) - 1
    )
    effective = raw_len + extra_paras * 65
    return raw_len, effective


class EpicrisisHistoryTab(QWidget):
    changed = Signal()
    field_edited = Signal(str, str)  # (tag, value)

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
        self._widgets: dict[str, QWidget] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll, 1)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)
        scroll.setWidget(container)

        info = QLabel(
            "Усі поля на цій вкладці мають <b>двосторонню синхронізацію</b> з протоколом: "
            "зміни тут одразу оновлюються в протоколі, і навпаки."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        # --- Група 1: Шапка та свідоцтво ---
        grp_head = QGroupBox("Шапка та лікарське свідоцтво про смерть")
        f_head = QFormLayout(grp_head)
        f_head.setVerticalSpacing(6)
        self._add_line(f_head, "НОМЕР_ПРОТОКОЛУ", "Номер протоколу:")
        self._add_line(f_head, "ДАТА_ПРОТОКОЛУ", "Дата протоколу:")
        self._add_line(f_head, "КАРТА_НОМЕР", "Історія хвороби №:")
        self._add_line(f_head, "ПІБ", "ПІБ померлого:")
        self._add_line(f_head, "ВІК", "Дата народження (рік береться автоматично):")
        self._add_line(f_head, "СВІДОЦТВО_НОМЕР", "Лікарське свідоцтво про смерть №:")
        self._add_line(f_head, "СВІДОЦТВО_ДАТА", "Дата лікарського свідоцтва:")
        layout.addWidget(grp_head)

        # --- Група 2: Причина смерті ---
        grp_cause = QGroupBox("Причина смерті (І, ІІ) та код МКХ-10")
        f_cause = QFormLayout(grp_cause)
        f_cause.setVerticalSpacing(6)
        self._add_line(f_cause, "ПРИЧИНА_1А", "І. а) Безпосередня причина:")
        self._add_line(f_cause, "ПРИЧИНА_1Б", "І. б):")
        self._add_line(f_cause, "ПРИЧИНА_1В", "І. в):")
        self._add_line(f_cause, "ПРИЧИНА_1Г", "І. г):")
        self._add_line(f_cause, "ПРИЧИНА_2", "ІІ. Інші суттєві стани:")
        self._add_line(f_cause, "МКХ10", "Код за МКХ-10:")
        layout.addWidget(grp_cause)

        # --- Група 3: Патологоанатомічний діагноз ---
        grp_diag = QGroupBox("Патологоанатомічний діагноз")
        v_diag = QVBoxLayout(grp_diag)
        row_dt = QHBoxLayout()
        row_dt.addWidget(QLabel("Заголовок діагнозу:"))
        self.combo_diag_title = NoWheelComboBox()
        self.combo_diag_title.addItem("Патологоанатомічний діагноз:")
        self.combo_diag_title.addItem("Попередній патологоанатомічний діагноз:")
        self.combo_diag_title.currentIndexChanged.connect(self._on_option_changed)
        row_dt.addWidget(self.combo_diag_title, 1)
        v_diag.addLayout(row_dt)

        ed_diag = self._add_text(v_diag, "ПАТОЛОГОАНАТОМІЧНИЙ_ДІАГНОЗ", min_height=130)
        ed_diag.textChanged.connect(self._update_char_counter)
        layout.addWidget(grp_diag)

        # --- Група 4: Клініко-патологоанатомічний епікриз ---
        grp_epic = QGroupBox("Клініко-патологоанатомічний епікриз")
        v_epic = QVBoxLayout(grp_epic)
        ed_epic = self._add_text(v_epic, "КП_ЕПІКРИЗ", min_height=220)
        ed_epic.textChanged.connect(self._update_char_counter)

        self.lbl_char_limit = QLabel("")
        self.lbl_char_limit.setWordWrap(True)
        v_epic.addWidget(self.lbl_char_limit)
        layout.addWidget(grp_epic)

        # --- Група 5: Підписи ---
        grp_sig = QGroupBox("Підписи")
        f_sig = QFormLayout(grp_sig)
        f_sig.setVerticalSpacing(6)
        self._add_line(f_sig, "ПАТОЛОГОАНАТОМ", "Лікар-патологоанатом:")
        self._add_line(f_sig, "ЗАВ_ВІДДІЛЕННЯ", "Зав. Патологоанатомічного відділення:")
        self.chk_head_sig = QCheckBox("Додати підпис завідувача відділення в документ")
        self.chk_head_sig.setChecked(True)
        self.chk_head_sig.stateChanged.connect(self._on_option_changed)
        f_sig.addRow("", self.chk_head_sig)
        layout.addWidget(grp_sig)

        # Кнопки дій (закріплені внизу поза scroll)
        btn_bar = QWidget()
        btn_row = QHBoxLayout(btn_bar)
        btn_row.setContentsMargins(14, 8, 14, 8)
        self.btn_generate = QPushButton("Сформувати епікриз DOCX")
        self.btn_generate.setObjectName("primaryBtn")
        self.btn_generate.clicked.connect(self._on_generate)
        btn_row.addWidget(self.btn_generate)

        self.btn_open = QPushButton("Відкрити епікриз")
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(self._on_open)
        btn_row.addWidget(self.btn_open)
        btn_row.addStretch(1)
        outer.addWidget(btn_bar)

        self._update_char_counter()

    def _add_line(self, form: QFormLayout, tag: str, label: str) -> SmartLineEdit:
        w = SmartLineEdit()
        w.textChanged.connect(lambda txt, t=tag: self._on_field_changed(t, txt))
        form.addRow(label, w)
        self._widgets[tag] = w
        return w

    def _add_text(self, vlay: QVBoxLayout, tag: str, min_height: int) -> SmartPlainTextEdit:
        w = SmartPlainTextEdit()
        w.setTabChangesFocus(True)
        w.setMinimumHeight(min_height)
        w.textChanged.connect(lambda t=tag, ed=w: self._on_field_changed(t, ed.toPlainText()))
        vlay.addWidget(w)
        self._widgets[tag] = w
        return w

    def _on_field_changed(self, tag: str, value: str) -> None:
        if self._syncing:
            return
        self.field_edited.emit(tag, value)
        self.changed.emit()

    def _on_option_changed(self) -> None:
        if not self._syncing:
            self.changed.emit()
            self._update_char_counter()

    def sync_field_from_protocol(self, tag: str, value: str) -> None:
        w = self._widgets.get(tag)
        if w is None:
            return
        self._syncing = True
        try:
            if isinstance(w, QLineEdit):
                if w.text() != value:
                    w.setText(value)
            elif isinstance(w, QPlainTextEdit):
                if w.toPlainText() != value:
                    w.setPlainText(value)
        finally:
            self._syncing = False
        if tag in SYNCED_TEXT_TAGS:
            self._update_char_counter()

    def sync_all_from_protocol(self) -> None:
        vals = self._get_protocol_values()
        self._syncing = True
        try:
            for tag, w in self._widgets.items():
                val = str(vals.get(tag, ""))
                if isinstance(w, QLineEdit):
                    if w.text() != val:
                        w.setText(val)
                elif isinstance(w, QPlainTextEdit):
                    if w.toPlainText() != val:
                        w.setPlainText(val)
        finally:
            self._syncing = False
        self._update_char_counter()

    def _update_char_counter(self) -> None:
        w_diag = self._widgets.get("ПАТОЛОГОАНАТОМІЧНИЙ_ДІАГНОЗ")
        w_epic = self._widgets.get("КП_ЕПІКРИЗ")
        diag_txt = w_diag.toPlainText() if isinstance(w_diag, QPlainTextEdit) else ""
        epic_txt = w_epic.toPlainText() if isinstance(w_epic, QPlainTextEdit) else ""
        raw_len, eff_len = estimate_one_page_chars(diag_txt, epic_txt)

        if eff_len > EPICRISIS_ONE_PAGE_SOFT_LIMIT:
            self.lbl_char_limit.setStyleSheet("color: #dc2626; font-weight: bold;")
            self.lbl_char_limit.setText(
                f"Обсяг (діагноз + епікриз): {raw_len} символів (з урахуванням абзаців ≈ {eff_len} / "
                f"{EPICRISIS_ONE_PAGE_SOFT_LIMIT}) — перевищено орієнтир 1 сторінки A4 (підписи або кінець тексту можуть перейти на 2-гу сторінку)."
            )
        else:
            self.lbl_char_limit.setStyleSheet("")
            self.lbl_char_limit.setText(
                f"Обсяг (діагноз + епікриз): {raw_len} символів (з урахуванням абзаців ≈ {eff_len} / "
                f"{EPICRISIS_ONE_PAGE_SOFT_LIMIT}) — має вміститися на 1 сторінці A4."
            )

    def get_extra_values(self) -> dict[str, str]:
        return {
            "ЕПІКРИЗ_ЗАГОЛОВОК_ДІАГНОЗУ": self.combo_diag_title.currentText(),
            "ЕПІКРИЗ_ПІДПИС_ЗАВ": "1" if self.chk_head_sig.isChecked() else "0",
        }

    def set_extra_values(self, data: dict[str, str]) -> None:
        self._syncing = True
        try:
            title = str(data.get("ЕПІКРИЗ_ЗАГОЛОВОК_ДІАГНОЗУ", ""))
            idx = self.combo_diag_title.findText(title)
            self.combo_diag_title.setCurrentIndex(idx if idx >= 0 else 0)
            self.chk_head_sig.setChecked(str(data.get("ЕПІКРИЗ_ПІДПИС_ЗАВ", "1")) != "0")
        finally:
            self._syncing = False
        self.sync_all_from_protocol()

    def _on_generate(self) -> None:
        vals = dict(self._get_protocol_values())
        vals.update(self.get_extra_values())
        # Гарантуємо актуальні значення з цієї вкладки
        for tag, w in self._widgets.items():
            if isinstance(w, QLineEdit):
                vals[tag] = w.text()
            elif isinstance(w, QPlainTextEdit):
                vals[tag] = w.toPlainText()

        num = re.sub(r"[^\w\-]+", "_", vals.get("НОМЕР_ПРОТОКОЛУ", "").strip()).strip("_")
        pib = re.sub(r'[\\/:*?"<>|]+', "", vals.get("ПІБ", "").strip())
        fname = (
            f"Епікриз №{num} - {pib}.docx"
            if (num and pib)
            else (f"Епікриз - {pib}.docx" if pib else "Епікриз.docx")
        )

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
