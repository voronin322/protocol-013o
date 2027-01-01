"""Діалог «Додати шаблон»: вибір .docx, автопошук тегів, налаштування полів."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ..models import FieldSpec, TemplateInfo
from ..template_manager import (
    add_template,
    extract_tags_from_docx,
    sanitize_template_id,
)

FIELD_TYPES = [
    ("text", "Однорядковий текст"),
    ("textarea", "Багаторядковий текст"),
    ("textarea_large", "Велике текстове поле"),
    ("choice", "Вибір зі списку"),
]


class AddTemplateDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Додати новий шаблон")
        self.resize(820, 560)
        self.created_template: TemplateInfo | None = None
        self._source_docx: Path | None = None

        layout = QVBoxLayout(self)

        # Вибір файлу .docx
        file_row = QHBoxLayout()
        self.edit_file = QLineEdit()
        self.edit_file.setReadOnly(True)
        self.edit_file.setPlaceholderText("Оберіть файл шаблону (.docx) із тегами {{...}}")
        btn_browse = QPushButton("Обрати .docx...")
        btn_browse.clicked.connect(self._browse_docx)
        file_row.addWidget(self.edit_file, 1)
        file_row.addWidget(btn_browse)
        layout.addLayout(file_row)

        # Назва і папка шаблону
        form = QFormLayout()
        self.edit_name = QLineEdit()
        self.edit_name.setPlaceholderText("Наприклад: Форма № 013/о (дитяча)")
        self.edit_id = QLineEdit()
        self.edit_id.setPlaceholderText("Назва папки в templates/, напр. form_013o_child")
        self.edit_version = QLineEdit("1.0.0")
        form.addRow("Назва шаблону:", self.edit_name)
        form.addRow("Ідентифікатор (папка):", self.edit_id)
        form.addRow("Версія:", self.edit_version)
        layout.addLayout(form)

        self.lbl_info = QLabel("Після вибору .docx програма автоматично знайде всі теги {{...}}.")
        self.lbl_info.setWordWrap(True)
        layout.addWidget(self.lbl_info)

        # Таблиця полів
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Тег", "Підпис у формі", "Тип поля", "Вкладка"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        layout.addWidget(self.table, 1)

        # Кнопки
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_cancel = QPushButton("Скасувати")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("Зберегти шаблон")
        btn_save.setDefault(True)
        btn_save.clicked.connect(self._save_template)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_save)
        layout.addLayout(btn_row)

    def _browse_docx(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "Оберіть файл шаблону DOCX",
            "",
            "Документи Word (*.docx)",
        )
        if not path_str:
            return
        path = Path(path_str)
        self._source_docx = path
        self.edit_file.setText(str(path))
        if not self.edit_name.text().strip():
            self.edit_name.setText(path.stem)
        if not self.edit_id.text().strip():
            self.edit_id.setText(sanitize_template_id(path.stem))

        try:
            tags, invalid = extract_tags_from_docx(path)
        except Exception as exc:
            QMessageBox.critical(self, "Помилка читання DOCX", f"Не вдалося прочитати файл:\n{exc}")
            return

        self.table.setRowCount(0)
        for tag in tags:
            row = self.table.rowCount()
            self.table.insertRow(row)

            item_tag = QTableWidgetItem(tag)
            item_tag.setFlags(item_tag.flags() & ~item_tag.flags().ItemIsEditable)
            self.table.setItem(row, 0, item_tag)

            pretty_label = tag.replace("_", " ").capitalize()
            self.table.setItem(row, 1, QTableWidgetItem(pretty_label))

            combo = QComboBox()
            for code, title in FIELD_TYPES:
                combo.addItem(title, code)
            self.table.setCellWidget(row, 2, combo)

            self.table.setItem(row, 3, QTableWidgetItem("Загальне"))

        msg = f"Знайдено валідних тегів: {len(tags)}."
        if invalid:
            msg += (
                f" Увага: знайдено некоректні теги ({', '.join(invalid)}) — "
                "вони містять «№», пробіли або недозволені символи і не працюватимуть у docxtpl."
            )
        self.lbl_info.setText(msg)

    def _save_template(self) -> None:
        if self._source_docx is None or not self._source_docx.exists():
            QMessageBox.warning(self, "Не обрано файл", "Будь ласка, оберіть файл шаблону .docx.")
            return
        name = self.edit_name.text().strip()
        tid = sanitize_template_id(self.edit_id.text().strip() or name)
        if not name:
            QMessageBox.warning(self, "Не вказано назву", "Вкажіть назву шаблону.")
            return

        fields: list[FieldSpec] = []
        tab_orders: dict[str, int] = {}
        for row in range(self.table.rowCount()):
            tag = self.table.item(row, 0).text().strip()
            label = (self.table.item(row, 1).text().strip() if self.table.item(row, 1) else "") or tag
            combo = self.table.cellWidget(row, 2)
            ftype = combo.currentData() if isinstance(combo, QComboBox) else "text"
            tab = (self.table.item(row, 3).text().strip() if self.table.item(row, 3) else "") or "Загальне"
            tab_orders[tab] = tab_orders.get(tab, 0) + 1
            fields.append(
                FieldSpec(
                    tag=tag,
                    label=label,
                    field_type=ftype,
                    tab=tab,
                    order=tab_orders[tab],
                )
            )

        try:
            self.created_template = add_template(
                template_id=tid,
                display_name=name,
                source_docx=self._source_docx,
                fields=fields,
                version=self.edit_version.text().strip() or "1.0.0",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Помилка збереження", f"Не вдалося зберегти шаблон:\n{exc}")
            return

        QMessageBox.information(
            self,
            "Шаблон додано",
            f"Шаблон «{self.created_template.name}» збережено у папку templates\\{self.created_template.template_id}.",
        )
        self.accept()
