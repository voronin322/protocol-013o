"""Головне вікно програми (PySide6, версія 2.1.0)."""

from __future__ import annotations

import json
import os
import re
import webbrowser
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QTextEdit,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_VERSION
from ..models import AppSettings, FieldSpec, TemplateInfo
from ..paths import autosave_dir
from ..renderer import render_protocol_with_page_count
from ..template_manager import list_templates
from ..updater import (
    ReleaseInfo,
    check_app_release,
    download_installer,
    launch_silent_self_update,
    update_templates_from_manifest,
)
from ..validators import calculate_bed_days, validate_protocol
from .about_dialog import AboutDialog
from .epicrisis_tab import ALL_SYNCED_TAGS, EpicrisisHistoryTab, estimate_one_page_chars, EPICRISIS_ONE_PAGE_SOFT_LIMIT
from .institution_tab import InstitutionTab
from .instruction_dialog import InstructionDialog
from .themes import apply_theme
from .update_dialog import UpdateDialog
from .warnings_dialog import WarningsDialog
from .widgets import (
    ChecklistWidget,
    NoWheelComboBox,
    SmartLineEdit,
    SnippetFieldWidget,
)


class AppEventFilter(QObject):
    """Глобальний фільтр подій:
    1) Ctrl+C/V/X/Z/Y/A працюють у будь-якій розкладці (включно з українською).
    2) Колесо миші над будь-яким QComboBox НЕ змінює його значення, а прокручує сторінку.
    """

    VK_MAP = {
        0x43: "copy",
        0x56: "paste",
        0x58: "cut",
        0x5A: "undo",
        0x59: "redo",
        0x41: "selectAll",
    }

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        etype = event.type()
        if etype == QEvent.Wheel and isinstance(obj, QComboBox):
            event.ignore()
            return True

        if etype != QEvent.KeyPress or not isinstance(event, QKeyEvent):
            return False
        mods = event.modifiers()
        if not (mods & Qt.ControlModifier) or (mods & Qt.AltModifier):
            return False
        if event.key() in (Qt.Key_C, Qt.Key_V, Qt.Key_X, Qt.Key_Z, Qt.Key_Y, Qt.Key_A):
            return False

        action = self.VK_MAP.get(event.nativeVirtualKey())
        if not action:
            return False

        widget = QApplication.focusWidget()
        if isinstance(widget, QComboBox) and widget.isEditable():
            widget = widget.lineEdit()

        if isinstance(widget, (QLineEdit, QPlainTextEdit, QTextEdit)):
            if action == "undo" and (mods & Qt.ShiftModifier):
                action = "redo"
            method = getattr(widget, action, None)
            if callable(method):
                method()
                return True
        return False


class InstallerDownloadWorker(QThread):
    progress = Signal(int, int)
    finished_ok = Signal(object)  # Path
    failed = Signal(str)

    def __init__(self, url: str, parent=None) -> None:
        super().__init__(parent)
        self.url = url

    def run(self) -> None:
        try:
            path = download_installer(self.url, progress_callback=self.progress.emit)
            self.finished_ok.emit(path)
        except Exception as exc:
            self.failed.emit(str(exc))


