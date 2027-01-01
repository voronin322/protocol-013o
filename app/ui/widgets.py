"""Спеціалізовані віджети:
- NoWheelComboBox (не перехоплює прокрутку сторінки колесом миші);
- SmartPlainTextEdit / SmartLineEdit (очищення лапок Google Таблиць при вставці);
- ChecklistWidget (галочки для підкреслення причин розбіжності у блоці 18);
- SnippetFieldWidget (панель спільних та особистих заготовок біля великих полів).
"""

from __future__ import annotations

from PySide6.QtCore import QMimeData, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..snippets import (
    Snippet,
    add_personal_snippet,
    delete_personal_snippet,
    get_snippets_for_field,
    update_personal_snippet,
)
from ..text_utils import clean_spreadsheet_paste


class NoWheelComboBox(QComboBox):
    """QComboBox, який ігнорує колесо миші, щоб не заважати прокручуванню сторінки."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, event) -> None:
        event.ignore()


class SmartPlainTextEdit(QPlainTextEdit):
    """QPlainTextEdit, що прибирає зайві обгорткові лапки Google Таблиць під час вставки."""

    def insertFromMimeData(self, source: QMimeData) -> None:
        if source and source.hasText():
            cleaned = clean_spreadsheet_paste(source.text())
            self.insertPlainText(cleaned)
        else:
            super().insertFromMimeData(source)


class SmartLineEdit(QLineEdit):
    """QLineEdit, що прибирає зайві обгорткові лапки Google Таблиць під час вставки."""

    def paste(self) -> None:
        cb = QApplication.clipboard()
        if cb is not None:
            raw = cb.text()
            cleaned = clean_spreadsheet_paste(raw)
            if cleaned != raw:
                self.insert(cleaned)
                return
        super().paste()


class ChecklistWidget(QWidget):
    """Список чекбоксів (наприклад, для підкреслення причин розбіжності 1–6 у блоці 18)."""

    changed = Signal()

    def __init__(self, options: list[str], parent=None) -> None:
        super().__init__(parent)
        self._boxes: list[tuple[str, QCheckBox]] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(4)

        for idx, opt in enumerate(options, start=1):
            if ":" in opt:
                code, text = opt.split(":", 1)
                code = code.strip()
                text = text.strip()
            else:
                code = str(idx)
                text = opt.strip()
            cb = QCheckBox(text)
            cb.stateChanged.connect(lambda _s: self.changed.emit())
            layout.addWidget(cb)
            self._boxes.append((code, cb))

    def value(self) -> str:
        return ",".join(code for code, cb in self._boxes if cb.isChecked())

    def set_value(self, raw: str) -> None:
        selected = {x.strip() for x in (raw or "").split(",") if x.strip()}
        for code, cb in self._boxes:
            cb.blockSignals(True)
            cb.setChecked(code in selected)
            cb.blockSignals(False)


class SnippetEditorDialog(QDialog):
    """Діалог створення/редагування особистої заготовки з нагадуванням про дані пацієнта."""

    def __init__(self, title: str, text: str, dialog_title: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(dialog_title)
        self.resize(620, 420)

        layout = QVBoxLayout(self)

        reminder = QLabel(
            "<b>Увага:</b> перед збереженням заготовки переконайтеся, що з тексту "
            "прибрано ПІБ, дати та інші персональні дані пацієнта. "
            "Особисті заготовки зберігаються лише на цьому комп’ютері й нікуди не надсилаються."
        )
        reminder.setWordWrap(True)
        layout.addWidget(reminder)

        form = QFormLayout()
        self.edit_title = QLineEdit(title)
        self.edit_title.setPlaceholderText("Наприклад: Пневмонія")
        form.addRow("Назва заготовки:", self.edit_title)
        layout.addLayout(form)

        self.edit_text = SmartPlainTextEdit()
        self.edit_text.setPlainText(text)
        layout.addWidget(self.edit_text, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_cancel = QPushButton("Скасувати")
        btn_cancel.clicked.connect(self.reject)
        btn_ok = QPushButton("Зберегти")
        btn_ok.setObjectName("primaryBtn")
        btn_ok.setDefault(True)
        btn_ok.clicked.connect(self._on_save)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_ok)
        layout.addLayout(btn_row)

    def _on_save(self) -> None:
        if not self.edit_title.text().strip():
            QMessageBox.warning(self, "Не вказано назву", "Введіть назву заготовки.")
            return
        if not self.edit_text.toPlainText().strip():
            QMessageBox.warning(self, "Порожній текст", "Текст заготовки не може бути порожнім.")
            return
        self.accept()

    def get_data(self) -> tuple[str, str]:
        return self.edit_title.text().strip(), self.edit_text.toPlainText()


class SnippetFieldWidget(QWidget):
    """Панель заготовок + багаторядкове поле введення SmartPlainTextEdit."""

    def __init__(self, field_tag: str, min_height: int = 100, placeholder: str = "", parent=None) -> None:
        super().__init__(parent)
        self.field_tag = field_tag
        self._snippets: list[Snippet] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        bar = QHBoxLayout()
        bar.setSpacing(4)

        self.edit_search = QLineEdit()
        self.edit_search.setPlaceholderText("Пошук заготовки...")
        self.edit_search.setMaximumWidth(170)
        self.edit_search.textChanged.connect(self.refresh_snippets)
        bar.addWidget(self.edit_search)

        self.combo_snippets = NoWheelComboBox()
        self.combo_snippets.setMinimumWidth(200)
        self.combo_snippets.activated.connect(self._on_combo_activated)
        bar.addWidget(self.combo_snippets, 1)

        self.btn_save = QPushButton("Зберегти як заготовку")
        self.btn_save.clicked.connect(self._on_save_as_snippet)
        bar.addWidget(self.btn_save)

        self.btn_edit = QPushButton("Редагувати")
        self.btn_edit.clicked.connect(self._on_edit_snippet)
        bar.addWidget(self.btn_edit)

        self.btn_delete = QPushButton("Видалити")
        self.btn_delete.clicked.connect(self._on_delete_snippet)
        bar.addWidget(self.btn_delete)

        layout.addLayout(bar)

        self.editor = SmartPlainTextEdit()
        self.editor.setTabChangesFocus(True)
        self.editor.setMinimumHeight(min_height)
        if placeholder:
            self.editor.setPlaceholderText(placeholder)
        layout.addWidget(self.editor)

        self.refresh_snippets()

    def refresh_snippets(self) -> None:
        query = self.edit_search.text()
        self._snippets = get_snippets_for_field(self.field_tag, query)
        self.combo_snippets.blockSignals(True)
        self.combo_snippets.clear()
        if not self._snippets:
            self.combo_snippets.addItem("— Заготовки відсутні —", None)
        else:
            self.combo_snippets.addItem(f"— Обрати заготовку ({len(self._snippets)}) —", None)
            for sn in self._snippets:
                badge = "Особиста" if sn.scope == "personal" else "Спільна"
                self.combo_snippets.addItem(f"{sn.title} [{badge}]", sn.snippet_id)
        self.combo_snippets.blockSignals(False)

    def _current_snippet(self) -> Snippet | None:
        sid = self.combo_snippets.currentData()
        if not sid:
            return None
        for sn in self._snippets:
            if sn.snippet_id == sid:
                return sn
        return None

    def _on_combo_activated(self, index: int) -> None:
        sn = self._current_snippet()
        if sn is None:
            return
        existing = self.editor.toPlainText()
        if existing.strip():
            box = QMessageBox(self)
            box.setWindowTitle("Поле вже заповнене")
            box.setText(f"Вставити заготовку «{sn.title}» у це поле?")
            btn_replace = box.addButton("Замінити", QMessageBox.AcceptRole)
            btn_append = box.addButton("Додати в кінець", QMessageBox.ActionRole)
            box.addButton("Скасувати", QMessageBox.RejectRole)
            box.exec()
            clicked = box.clickedButton()
            if clicked == btn_replace:
                self.editor.setPlainText(sn.text)
            elif clicked == btn_append:
                sep = "\n" if not existing.endswith("\n") else ""
                self.editor.setPlainText(existing + sep + sn.text)
        else:
            self.editor.setPlainText(sn.text)

    def _on_save_as_snippet(self) -> None:
        current_text = self.editor.toPlainText()
        dlg = SnippetEditorDialog(
            title="",
            text=current_text,
            dialog_title="Зберегти як особисту заготовку",
            parent=self,
        )
        if dlg.exec() == QDialog.Accepted:
            title, text = dlg.get_data()
            add_personal_snippet(self.field_tag, title, text)
            self.refresh_snippets()

    def _on_edit_snippet(self) -> None:
        sn = self._current_snippet()
        if sn is None:
            QMessageBox.information(self, "Оберіть заготовку", "Спочатку оберіть заготовку у списку.")
            return
        if sn.scope == "shared":
            ans = QMessageBox.question(
                self,
                "Спільна заготовка",
                "Спільні заготовки оновлюються з GitHub і не редагуються напряму.\n"
                "Створити особисту копію цієї заготовки для редагування?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                return
            dlg = SnippetEditorDialog(
                title=sn.title + " (моя)",
                text=sn.text,
                dialog_title="Зберегти особисту копію заготовки",
                parent=self,
            )
            if dlg.exec() == QDialog.Accepted:
                title, text = dlg.get_data()
                add_personal_snippet(self.field_tag, title, text)
                self.refresh_snippets()
            return

        dlg = SnippetEditorDialog(
            title=sn.title,
            text=sn.text,
            dialog_title="Редагувати особисту заготовку",
            parent=self,
        )
        if dlg.exec() == QDialog.Accepted:
            title, text = dlg.get_data()
            update_personal_snippet(sn.snippet_id, title, text)
            self.refresh_snippets()

    def _on_delete_snippet(self) -> None:
        sn = self._current_snippet()
        if sn is None:
            QMessageBox.information(self, "Оберіть заготовку", "Спочатку оберіть заготовку у списку.")
            return
        if sn.scope == "shared":
            QMessageBox.information(
                self,
                "Спільна заготовка",
                "Спільну заготовку з GitHub не можна видалити локально.",
            )
            return
        ans = QMessageBox.question(
            self,
            "Видалити заготовку",
            f"Видалити особисту заготовку «{sn.title}»?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if ans == QMessageBox.Yes:
            delete_personal_snippet(sn.snippet_id)
            self.refresh_snippets()
