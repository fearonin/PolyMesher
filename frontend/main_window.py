"""
PolyMesher — PySide6 frontend.
All UI lives here; all business logic comes from PolyMesherService.
"""

import os
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFileDialog, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QMainWindow, QMessageBox, QPushButton,
    QRadioButton, QTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget, QMenu
)

from backend.service import PolyMesherService
from frontend.dialogs import ExportDialog, ImportDialog
from frontend.theme import ThemeManager

APP_NAME = "PolyMesher"


class PolyMesherWindow(QMainWindow):
    def __init__(self, service: PolyMesherService):
        super().__init__()
        self.service = service
        self.active_lang = ""
        self.active_source = ""

        self.theme_manager = ThemeManager(QApplication.instance())
        self.theme_manager.apply(service.settings.get("theme", "system"))

        self.setWindowTitle(APP_NAME)
        self.resize(950, 720)

        self._build_ui()
        self._build_menu()
        self._refresh_tree()

    # ==================================================================
    # UI construction
    # ==================================================================
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Top action bar
        top_bar = QWidget()
        top_bar.setStyleSheet("background-color: #34495e;")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(10, 8, 10, 8)
        top_layout.setSpacing(8)
        btn_style = (
            "color: white; font-weight: bold; padding: 6px 14px;"
            " border: none; border-radius: 3px;"
        )

        add_lang = QPushButton("🌐 Add Language")
        add_lang.setStyleSheet(f"background-color: #2ecc71; {btn_style}")
        add_lang.clicked.connect(self._on_add_language)
        top_layout.addWidget(add_lang)

        add_src = QPushButton("➕ Add Source/Subcategory")
        add_src.setStyleSheet(f"background-color: #3498db; {btn_style}")
        add_src.clicked.connect(self._on_add_source)
        top_layout.addWidget(add_src)

        import_btn = QPushButton("📥 Import Data")
        import_btn.setStyleSheet(f"background-color: #8e44ad; {btn_style}")
        import_btn.clicked.connect(self._on_import)
        top_layout.addWidget(import_btn)
        
        export_btn = QPushButton("📤 Export Data")
        export_btn.setStyleSheet(f"background-color: #16a085; {btn_style}")
        export_btn.clicked.connect(self._on_export)
        top_layout.addWidget(export_btn)        

        top_layout.addStretch()

        outer.addWidget(top_bar)

        # Main area
        main = QWidget()
        main_layout = QHBoxLayout(main)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # Left: tree
        left = QWidget()
        left.setFixedWidth(280)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        lbl = QLabel("Language Tree:")
        lbl.setStyleSheet("font-weight: bold;")
        left_layout.addWidget(lbl)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemSelectionChanged.connect(self._on_tree_select)
        left_layout.addWidget(self.tree)

        main_layout.addWidget(left)

        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._on_tree_context_menu)

        # Right: status, filter, text, button
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        self.status_label = QLabel("Select a Source from the tree on the left...")
        self.status_label.setStyleSheet("font-weight: bold; color: #2c3e50;")
        right_layout.addWidget(self.status_label)

        filter_box = QGroupBox("Duplicate Filter")
        filter_layout = QHBoxLayout(filter_box)
        self.radio_none = QRadioButton("No filter")
        self.radio_category = QRadioButton("This category only")
        self.radio_global = QRadioButton("Global (all categories)")
        self.radio_category.setChecked(True)
        self.filter_group = QButtonGroup(self)
        for rb in (self.radio_none, self.radio_category, self.radio_global):
            self.filter_group.addButton(rb)
            filter_layout.addWidget(rb)
        filter_layout.addStretch()
        right_layout.addWidget(filter_box)

        self.text_area = QTextEdit()
        self.text_area.setAcceptRichText(False)
        self.text_area.setLineWrapMode(QTextEdit.NoWrap)
        self.text_area.setPlaceholderText(
            "Paste 5-field lines here (word<TAB>translation<TAB>...)..."
        )
        right_layout.addWidget(self.text_area, stretch=1)

        self.generate_btn = QPushButton("GENERATE TXT FILE FOR SELECTED SOURCE")
        self.generate_btn.setEnabled(False)
        self.generate_btn.setStyleSheet("font-weight: bold; padding: 12px;")
        self.generate_btn.clicked.connect(self._on_generate)
        right_layout.addWidget(self.generate_btn)

        main_layout.addWidget(right, stretch=1)
        outer.addWidget(main, stretch=1)

        self.statusBar().showMessage("Ready")

    def _build_menu(self) -> None:
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&File")

        export_action = QAction("💾 Export Database...", self)
        export_action.setShortcut(QKeySequence("Ctrl+E"))
        export_action.setStatusTip("Export all databases to one JSON file")
        export_action.triggered.connect(self._on_export)
        file_menu.addAction(export_action)

        import_action = QAction("📂 Import Database...", self)
        import_action.setShortcut(QKeySequence("Ctrl+I"))
        import_action.setStatusTip("Import a previously exported database file")
        import_action.triggered.connect(self._on_import)
        file_menu.addAction(import_action)

        file_menu.addSeparator()

        theme_menu = file_menu.addMenu("🎨 Theme")
        self.theme_group = QActionGroup(self)
        self.theme_group.setExclusive(True)

        current_theme = self.service.settings.get("theme", "system")
        for label, key in (
            ("System default", "system"),
            ("Light", "light"),
            ("Dark", "dark"),
        ):
            act = QAction(label, self, checkable=True)
            act.setData(key)
            act.triggered.connect(
                lambda checked=False, k=key: self._on_change_theme(k)
            )
            self.theme_group.addAction(act)
            theme_menu.addAction(act)
            if current_theme == key:
                act.setChecked(True)

    # ==================================================================
    # Tree rendering & selection
    # ==================================================================
    def _refresh_tree(self) -> None:
        self.tree.clear()
        for lang, sources in self.service.get_tree().items():
            lang_item = QTreeWidgetItem([f"🌐 {lang}"])
            lang_item.setData(0, Qt.UserRole, {"lang": lang, "src": ""})
            self.tree.addTopLevelItem(lang_item)
            for src in sources:
                src_item = QTreeWidgetItem([f"📄 {src}"])
                src_item.setData(0, Qt.UserRole, {"lang": lang, "src": src})
                lang_item.addChild(src_item)
            lang_item.setExpanded(True)

    def _selected(self) -> dict:
        items = self.tree.selectedItems()
        if not items:
            return {}
        return items[0].data(0, Qt.UserRole) or {}

    def _on_tree_select(self) -> None:
        data = self._selected()
        lang, src = data.get("lang", ""), data.get("src", "")
        if lang and src:
            self.active_lang, self.active_source = lang, src
            self.status_label.setText(f"Active Path: {lang} ➔ {src}")
            self.status_label.setStyleSheet("font-weight: bold; color: #27ae60;")
            self.generate_btn.setEnabled(True)
            self.generate_btn.setStyleSheet(
                "font-weight: bold; padding: 12px;"
                " background-color: #3498db; color: white; border: none;"
            )
        else:
            self._reset_active()

    def _reset_active(self) -> None:
        self.active_lang = ""
        self.active_source = ""
        self.status_label.setText("Select a Source from the tree on the left...")
        self.status_label.setStyleSheet("font-weight: bold; color: #2c3e50;")
        self.generate_btn.setEnabled(False)
        self.generate_btn.setStyleSheet("font-weight: bold; padding: 12px;")

    # ==================================================================
    # Tree actions
    # ==================================================================
    def _on_add_language(self) -> None:
        name, ok = QInputDialog.getText(
            self, "New Language",
            "Enter Language name (e.g., Chinese, Korean):"
        )
        if not ok or not name.strip():
            return
        try:
            self.service.add_language(name)
        except Exception as exc:
            QMessageBox.warning(self, "Warning", str(exc))
            return
        self._refresh_tree()

    def _on_add_source(self) -> None:
        data = self._selected()
        lang = data.get("lang", "")
        if not lang:
            QMessageBox.warning(
                self, "Warning", "Select a Language node in the tree first!"
            )
            return
        if data.get("src"):
            QMessageBox.warning(
                self, "Warning", "Select the root Language node, not a subcategory!"
            )
            return
        name, ok = QInputDialog.getText(
            self, "New Source", f"Add Subcategory/Source for [{lang}]:"
        )
        if not ok or not name.strip():
            return
        try:
            self.service.add_source(lang, name)
        except Exception as exc:
            QMessageBox.warning(self, "Warning", str(exc))
            return
        self._refresh_tree()

    def _on_delete(self) -> None:
        data = self._selected()
        lang, src = data.get("lang", ""), data.get("src", "")
        if not lang:
            return

        if src:
            folder = self.service.paths.category_dir(lang, src)
            msg = (
                f"Delete source [{src}] from [{lang}]?\n\n"
                f"This will permanently delete:\n"
                f"• the tree entry\n"
                f"• the folder on disk, including db.json and all .txt files:\n"
                f"  {folder}"
            )
            if QMessageBox.question(self, "Confirm", msg) != QMessageBox.Yes:
                return
            try:
                self.service.delete_source(lang, src)
            except Exception as exc:
                QMessageBox.critical(self, "Delete Failed", str(exc))
                return
        else:
            folder = self.service.paths.language_dir(lang)
            msg = (
                f"Delete language [{lang}] and ALL its subcategories?\n\n"
                f"This will permanently delete:\n"
                f"• the tree entry and every source under it\n"
                f"• the folder on disk, including all databases and .tsv files:\n"
                f"  {folder}"
            )
            if QMessageBox.question(self, "Confirm", msg) != QMessageBox.Yes:
                return
            try:
                self.service.delete_language(lang)
            except Exception as exc:
                QMessageBox.critical(self, "Delete Failed", str(exc))
                return

        self._refresh_tree()
        self._reset_active()

    def _on_tree_context_menu(self, pos) -> None:
        item = self.tree.itemAt(pos)
        if not item:
            return
        data = item.data(0, Qt.UserRole) or {}
        lang = data.get("lang", "")
        if not lang:
            return
        src = data.get("src", "")

        self.tree.setCurrentItem(item)

        menu = QMenu(self)
        rename_action = menu.addAction("✏️ Rename")
        menu.addSeparator()
        delete_action = menu.addAction("🗑️ Delete")

        chosen = menu.exec(self.tree.viewport().mapToGlobal(pos))
        if chosen is rename_action:
            self._on_rename(lang, src)
        elif chosen is delete_action:
            self._on_delete()

    def _on_rename(self, lang: str, src: str) -> None:
        if src:
            title = f"Rename source '{src}'"
            prompt = f"New name for source '{src}' in '{lang}':"
            current = src
        else:
            title = f"Rename language '{lang}'"
            prompt = f"New name for language '{lang}':"
            current = lang

        new_name, ok = QInputDialog.getText(self, title, prompt, text=current)
        if not ok or not new_name.strip():
            return
        if new_name.strip() == current:
            return

        try:
            if src:
                actual = self.service.rename_source(lang, src, new_name)
                if self.active_lang == lang and self.active_source == src:
                    self.active_source = actual
                    self.status_label.setText(f"Active Path: {lang} ➔ {actual}")
            else:
                actual = self.service.rename_language(lang, new_name)
                if self.active_lang == lang:
                    self.active_lang = actual
                    if self.active_source:
                        self.status_label.setText(
                            f"Active Path: {actual} ➔ {self.active_source}"
                        )
        except Exception as exc:
            QMessageBox.critical(self, "Rename Failed", str(exc))
            return

        self._refresh_tree()
        self._select_item(lang if src else actual, actual if src else "")
        self.statusBar().showMessage(f"Renamed to '{actual}'")

    def _select_item(self, lang: str, src: str = "") -> None:
        """Programmatically re-select the renamed tree item."""
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            top_data = top.data(0, Qt.UserRole) or {}
            if top_data.get("lang") != lang:
                continue
            if not src:
                self.tree.setCurrentItem(top)
                return
            for j in range(top.childCount()):
                child = top.child(j)
                child_data = child.data(0, Qt.UserRole) or {}
                if child_data.get("src") == src:
                    self.tree.setCurrentItem(child)
                    return
    # ==================================================================
    # TSV export
    # ==================================================================
    def _on_generate(self) -> None:
        if not (self.active_lang and self.active_source):
            QMessageBox.warning(self, "Warning", "Select a source first!")
            return
        if self.radio_global.isChecked():
            mode = "global"
        elif self.radio_category.isChecked():
            mode = "category"
        else:
            mode = "none"
        text = self.text_area.toPlainText()
        try:
            result = self.service.generate_tsv(
                self.active_lang, self.active_source, text, mode
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return

        rel = os.path.relpath(result.file_path, self.service.paths.base_dir)
        msg = f"Added: {result.added} new word(s)"
        if result.skipped:
            msg += f"\nSkipped: {result.skipped} duplicate(s)"
        QMessageBox.information(
            self, "Export Successful!",
            f"Language: {self.active_lang}\n"
            f"Source: {self.active_source}\n"
            f"Format: 5 fields - Universal Polyglot Style\n"
            f"{msg}\n\nFile saved to:\n.{os.sep}{rel}",
        )
        self.text_area.clear()

    # ==================================================================
    # Database backup / restore
    # ==================================================================
    def _on_import(self) -> None:
        dlg = ImportDialog(self.service, self)
        if dlg.exec():
            self._refresh_tree()
            self._reset_active()
            self.statusBar().showMessage("Data imported")
    
    def _on_export(self) -> None:
        dlg = ExportDialog(self.service, self)
        dlg.exec()

    # ==================================================================
    # About
    # ==================================================================
    def _on_about(self) -> None:
        QMessageBox.about(
            self, f"About {APP_NAME}",
            f"<h2>{APP_NAME}</h2>"
            "<p>Language learning vocabulary manager.</p>"
            "<p>Exports Anki-compatible 5-field .tsv files with "
            "per-category or global duplicate filtering.</p>"
            "<p>Database backup/restore is available from the File menu.</p>",
        )

    def _on_change_theme(self, mode: str) -> None:
        self.theme_manager.apply(mode)
        self.service.settings.set("theme", mode)
        self.statusBar().showMessage(f"Theme: {mode}")