class BackgroundUpdateWorker(QThread):
    """Фонова перевірка оновлень при запуску (без git, по HTTPS, без токенів)."""

    content_updated = Signal(list)
    release_available = Signal(object)

    def __init__(self, manifest_url: str, github_repo: str, parent=None) -> None:
        super().__init__(parent)
        self.manifest_url = manifest_url
        self.github_repo = github_repo

    def run(self) -> None:
        if self.manifest_url:
            res = update_templates_from_manifest(self.manifest_url, force=False, timeout=8)
            if res.updated:
                self.content_updated.emit(res.updated)
        if self.github_repo:
            rel = check_app_release(self.github_repo, APP_VERSION, timeout=6)
            if rel is not None:
                self.release_available.emit(rel)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1160, 810)

        self.settings = AppSettings.load()
        self.templates: list[TemplateInfo] = []
        self.current_template: TemplateInfo | None = None
        self.field_widgets: dict[str, QWidget] = {}
        self.snippet_widgets: list[SnippetFieldWidget] = []
        self.last_output_path: Path | None = None
        self._bed_days_manual = False
        self._loading_values = False
        self._bg_worker: BackgroundUpdateWorker | None = None

        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.setInterval(1500)
        self._autosave_timer.timeout.connect(self._save_autosave)

        self._build_ui()
        self._apply_current_theme()
        self._reload_templates(select_id=self.settings.last_template_id)

        QTimer.singleShot(400, self._start_background_update_check)

    def _build_ui(self) -> None:
        toolbar = QToolBar("Основна панель")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self.btn_new = QPushButton("Новий")
        self.btn_new.clicked.connect(self._on_new)
        toolbar.addWidget(self.btn_new)

        self.btn_save_draft = QPushButton("Зберегти чернетку")
        self.btn_save_draft.clicked.connect(self._on_save_draft)
        toolbar.addWidget(self.btn_save_draft)

        self.btn_open_draft = QPushButton("Відкрити чернетку")
        self.btn_open_draft.clicked.connect(self._on_open_draft)
        toolbar.addWidget(self.btn_open_draft)

        toolbar.addSeparator()

        self.btn_generate = QPushButton("Сформувати DOCX")
        self.btn_generate.setObjectName("primaryBtn")
        self.btn_generate.clicked.connect(self._on_generate_docx)
        toolbar.addWidget(self.btn_generate)

        self.btn_open_result = QPushButton("Відкрити результат")
        self.btn_open_result.setEnabled(False)
        self.btn_open_result.clicked.connect(self._on_open_result)
        toolbar.addWidget(self.btn_open_result)

        toolbar.addSeparator()

        self.btn_instruction = QPushButton("Інструкція 013/о")
        self.btn_instruction.clicked.connect(self._on_instruction)
        toolbar.addWidget(self.btn_instruction)

        self.btn_update_tpl = QPushButton("Оновити")
        self.btn_update_tpl.clicked.connect(self._on_update_templates)
        toolbar.addWidget(self.btn_update_tpl)

        toolbar.addSeparator()

        self.btn_theme = QPushButton()
        self.btn_theme.clicked.connect(self._toggle_theme)
        toolbar.addWidget(self.btn_theme)

        self.btn_about = QPushButton("Про програму")
        self.btn_about.clicked.connect(self._on_about)
        toolbar.addWidget(self.btn_about)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(10, 8, 10, 8)

        self.tpl_bar = QWidget()
        tpl_row = QHBoxLayout(self.tpl_bar)
        tpl_row.setContentsMargins(0, 0, 0, 0)
        tpl_row.addWidget(QLabel("Шаблон:"))
        self.combo_templates = NoWheelComboBox()
        self.combo_templates.currentIndexChanged.connect(self._on_template_changed)
        tpl_row.addWidget(self.combo_templates, 1)
        main_layout.addWidget(self.tpl_bar)

        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(self._on_tab_changed)
        main_layout.addWidget(self.tabs, 1)

        # Постійні вкладки: «Епікриз в історію» та «Заклад»
        self.epicrisis_tab = EpicrisisHistoryTab(
            get_protocol_values=self.get_values,
            get_export_dir=lambda: self.settings.last_export_dir,
            set_export_dir=self._update_export_dir,
        )
        self.epicrisis_tab.changed.connect(self._schedule_autosave)
        self.epicrisis_tab.field_edited.connect(self._on_epicrisis_field_edited)

        self.institution_tab = InstitutionTab(selected_id=self.settings.selected_institution_id)
        self.institution_tab.institution_changed.connect(self._on_institution_changed)

        self.statusBar().showMessage("Готово до роботи (офлайн-режим).")
        self.lbl_app_ver = QLabel(f"v{APP_VERSION}  ")
        self.lbl_app_ver.setObjectName("mutedLabel")
        self.statusBar().addPermanentWidget(self.lbl_app_ver)

    def _update_export_dir(self, folder: str) -> None:
        self.settings.last_export_dir = folder
        self.settings.save()

    def _on_tab_changed(self, index: int) -> None:
        if self.tabs.widget(index) is self.epicrisis_tab:
            self.epicrisis_tab.sync_all_from_protocol()

    # --- Тема ---

    def _apply_current_theme(self) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, self.settings.theme)
        self.btn_theme.setText("Світла тема" if self.settings.theme == "dark" else "Темна тема")

    def _toggle_theme(self) -> None:
        self.settings.theme = "light" if self.settings.theme == "dark" else "dark"
        self.settings.save()
        self._apply_current_theme()

    # --- Фонове оновлення ---

    def _start_background_update_check(self) -> None:
        if not (self.settings.manifest_url or self.settings.github_repo):
            return
        self._bg_worker = BackgroundUpdateWorker(
            self.settings.manifest_url,
            self.settings.github_repo,
            parent=self,
        )
        self._bg_worker.content_updated.connect(self._on_bg_content_updated)
        self._bg_worker.release_available.connect(self._on_bg_release_available)
        self._bg_worker.start()

    def _on_bg_content_updated(self, items: list[str]) -> None:
        for sw in self.snippet_widgets:
            sw.refresh_snippets()
        self.statusBar().showMessage("Фоново оновлено: " + "; ".join(items))

    def _on_bg_release_available(self, rel: ReleaseInfo) -> None:
        self._prompt_in_app_update(rel)

    def _prompt_in_app_update(self, rel: ReleaseInfo) -> None:
        ans = QMessageBox.question(
            self,
            "Доступне оновлення програми",
            f"Вийшла нова версія {APP_NAME}: v{rel.version} (поточна: v{APP_VERSION}).\n\n"
            "Оновити програму автоматично зараз? "
            "(Особисті заготовки, заклади та чернетки збережуться.)",
            QMessageBox.Yes | QMessageBox.No,
        )
        if ans != QMessageBox.Yes:
            return

        if not (rel.download_url and rel.download_url.lower().endswith(".exe")):
            webbrowser.open(rel.download_url or rel.html_url)
            return

        self._save_autosave()
        dlg = QProgressDialog(f"Завантаження оновлення v{rel.version}...", "Скасувати", 0, 100, self)
        dlg.setWindowTitle("Оновлення програми")
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        dlg.show()

        self._dl_worker = InstallerDownloadWorker(rel.download_url, parent=self)

        def on_prog(done: int, total: int) -> None:
            if total > 0:
                dlg.setMaximum(100)
                dlg.setValue(int(done * 100 / total))
            else:
                dlg.setMaximum(0)

        def on_ok(installer_path: Path) -> None:
            dlg.close()
            try:
                launch_silent_self_update(installer_path)
                QApplication.quit()
            except Exception as exc:
                QMessageBox.critical(self, "Помилка оновлення", f"Не вдалося запустити оновлення:\n{exc}")

        def on_fail(err: str) -> None:
            dlg.close()
            QMessageBox.warning(
                self,
                "Помилка завантаження",
                f"Не вдалося завантажити оновлення:\n{err}\n\nВи можете завантажити його вручну зі сторінки релізу.",
            )

        self._dl_worker.progress.connect(on_prog)
        self._dl_worker.finished_ok.connect(on_ok)
        self._dl_worker.failed.connect(on_fail)
        dlg.canceled.connect(self._dl_worker.terminate)
        self._dl_worker.start()

    # --- Заклад ---

    def _on_institution_changed(self, inst_id: str) -> None:
        self.settings.selected_institution_id = inst_id
        self.settings.save()

    # --- Шаблони ---

    def _reload_templates(self, select_id: str | None = None) -> None:
        self.templates = list_templates()
        self.combo_templates.blockSignals(True)
        self.combo_templates.clear()
        selected_idx = 0
        for idx, tpl in enumerate(self.templates):
            self.combo_templates.addItem(tpl.name, tpl.template_id)
            if select_id and tpl.template_id == select_id:
                selected_idx = idx
        self.combo_templates.blockSignals(False)
        # Ховаємо рядок вибору шаблону, якщо шаблон лише один (чистіший інтерфейс)
        self.tpl_bar.setVisible(len(self.templates) > 1)

        if self.templates:
            self.combo_templates.setCurrentIndex(selected_idx)
            self._load_template(self.templates[selected_idx])
        else:
            self.current_template = None
            self._detach_permanent_tabs()
            self.tabs.clear()
            self.field_widgets.clear()
            self.snippet_widgets.clear()
            self._attach_permanent_tabs()
            self.statusBar().showMessage("У папці templates\\ не знайдено шаблонів.")

    def _detach_permanent_tabs(self) -> None:
        for w in (self.epicrisis_tab, self.institution_tab):
            idx = self.tabs.indexOf(w)
            if idx != -1:
                self.tabs.removeTab(idx)

    def _attach_permanent_tabs(self) -> None:
        self.tabs.addTab(self.epicrisis_tab, "Епікриз в історію")
        self.tabs.addTab(self.institution_tab, "Заклад")

    def _on_template_changed(self, index: int) -> None:
        if 0 <= index < len(self.templates):
            self._save_autosave()
            tpl = self.templates[index]
            self.settings.last_template_id = tpl.template_id
            self.settings.save()
            self._load_template(tpl)

    def _load_template(self, tpl: TemplateInfo) -> None:
        self.current_template = tpl
        self._build_form_for_template(tpl)
        self._restore_autosave()

    def _build_form_for_template(self, tpl: TemplateInfo) -> None:
        self._detach_permanent_tabs()
        self.tabs.clear()
        self.field_widgets.clear()
        self.snippet_widgets.clear()
        self._bed_days_manual = False

        by_tab: dict[str, list[FieldSpec]] = {tab: [] for tab in tpl.tabs}
        for f in tpl.fields:
            by_tab.setdefault(f.tab, []).append(f)

        for tab_name in tpl.tabs:
            tab_fields = sorted(by_tab.get(tab_name, []), key=lambda x: x.order)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            container = QWidget()

            has_only_large = all(f.field_type == "textarea_large" for f in tab_fields) and bool(tab_fields)
            if has_only_large:
                vlay = QVBoxLayout(container)
                vlay.setSpacing(12)
                for f in tab_fields:
                    lbl = QLabel(f"<b>{f.label}</b>")
                    vlay.addWidget(lbl)
                    w = self._create_field_widget(f)
                    vlay.addWidget(w)
                vlay.addStretch(1)
            else:
                form = QFormLayout(container)
                form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
                form.setLabelAlignment(Qt.AlignRight | Qt.AlignTop)
                form.setVerticalSpacing(8)
                for f in tab_fields:
                    w = self._create_field_widget(f)
                    lbl = QLabel(f.label + ":")
                    lbl.setWordWrap(True)
                    lbl.setMinimumWidth(250)
                    lbl.setMaximumWidth(330)
                    form.addRow(lbl, w)

            scroll.setWidget(container)
            self.tabs.addTab(scroll, tab_name)

        self._attach_permanent_tabs()

        for trigger_tag in ("ДОСТАВЛЕНИЙ", "ДАТА_СМЕРТІ"):
            w = self.field_widgets.get(trigger_tag)
            if isinstance(w, QLineEdit):
                w.textChanged.connect(self._recalc_bed_days)
        bed_w = self.field_widgets.get("ЛІЖКО_ДНІВ")
        if isinstance(bed_w, QLineEdit):
            bed_w.textEdited.connect(self._on_bed_days_edited)

        # Двостороння синхронізація всіх спільних полів протоколу -> вкладка «Епікриз в історію»
        for tag in ALL_SYNCED_TAGS:
            w = self.field_widgets.get(tag)
            if isinstance(w, QLineEdit):
                w.textChanged.connect(lambda t, tg=tag: self.epicrisis_tab.sync_field_from_protocol(tg, t))
            elif isinstance(w, QPlainTextEdit):
                w.textChanged.connect(
                    lambda tg=tag, ed=w: self.epicrisis_tab.sync_field_from_protocol(tg, ed.toPlainText())
                )
        w_pdate = self.field_widgets.get("ДАТА_ПРОТОКОЛУ")
        if isinstance(w_pdate, QLineEdit):
            w_pdate.textEdited.connect(self._on_protocol_date_edited)

    def _create_field_widget(self, f: FieldSpec) -> QWidget:
        if f.field_type == "choice":
            w = NoWheelComboBox()
            w.setEditable(True)
            w.setMinimumWidth(180)
            if f.placeholder and w.lineEdit() is not None:
                w.lineEdit().setPlaceholderText(f.placeholder)
            w.addItem("")
            for opt in f.options:
                w.addItem(opt)
            w.currentTextChanged.connect(self._schedule_autosave)
            self.field_widgets[f.tag] = w
            return w

        if f.field_type == "checklist":
            w = ChecklistWidget(f.options)
            w.changed.connect(self._schedule_autosave)
            self.field_widgets[f.tag] = w
            return w

        if f.field_type in ("textarea", "textarea_large"):
            min_h = 210 if f.field_type == "textarea_large" else 100
            sw = SnippetFieldWidget(
                field_tag=f.tag,
                min_height=min_h,
                placeholder=f.placeholder,
            )
            sw.editor.textChanged.connect(self._schedule_autosave)
            self.field_widgets[f.tag] = sw.editor
            self.snippet_widgets.append(sw)
            if f.tag == "КП_ЕПІКРИЗ":
                lbl_cnt = QLabel("")
                sw.layout().addWidget(lbl_cnt)

                def _update_epic_counter() -> None:
                    w_diag = self.field_widgets.get("ПАТОЛОГОАНАТОМІЧНИЙ_ДІАГНОЗ")
                    diag_txt = w_diag.toPlainText() if isinstance(w_diag, QPlainTextEdit) else ""
                    epic_txt = sw.editor.toPlainText()
                    raw_len, eff_len = estimate_one_page_chars(diag_txt, epic_txt)
                    if eff_len > EPICRISIS_ONE_PAGE_SOFT_LIMIT:
                        lbl_cnt.setStyleSheet("color: #dc2626; font-weight: bold;")
                        lbl_cnt.setText(
                            f"Діагноз + епікриз: {raw_len} символів (з абзацами ≈ {eff_len} / {EPICRISIS_ONE_PAGE_SOFT_LIMIT}) — "
                            "перевищено орієнтир 1 сторінки для епікризу в історію"
                        )
                    else:
                        lbl_cnt.setStyleSheet("")
                        lbl_cnt.setText(
                            f"Діагноз + епікриз: {raw_len} символів (з абзацами ≈ {eff_len} / {EPICRISIS_ONE_PAGE_SOFT_LIMIT}) — "
                            "орієнтир на 1 сторінку в історію"
                        )

                sw.editor.textChanged.connect(_update_epic_counter)
                w_diag_existing = self.field_widgets.get("ПАТОЛОГОАНАТОМІЧНИЙ_ДІАГНОЗ")
                if isinstance(w_diag_existing, QPlainTextEdit):
                    w_diag_existing.textChanged.connect(_update_epic_counter)
                _update_epic_counter()
            return sw

        w = SmartLineEdit()
        if f.placeholder:
            w.setPlaceholderText(f.placeholder)
        w.textChanged.connect(self._schedule_autosave)
        self.field_widgets[f.tag] = w
        return w

    # --- Читання/запис значень ---

    def _get_widget_value(self, w: QWidget) -> str:
        if isinstance(w, QLineEdit):
            return w.text()
        if isinstance(w, QPlainTextEdit):
            return w.toPlainText()
        if isinstance(w, QComboBox):
            return w.currentText()
        if isinstance(w, ChecklistWidget):
            return w.value()
        return ""

    def _set_widget_value(self, w: QWidget, value: str) -> None:
        if isinstance(w, QLineEdit):
            w.setText(value)
        elif isinstance(w, QPlainTextEdit):
            w.setPlainText(value)
        elif isinstance(w, QComboBox):
            w.setCurrentText(value)
        elif isinstance(w, ChecklistWidget):
            w.set_value(value)

    def get_values(self) -> dict[str, str]:
        vals = {tag: self._get_widget_value(w) for tag, w in self.field_widgets.items()}
        vals.update(self.epicrisis_tab.get_extra_values())
        return vals

    def set_values(self, data: dict[str, str]) -> None:
        self._loading_values = True
        try:
            for tag, w in self.field_widgets.items():
                self._set_widget_value(w, str(data.get(tag, "")))
            self.epicrisis_tab.set_extra_values(data)
            bed_val = str(data.get("ЛІЖКО_ДНІВ", "")).strip()
            self._bed_days_manual = bool(bed_val)
        finally:
            self._loading_values = False

    # --- Автопідрахунок ліжко-днів ---

    def _on_epicrisis_field_edited(self, tag: str, value: str) -> None:
        w = self.field_widgets.get(tag)
        if isinstance(w, QLineEdit):
            if w.text() != value:
                w.blockSignals(True)
                w.setText(value)
                w.blockSignals(False)
        elif isinstance(w, QPlainTextEdit):
            if w.toPlainText() != value:
                w.blockSignals(True)
                w.setPlainText(value)
                w.blockSignals(False)
        if tag == "ДАТА_ПРОТОКОЛУ":
            self._on_protocol_date_edited(value)

    def _on_protocol_date_edited(self, text: str) -> None:
        """Автоматично підставляє дату протоколу в дату свідоцтва, якщо вона ще порожня."""
        w_cdate = self.field_widgets.get("СВІДОЦТВО_ДАТА")
        if isinstance(w_cdate, QLineEdit) and not w_cdate.text().strip():
            w_cdate.setText(text)

    def _on_bed_days_edited(self, text: str) -> None:
        self._bed_days_manual = bool(text.strip())

    def _recalc_bed_days(self) -> None:
        if self._loading_values or self._bed_days_manual:
            return
        w_admit = self.field_widgets.get("ДОСТАВЛЕНИЙ")
        w_death = self.field_widgets.get("ДАТА_СМЕРТІ")
        w_bed = self.field_widgets.get("ЛІЖКО_ДНІВ")
        if not (w_admit and w_death and isinstance(w_bed, QLineEdit)):
            return
        days = calculate_bed_days(
            self._get_widget_value(w_admit),
            self._get_widget_value(w_death),
        )
        if days is not None:
            w_bed.blockSignals(True)
            w_bed.setText(str(days))
            w_bed.blockSignals(False)

    # --- Автозбереження ---

    def _autosave_path(self) -> Path | None:
        if not self.current_template:
            return None
        return autosave_dir() / f"{self.current_template.template_id}.json"

    def _schedule_autosave(self) -> None:
        if not self._loading_values:
            self._autosave_timer.start()

    def _save_autosave(self) -> None:
        path = self._autosave_path()
        if path is None or self.current_template is None:
            return
        payload = {
            "template_id": self.current_template.template_id,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "values": self.get_values(),
        }
        try:
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            self.statusBar().showMessage(
                f"Чернетку автозбережено о {datetime.now().strftime('%H:%M:%S')}."
            )
        except Exception:
            pass

    def _restore_autosave(self) -> None:
        path = self._autosave_path()
        if path is None or not path.exists():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            values = payload.get("values", {})
            if isinstance(values, dict) and any(str(v).strip() for v in values.values()):
                self.set_values(values)
                self.statusBar().showMessage("Відновлено автозбережену чернетку.")
        except Exception:
            pass

    # --- Кнопки дій ---

    def _on_new(self) -> None:
        if any(v.strip() for k, v in self.get_values().items() if not k.startswith("ЕПІКРИЗ_")):
            ans = QMessageBox.question(
                self,
                "Новий протокол",
                "Очистити всі поля та почати новий протокол?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                return
        self.set_values({})
        self._bed_days_manual = False
        self.last_output_path = None
        self.btn_open_result.setEnabled(False)
        path = self._autosave_path()
        if path and path.exists():
            try:
                path.unlink()
            except Exception:
                pass
        self.statusBar().showMessage("Створено новий порожній протокол.")

    def _suggest_filename(self, ext: str) -> str:
        vals = self.get_values()
        num = re.sub(r"[^\w\-]+", "_", vals.get("НОМЕР_ПРОТОКОЛУ", "").strip()).strip("_")
        pib = re.sub(r'[\\/:*?"<>|]+', "", vals.get("ПІБ", "").strip())
        if num and pib:
            return f"Протокол №{num} - {pib}.{ext}"
        if pib:
            return f"Протокол - {pib}.{ext}"
        if num:
            return f"Протокол №{num}.{ext}"
        return f"Протокол.{ext}"

    def _on_save_draft(self) -> None:
        if not self.current_template:
            return
        default_dir = self.settings.last_draft_dir or str(Path.home() / "Documents")
        suggested = str(Path(default_dir) / self._suggest_filename("json"))
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            "Зберегти чернетку",
            suggested,
            "Чернетка протоколу (*.json)",
        )
        if not path_str:
            return
        out = Path(path_str)
        payload = {
            "template_id": self.current_template.template_id,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "values": self.get_values(),
        }
        try:
            out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            self.settings.last_draft_dir = str(out.parent)
            self.settings.save()
            self.statusBar().showMessage(f"Чернетку збережено: {out.name}")
        except Exception as exc:
            QMessageBox.critical(self, "Помилка збереження", f"Не вдалося зберегти чернетку:\n{exc}")

    def _on_open_draft(self) -> None:
        default_dir = self.settings.last_draft_dir or str(Path.home() / "Documents")
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "Відкрити чернетку",
            default_dir,
            "Чернетка протоколу (*.json)",
        )
        if not path_str:
            return
        path = Path(path_str)
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            QMessageBox.critical(self, "Помилка читання", f"Не вдалося прочитати чернетку:\n{exc}")
            return

        tpl_id = payload.get("template_id")
        if tpl_id and self.current_template and tpl_id != self.current_template.template_id:
            for idx, tpl in enumerate(self.templates):
                if tpl.template_id == tpl_id:
                    self.combo_templates.setCurrentIndex(idx)
                    break

        values = payload.get("values", payload if isinstance(payload, dict) else {})
        if isinstance(values, dict):
            self.set_values(values)
            self._save_autosave()
            self.settings.last_draft_dir = str(path.parent)
            self.settings.save()
            self.statusBar().showMessage(f"Відкрито чернетку: {path.name}")

    def _on_generate_docx(self) -> None:
        if not self.current_template:
            QMessageBox.warning(self, "Немає шаблону", "Спочатку оберіть або додайте шаблон.")
            return

        values = self.get_values()
        fields_for_check = [
            f for f in self.current_template.fields
            if f.tag not in ("СТОРІНОК", "ПРИЧИНИ_ПІДКРЕСЛЕННЯ")
        ]
        warnings = validate_protocol(fields_for_check, values)
        if warnings:
            dlg = WarningsDialog(warnings, parent=self)
            if dlg.exec() != WarningsDialog.Accepted:
                return

        default_dir = self.settings.last_export_dir or str(Path.home() / "Documents")
        suggested = str(Path(default_dir) / self._suggest_filename("docx"))
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            "Зберегти готовий протокол DOCX",
            suggested,
            "Документ Word (*.docx)",
        )
        if not path_str:
            return

        out_path = Path(path_str)
        full_context = dict(values)
        full_context.update(self.institution_tab.get_current_context())

        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.statusBar().showMessage("Формування DOCX та підрахунок сторінок через MS Word...")
        QApplication.processEvents()
        try:
            report = render_protocol_with_page_count(
                self.current_template.docx_path,
                full_context,
                out_path,
                auto_count_pages=True,
            )
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(
                self,
                "Помилка формування DOCX",
                f"Не вдалося сформувати документ:\n{exc}",
            )
            return
        finally:
            QApplication.restoreOverrideCursor()

        if report.word_used and report.protocol_pages is not None:
            w_pages = self.field_widgets.get("СТОРІНОК")
            if isinstance(w_pages, QLineEdit):
                w_pages.blockSignals(True)
                w_pages.setText(str(report.protocol_pages))
                w_pages.blockSignals(False)

        self.last_output_path = out_path
        self.btn_open_result.setEnabled(True)
        self.settings.last_export_dir = str(out_path.parent)
        self.settings.save()
        self._save_autosave()
        self.statusBar().showMessage(f"Документ сформовано: {out_path}")

        msg = f"Протокол успішно збережено:\n{out_path}"
        if report.word_used and report.protocol_pages is not None:
            msg += (
                f"\n\nПротокольна частина (від п. 22): {report.protocol_pages} стор. "
                f"(усього в документі: {report.total_pages} стор.)."
            )
        elif report.word_warning:
            msg += f"\n\nПідказка: {report.word_warning}"
        QMessageBox.information(self, "Готово", msg)

    def _on_open_result(self) -> None:
        if not self.last_output_path or not self.last_output_path.exists():
            QMessageBox.warning(self, "Файл не знайдено", "Сформований файл не знайдено.")
            return
        try:
            os.startfile(str(self.last_output_path))
        except Exception as exc:
            QMessageBox.critical(self, "Помилка відкриття", f"Не вдалося відкрити файл:\n{exc}")

    def _on_instruction(self) -> None:
        InstructionDialog(parent=self).exec()

    def _on_update_templates(self) -> None:
        dlg = UpdateDialog(self.settings, parent=self)
        dlg.exec()
        if dlg.templates_changed:
            cur_id = self.current_template.template_id if self.current_template else None
            self._reload_templates(select_id=cur_id)
            for sw in self.snippet_widgets:
                sw.refresh_snippets()

    def _on_about(self) -> None:
        AboutDialog(parent=self).exec()

    def closeEvent(self, event) -> None:
        self._save_autosave()
        if self._bg_worker and self._bg_worker.isRunning():
            self._bg_worker.quit()
            self._bg_worker.wait(1000)
        super().closeEvent(event)
