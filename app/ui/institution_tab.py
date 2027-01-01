"""Вкладка «Заклад»: профілі закладів охорони здоров'я (міністерство, назва, адреса, ЄДРПОУ)."""

from __future__ import annotations

import uuid

from PySide6.QtCore import Signal
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtCore import QRegularExpression
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..institutions import Institution, load_institutions, save_institutions


class InstitutionTab(QWidget):
    institution_changed = Signal(str)  # inst_id

    def __init__(self, selected_id: str = "", parent=None) -> None:
        super().__init__(parent)
        self.institutions: list[Institution] = load_institutions()
        self._loading = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        info = QLabel(
            "Реквізити закладу охорони здоров’я зберігаються локально в профілі користувача "
            "та автоматично підставляються в шапку протоколу (включно з 8 клітинками ЄДРПОУ). "
            "Можна зберегти кілька закладів і перемикатися між ними."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        # Вибір закладу
        sel_row = QHBoxLayout()
        sel_row.addWidget(QLabel("Активний заклад:"))
        self.combo = QComboBox()
        self.combo.currentIndexChanged.connect(self._on_selected)
        sel_row.addWidget(self.combo, 1)

        btn_add = QPushButton("Додати новий")
        btn_add.clicked.connect(self._on_add)
        sel_row.addWidget(btn_add)

        btn_del = QPushButton("Видалити")
        btn_del.clicked.connect(self._on_delete)
        sel_row.addWidget(btn_del)
        layout.addLayout(sel_row)

        # Поля закладу
        form = QFormLayout()
        form.setVerticalSpacing(10)

        self.edit_ministry = QLineEdit()
        self.edit_ministry.setPlaceholderText("Наприклад: Міністерство охорони здоров'я України")
        form.addRow("Міністерство / орган управління:", self.edit_ministry)

        self.edit_name = QLineEdit()
        self.edit_name.setPlaceholderText("Повне найменування закладу охорони здоров'я")
        form.addRow("Назва закладу:", self.edit_name)

        self.edit_address = QLineEdit()
        self.edit_address.setPlaceholderText("Повна поштова адреса")
        form.addRow("Адреса:", self.edit_address)

        self.edit_edrpou = QLineEdit()
        self.edit_edrpou.setMaxLength(8)
        self.edit_edrpou.setPlaceholderText("8 цифр, напр. 02011976")
        self.edit_edrpou.setValidator(QRegularExpressionValidator(QRegularExpression(r"^\d{0,8}$")))
        self.edit_edrpou.textChanged.connect(self._update_edrpou_preview)
        form.addRow("Код за ЄДРПОУ (8 цифр):", self.edit_edrpou)

        self.lbl_edrpou_cells = QLabel("")
        self.lbl_edrpou_cells.setObjectName("mutedLabel")
        form.addRow("Клітинки у бланку:", self.lbl_edrpou_cells)

        layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_save = QPushButton("Зберегти реквізити закладу")
        btn_save.setObjectName("primaryBtn")
        btn_save.clicked.connect(self._on_save)
        btn_row.addWidget(btn_save)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)
        layout.addStretch(1)

        self._populate_combo(selected_id)

    def _populate_combo(self, select_id: str = "") -> None:
        self._loading = True
        self.combo.clear()
        idx_to_select = 0
        for i, inst in enumerate(self.institutions):
            label = inst.name.strip() or f"Заклад #{i + 1}"
            if inst.edrpou:
                label += f" (ЄДРПОУ {inst.edrpou})"
            self.combo.addItem(label, inst.inst_id)
            if select_id and inst.inst_id == select_id:
                idx_to_select = i
        self.combo.setCurrentIndex(idx_to_select)
        self._loading = False
        self._load_current_into_fields()

    def _load_current_into_fields(self) -> None:
        inst = self.current_institution()
        if inst is None:
            return
        self.edit_ministry.setText(inst.ministry)
        self.edit_name.setText(inst.name)
        self.edit_address.setText(inst.address)
        self.edit_edrpou.setText(inst.edrpou)
        self._update_edrpou_preview(inst.edrpou)

    def _update_edrpou_preview(self, text: str) -> None:
        digits = "".join(ch for ch in text if ch.isdigit())[:8]
        cells = [digits[i] if i < len(digits) else "_" for i in range(8)]
        self.lbl_edrpou_cells.setText("  ".join(f"[{c}]" for c in cells))

    def _on_selected(self, index: int) -> None:
        if self._loading or index < 0:
            return
        self._load_current_into_fields()
        inst = self.current_institution()
        if inst:
            self.institution_changed.emit(inst.inst_id)

    def current_institution(self) -> Institution | None:
        idx = self.combo.currentIndex()
        if 0 <= idx < len(self.institutions):
            return self.institutions[idx]
        return self.institutions[0] if self.institutions else None

    def get_current_context(self) -> dict[str, str]:
        """Повертає актуальні значення полів вкладки (навіть якщо ще не натиснуто «Зберегти»)."""
        temp = Institution(
            inst_id="active",
            ministry=self.edit_ministry.text().strip(),
            name=self.edit_name.text().strip(),
            address=self.edit_address.text().strip(),
            edrpou=self.edit_edrpou.text().strip(),
        )
        return temp.to_template_context()

    def _on_save(self) -> None:
        inst = self.current_institution()
        if inst is None:
            return
        edrpou = self.edit_edrpou.text().strip()
        if edrpou and len(edrpou) != 8:
            QMessageBox.warning(
                self,
                "Перевірте ЄДРПОУ",
                "Код ЄДРПОУ має містити рівно 8 цифр (або залиште порожнім).",
            )
            return
        inst.ministry = self.edit_ministry.text().strip()
        inst.name = self.edit_name.text().strip()
        inst.address = self.edit_address.text().strip()
        inst.edrpou = edrpou
        save_institutions(self.institutions)
        self._populate_combo(inst.inst_id)
        self.institution_changed.emit(inst.inst_id)
        QMessageBox.information(self, "Збережено", "Реквізити закладу збережено.")

    def _on_add(self) -> None:
        new_inst = Institution(
            inst_id=uuid.uuid4().hex[:8],
            ministry="Міністерство охорони здоров'я України",
            name="Новий заклад охорони здоров'я",
            address="",
            edrpou="",
        )
        self.institutions.append(new_inst)
        save_institutions(self.institutions)
        self._populate_combo(new_inst.inst_id)
        self.institution_changed.emit(new_inst.inst_id)
        self.edit_name.setFocus()
        self.edit_name.selectAll()

    def _on_delete(self) -> None:
        if len(self.institutions) <= 1:
            QMessageBox.information(
                self,
                "Неможливо видалити",
                "Має залишитися принаймні один заклад. Ви можете відредагувати поточний.",
            )
            return
        inst = self.current_institution()
        if inst is None:
            return
        ans = QMessageBox.question(
            self,
            "Видалити заклад",
            f"Видалити заклад «{inst.name}»?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if ans == QMessageBox.Yes:
            self.institutions = [x for x in self.institutions if x.inst_id != inst.inst_id]
            save_institutions(self.institutions)
            self._populate_combo()
            cur = self.current_institution()
            if cur:
                self.institution_changed.emit(cur.inst_id)
