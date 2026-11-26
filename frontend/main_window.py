"""
PolyMesher — PySide6 frontend.
All UI lives here; all business logic comes from PolyMesherService.
"""

import os
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFileDialog, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QMainWindow, QMessageBox, QPushButton,
    QRadioButton, QTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget,
)

from backend.service import PolyMesherService

APP_NAME = "PolyMesher"


class PolyMesherWindow(QMainWindow):
    def __init__(self, service: PolyMesherService):
        super().__init__()
        self.service = service
        self.active_lang = ""
        self.active_source = ""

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

        top_layout.addStretch()

        del_btn = QPushButton("🗑️ Delete Selected")
        del_btn.setStyleSheet(f"background-color: #e74c3c; {btn_style}")
        del_btn.clicked.connect(self._on_delete)
        top_layout.addWidget(del_btn)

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

        self.generate_btn = QPushButton("GENERATE .TSV FILE FOR SELECTED SOURCE")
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
        export_action.triggered.connect(self._on_export_database)
        file_menu.addAction(export_action)

        import_action = QAction("📂 Import Database...", self)
        import_action.setShortcut(QKeySequence("Ctrl+I"))
        import_action.setStatusTip("Import a previously exported database file")
        import_action.triggered.connect(self._on_import_database)
        file_menu.addAction(import_action)

        file_menu.addSeparator()

        exit_action = QAction("Exit", self)
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        help_menu = menubar.addMenu("&Help")
        about_action = QAction(f"About {APP_NAME}", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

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
            ok = QMessageBox.question(
                self, "Confirm", f"Delete source [{src}] from [{lang}]?"
            ) == QMessageBox.Yes
            if not ok:
                return
            try:
                self.service.delete_source(lang, src)
            except Exception as exc:
                QMessageBox.warning(self, "Warning", str(exc))
                return
        else:
            ok = QMessageBox.question(
                self, "Confirm",
                f"Delete language [{lang}] and all its subcategories?"
            ) == QMessageBox.Yes
            if not ok:
                return
            try:
                self.service.delete_language(lang)
            except Exception as exc:
                QMessageBox.warning(self, "Warning", str(exc))
                return
        self._refresh_tree()
        self._reset_active()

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
    def _on_export_database(self) -> None:
        default_name = (
            f"{APP_NAME.lower()}_backup_"
            f"{datetime.now().strftime('%Y-%m-%d')}.json"
        )
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Database", default_name, "JSON files (*.json)"
        )
        if not path:
            return
        try:
            stats = self.service.export_database(path)
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))
            return
        QMessageBox.information(
            self, "Export Complete",
            f"Database exported to:\n{path}\n\n"
            f"Languages: {stats.languages}\n"
            f"Categories: {stats.categories}\n"
            f"Category words: {stats.category_words}\n"
            f"Global words: {stats.global_words}",
        )

    def _on_import_database(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Database", "", "JSON files (*.json)"
        )
        if not path:
            return
        try:
            info = self.service.inspect_backup(path)
        except Exception as exc:
            QMessageBox.critical(self, "Import Failed", str(exc))
            return

        dlg = QMessageBox(self)
        dlg.setWindowTitle("Import Mode")
        dlg.setIcon(QMessageBox.Question)
        dlg.setText("How should the imported data be applied?")
        dlg.setInformativeText(
            f"File contains:\n"
            f"• {info.languages} language(s)\n"
            f"• {info.categories} category DB(s)\n"
            f"• {info.category_words} category word(s)\n"
            f"• {info.global_words} global word(s)\n\n"
            f"Merge: add new words to existing databases.\n"
            f"Replace All: wipe current config & databases first."
        )
        merge_btn = dlg.addButton("Merge", QMessageBox.AcceptRole)
        replace_btn = dlg.addButton("Replace All", QMessageBox.DestructiveRole)
        cancel_btn = dlg.addButton(QMessageBox.Cancel)
        dlg.exec()

        clicked = dlg.clickedButton()
        if clicked is cancel_btn or clicked is None:
            return
        replace = clicked is replace_btn

        try:
            stats = self.service.import_database(path, replace)
        except Exception as exc:
            QMessageBox.critical(self, "Import Failed", str(exc))
            return

        self._refresh_tree()
        self._reset_active()
        QMessageBox.information(
            self, "Import Complete",
            f"Imported from:\n{path}\n\n"
            f"Mode: {'Replace All' if replace else 'Merge'}\n"
            f"Languages: {stats.languages}\n"
            f"Categories: {stats.categories}",
        )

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