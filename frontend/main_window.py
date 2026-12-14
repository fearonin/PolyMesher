import os
import ctypes
import sys
import subprocess
from datetime import datetime
from PySide6.QtCore import Qt, QProcess
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QGuiApplication, QPalette
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QFileDialog, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QMainWindow, QMenu, QMessageBox, QPushButton,
    QRadioButton, QTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
    QStackedWidget, QAbstractItemView, QShortcut
)
from backend.service import PolyMesherService
from frontend.card_editor import CardEditorWidget
from frontend.profile_dialog import ProfileDialog
from frontend.dialogs import (
    ExportDialog, ImportDialog, ManageSpacesDialog, ManageNoteTypesDialog, SettingsDialog,
)
from frontend.node_editor import NoteTypeLinkerDialog
from frontend.theme import ThemeManager

APP_NAME = "PolyMesher"

class PolyMesherWindow(QMainWindow):
    def __init__(self, service: PolyMesherService, lock_file=None):
        super().__init__()
        self.service = service
        self.lock_file = lock_file
        self.active_space = ""
        self.active_cat = ""
        self.active_source = ""
        self._tree_clipboard = []

        self.theme_manager = ThemeManager(QApplication.instance())
        self.theme_manager.apply(service.settings.get("theme", "system"))

        self.setWindowTitle(APP_NAME)
        self.resize(950, 720)

        self._build_ui()
        self._build_menu()
        self._refresh_space_selector()

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_titlebar_color()

    def _apply_titlebar_color(self) -> None:
        """Applies dark title bar on Windows 10/11 if the theme is dark."""
        if sys.platform != "win32":
            return
        try:
            hwnd = int(self.winId())
            mode = self.service.settings.get("theme", "system")
            is_dark = False
            if mode == "dark":
                is_dark = True
            elif mode == "system":
                try:
                    if hasattr(QGuiApplication.styleHints(), "colorScheme"):
                        is_dark = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
                except Exception:
                    is_dark = QGuiApplication.palette().color(QPalette.Window).lightness() < 128

            value = ctypes.c_int(1 if is_dark else 0)
            # DWMWA_USE_IMMERSIVE_DARK_MODE = 20 (Windows 11) or 19 (Windows 10)
            for attr in (20, 19):
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)
                )
        except Exception:
            pass

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # --- TOP BAR ---
        top_bar = QWidget()
        top_bar.setStyleSheet("background-color: #34495e;")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(10, 8, 10, 8)
        top_layout.setSpacing(8)
        btn_style = "color: white; font-weight: bold; padding: 6px 14px; border: none; border-radius: 3px;"

        add_cat_btn = QPushButton("📁 Add Category")
        add_cat_btn.setStyleSheet(f"background-color: #2ecc71; {btn_style}")
        add_cat_btn.clicked.connect(self._on_add_category)
        top_layout.addWidget(add_cat_btn)

        add_src_btn = QPushButton("➕ Add Source")
        add_src_btn.setStyleSheet(f"background-color: #3498db; {btn_style}")
        add_src_btn.clicked.connect(self._on_add_source)
        top_layout.addWidget(add_src_btn)

        top_layout.addStretch()
        outer.addWidget(top_bar)

        # --- MAIN LAYOUT ---
        main = QWidget()
        main_layout = QHBoxLayout(main)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # Left Panel (Tree)
        left = QWidget()
        left.setFixedWidth(280)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        self.space_combo = QComboBox()
        self.space_combo.setStyleSheet("font-weight: bold; padding: 4px;")
        self.space_combo.currentIndexChanged.connect(self._on_space_changed)
        left_layout.addWidget(self.space_combo)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setFocusPolicy(Qt.StrongFocus)
        self.tree.itemSelectionChanged.connect(self._on_tree_select)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._on_tree_context_menu)
        left_layout.addWidget(self.tree)

        # Tree-only shortcuts so Ctrl+C/V/A do not affect text editors
        for seq, handler in (
            (QKeySequence.Copy, self._on_tree_copy),
            (QKeySequence.Paste, self._on_tree_paste),
            (QKeySequence.SelectAll, self._on_tree_select_all),
        ):
            sc = QShortcut(seq, self.tree)
            sc.setContext(Qt.WidgetShortcut)
            sc.activated.connect(handler)
        main_layout.addWidget(left)

        # Right Panel (Editor & Tools)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        # Top right header (Status Label + Toggle Button)
        header_layout = QHBoxLayout()
        self.status_label = QLabel("Select a Source from the tree...")
        self.status_label.setStyleSheet("font-weight: bold; color: #2c3e50;")
        header_layout.addWidget(self.status_label)
        header_layout.addStretch()
        
        self.toggle_btn = QPushButton("Switch to Card Editor")
        self.toggle_btn.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold; padding: 4px 8px; border-radius: 4px;")
        self.toggle_btn.clicked.connect(self._toggle_editor)
        header_layout.addWidget(self.toggle_btn)
        right_layout.addLayout(header_layout)

        # Filter Box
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

        # Stacked widget for Raw Text vs Card Editor
        self.editor_stack = QStackedWidget()
        
        self.text_area = QTextEdit()
        self.text_area.setAcceptRichText(False)
        self.text_area.setLineWrapMode(QTextEdit.NoWrap)
        self.text_area.setPlaceholderText("Paste lines here...")
        
        self.card_editor = CardEditorWidget()
        
        self.editor_stack.addWidget(self.text_area)
        self.editor_stack.addWidget(self.card_editor)
        right_layout.addWidget(self.editor_stack, stretch=1)

        # Generate Button
        self.generate_btn = QPushButton("GENERATE TXT FILE FOR SELECTED SOURCE")
        self.generate_btn.setEnabled(False)
        self.generate_btn.setStyleSheet("font-weight: bold; padding: 12px;")
        self.generate_btn.clicked.connect(self._on_generate)
        right_layout.addWidget(self.generate_btn)

        main_layout.addWidget(right, stretch=1)
        outer.addWidget(main, stretch=1)
        self.statusBar().showMessage("Ready")

    def _toggle_editor(self):
        if not (self.active_space and self.active_cat and self.active_source):
            QMessageBox.warning(self, "Warning", "Select a Source first!")
            return
            
        nt_name = self.service.notetypes.get_active_notetype(self.active_space, self.active_cat, self.active_source)
        
        if self.editor_stack.currentIndex() == 0:
            # Switch to Card Editor
            if not nt_name:
                QMessageBox.warning(self, "No Note Type", "Please link a Note Type to this Space/Source first via File -> Note Type Linker.")
                return
            fields = self.service.notetypes.get_types()[nt_name]
            self.card_editor.load_data(self.text_area.toPlainText(), fields)
            
            self.editor_stack.setCurrentIndex(1)
            self.toggle_btn.setText("Switch to Raw Text")
            self.toggle_btn.setStyleSheet("background-color: #2ecc71; color: white; font-weight: bold; padding: 4px 8px; border-radius: 4px;")
        else:
            # Switch to Raw Text
            new_text = self.card_editor.get_raw_text()
            self.text_area.setPlainText(new_text)
            
            self.editor_stack.setCurrentIndex(0)
            self.toggle_btn.setText("Switch to Card Editor")
            self.toggle_btn.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold; padding: 4px 8px; border-radius: 4px;")

    def _on_switch_profile(self):
        base_dir = self.service.paths.profile_dir.split(os.sep + "Profiles")[0]
        current = os.path.basename(self.service.paths.profile_dir)
        dlg = ProfileDialog(base_dir, current, self)
        
        if dlg.exec() == 2: # Custom code for restart
            if self.lock_file:
                self.lock_file.unlock()
            
            if getattr(sys, 'frozen', False):
                # 1. Get the REAL exe path, not the temporary _MEI folder path
                exe_path = os.path.abspath(sys.argv[0])
                
                # 2. Force PyInstaller to extract a fresh environment for the new process
                env = os.environ.copy()
                env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
                
                # 3. Launch the new process completely detached from the old one
                creation_flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
                subprocess.Popen(
                    [exe_path],
                    close_fds=True,
                    env=env,
                    creationflags=creation_flags
                )
            else:
                # For running via python main.py
                from PySide6.QtCore import QProcess
                QProcess.startDetached(sys.executable, sys.argv)
                
            # 4. Quit the current app cleanly
            QApplication.quit()

    def _on_manage_notetypes(self):
        dlg = ManageNoteTypesDialog(self.service, self)
        dlg.exec()

    def _on_linker(self):
        dlg = NoteTypeLinkerDialog(self.service, self)
        dlg.exec()

    def _on_settings(self):
        dlg = SettingsDialog(self.service, self)
        dlg.exec()
        
    def _build_menu(self) -> None:
        menubar = self.menuBar()
        file_menu = menubar.addMenu("&File")

        # --- PROFILES ---
        profile_action = QAction("👤 Switch Profile...", self)
        profile_action.triggered.connect(self._on_switch_profile)
        file_menu.addAction(profile_action)
        file_menu.addSeparator()

        manage_spaces = QAction("⚙️ Manage Spaces...", self)
        manage_spaces.triggered.connect(self._on_manage_spaces)
        file_menu.addAction(manage_spaces)
        file_menu.addSeparator()

        # --- NOTE TYPES ---
        manage_nt = QAction("🗂️ Manage Note Types...", self)
        manage_nt.triggered.connect(self._on_manage_notetypes)
        file_menu.addAction(manage_nt)

        linker_action = QAction("🔗 Note Type Linker...", self)
        linker_action.triggered.connect(self._on_linker)
        file_menu.addAction(linker_action)
        file_menu.addSeparator()

        export_action = QAction("💾 Export Database...", self)
        export_action.setShortcut(QKeySequence("Ctrl+E"))
        export_action.triggered.connect(self._on_export)
        file_menu.addAction(export_action)

        import_action = QAction("📂 Import Database...", self)
        import_action.setShortcut(QKeySequence("Ctrl+I"))
        import_action.triggered.connect(self._on_import)
        file_menu.addAction(import_action)

        file_menu.addSeparator()

        # --- Theme Menu ---
        theme_menu = file_menu.addMenu("🎨 Theme")
        self.theme_group = QActionGroup(self)
        self.theme_group.setExclusive(True)
        current_theme = self.service.settings.get("theme", "system")
        for label, key in (("System default", "system"), ("Light", "light"), ("Dark", "dark")):
            act = QAction(label, self, checkable=True)
            act.setData(key)
            act.triggered.connect(lambda checked=False, k=key: self._on_change_theme(k))
            self.theme_group.addAction(act)
            theme_menu.addAction(act)
            if current_theme == key: act.setChecked(True)

        file_menu.addSeparator()

        # --- Settings Button
        settings_action = QAction("⚙️ Settings…", self)
        settings_action.setShortcut(QKeySequence.Preferences)
        settings_action.triggered.connect(self._on_settings)
        file_menu.addAction(settings_action)
        file_menu.addSeparator()        

        # --- Exit Button ---
        exit_action = QAction("Exit", self)
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        help_menu = menubar.addMenu("&Help")
        about_action = QAction(f"About {APP_NAME}", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

    def _refresh_space_selector(self):
        self.service.sync_from_disk()
        current = self.space_combo.currentText()
        self.space_combo.blockSignals(True)
        self.space_combo.clear()
        tree = self.service.get_tree()
        for space in tree.keys(): self.space_combo.addItem(space)
        if current in tree: self.space_combo.setCurrentText(current)
        self.space_combo.blockSignals(False)
        self._refresh_tree()

    def _on_space_changed(self):
        self._reset_active()
        self._refresh_tree()

    def _get_current_space(self):
        return self.space_combo.currentText()

    def _refresh_tree(self):
        self.tree.clear()
        space = self._get_current_space()
        tree = self.service.get_tree()
        if not space or space not in tree: return
        for cat, sources in tree[space].items():
            cat_item = QTreeWidgetItem([f"📁 {cat}"])
            cat_item.setData(0, Qt.UserRole, {"space": space, "cat": cat, "src": ""})
            self.tree.addTopLevelItem(cat_item)
            for src in sources:
                src_item = QTreeWidgetItem([f"📄 {src}"])
                src_item.setData(0, Qt.UserRole, {"space": space, "cat": cat, "src": src})
                cat_item.addChild(src_item)
            cat_item.setExpanded(True)

    def _selected(self) -> dict:
        items = self.tree.selectedItems()
        if not items: return {}
        return items[0].data(0, Qt.UserRole) or {}

    def _on_tree_select(self) -> None:
        data = self._selected()
        space, cat, src = data.get("space", ""), data.get("cat", ""), data.get("src", "")
        if space and cat and src:
            self.active_space, self.active_cat, self.active_source = space, cat, src
            self.status_label.setText(f"Active Path: {space} ➔ {cat} ➔ {src}")
            self.status_label.setStyleSheet("font-weight: bold; color: #27ae60;")
            self.generate_btn.setEnabled(True)
            self.generate_btn.setStyleSheet("font-weight: bold; padding: 12px; background-color: #3498db; color: white; border: none;")
        else:
            self._reset_active()

    def _reset_active(self) -> None:
        self.active_space = self.active_cat = self.active_source = ""
        self.status_label.setText("Select a Source from the tree...")
        self.status_label.setStyleSheet("font-weight: bold; color: #2c3e50;")
        self.generate_btn.setEnabled(False)
        self.generate_btn.setStyleSheet("font-weight: bold; padding: 12px;")

    def _on_add_category(self) -> None:
        space = self._get_current_space()
        if not space:
            QMessageBox.warning(self, "Warning", "Create a Space first.")
            return
        name, ok = QInputDialog.getText(self, "New Category", f"Enter Category name for [{space}]:")
        if not ok or not name.strip(): return
        try: self.service.add_category(space, name)
        except Exception as exc: QMessageBox.warning(self, "Warning", str(exc)); return
        self._refresh_tree()

    def _on_add_source(self) -> None:
        data = self._selected()
        space, cat, src = data.get("space", ""), data.get("cat", ""), data.get("src", "")
        if not (space and cat):
            QMessageBox.warning(self, "Warning", "Select a Category node first!")
            return
        if src:
            QMessageBox.warning(self, "Warning", "Select the root Category, not a source!")
            return
        name, ok = QInputDialog.getText(self, "New Source", f"Add Source for [{space} / {cat}]:")
        if not ok or not name.strip(): return
        try: self.service.add_source(space, cat, name)
        except Exception as exc: QMessageBox.warning(self, "Warning", str(exc)); return
        self._refresh_tree()

    def _on_delete(self) -> None:
        data = self._selected()
        space, cat, src = data.get("space"), data.get("cat"), data.get("src")
        if not space or not cat: return
        if src:
            folder = self.service.paths.source_dir(space, cat, src)
            msg = f"Delete source [{src}] from [{space} / {cat}]?\n\nFolder: {folder}"
            if QMessageBox.question(self, "Confirm", msg) != QMessageBox.Yes: return
            try: self.service.delete_source(space, cat, src)
            except Exception as exc: QMessageBox.critical(self, "Error", str(exc)); return
        else:
            folder = self.service.paths.category_dir(space, cat)
            msg = f"Delete category [{cat}] from [{space}] and ALL its sources?\n\nFolder: {folder}"
            if QMessageBox.question(self, "Confirm", msg) != QMessageBox.Yes: return
            try: self.service.delete_category(space, cat)
            except Exception as exc: QMessageBox.critical(self, "Error", str(exc)); return
        self._refresh_tree()
        self._reset_active()

    def _on_tree_context_menu(self, pos) -> None:
        item = self.tree.itemAt(pos)
        if not item:
            return
        data = item.data(0, Qt.UserRole) or {}
        space, cat, src = data.get("space", ""), data.get("cat", ""), data.get("src", "")
        if not (space and cat):
            return
        self.tree.setCurrentItem(item)

        menu = QMenu(self)
        copy_action = menu.addAction("📋 Copy")
        paste_action = menu.addAction("📥 Paste")
        menu.addSeparator()
        select_all_action = menu.addAction("☑️ Select All")
        menu.addSeparator()
        rename_action = menu.addAction("✏️ Rename")
        menu.addSeparator()
        delete_action = menu.addAction("🗑️ Delete")

        chosen = menu.exec(self.tree.viewport().mapToGlobal(pos))
        if chosen is copy_action:
            self._on_tree_copy()
        elif chosen is paste_action:
            self._on_tree_paste()
        elif chosen is select_all_action:
            self._on_tree_select_all()
        elif chosen is rename_action:
            self._on_rename(space, cat, src)
        elif chosen is delete_action:
            self._on_delete()

    def _on_tree_select_all(self) -> None:
        """Select every category and source in the current Space."""
        self.tree.clearSelection()
        for i in range(self.tree.topLevelItemCount()):
            cat_item = self.tree.topLevelItem(i)
            cat_item.setSelected(True)
            for j in range(cat_item.childCount()):
                cat_item.child(j).setSelected(True)

    def _on_tree_copy(self) -> None:
        selected = self.tree.selectedItems()
        if not selected:
            return
        clipboard = []
        selected_cats = set()

        # First pass: identify selected categories
        for item in selected:
            data = item.data(0, Qt.UserRole) or {}
            space, cat, src = data.get("space", ""), data.get("cat", ""), data.get("src", "")
            if space and cat and not src:
                clipboard.append(("category", space, cat, ""))
                selected_cats.add((space, cat))

        # Second pass: identify selected sources not already covered by a selected category
        for item in selected:
            data = item.data(0, Qt.UserRole) or {}
            space, cat, src = data.get("space", ""), data.get("cat", ""), data.get("src", "")
            if space and cat and src:
                if (space, cat) not in selected_cats:
                    clipboard.append(("source", space, cat, src))

        if clipboard:
            self._tree_clipboard = clipboard
            self.statusBar().showMessage(f"Copied {len(clipboard)} item(s)")

    def _on_tree_paste(self) -> None:
        if not self._tree_clipboard:
            return
        dest_space = self._get_current_space()
        if not dest_space:
            return

        selected = self.tree.selectedItems()
        dest_cat = ""
        if selected:
            data = selected[0].data(0, Qt.UserRole) or {}
            if data.get("cat"):
                dest_cat = data["cat"]

        copied_count = 0
        errors = []

        for kind, src_space, src_cat, src_name in self._tree_clipboard:
            try:
                if kind == "category":
                    if src_space == dest_space and src_cat in self.service.get_tree().get(dest_space, {}):
                        # Copying a category into the same space: merge into existing
                        self.service.copy_category(src_space, src_cat, dest_space)
                    else:
                        self.service.copy_category(src_space, src_cat, dest_space)
                    copied_count += 1
                elif kind == "source":
                    target_cat = dest_cat if dest_cat else src_cat
                    self.service.copy_source(src_space, src_cat, src_name, dest_space, target_cat)
                    copied_count += 1
            except Exception as exc:
                errors.append(str(exc))

        self._refresh_tree()
        if errors:
            QMessageBox.warning(self, "Paste Warnings", "\n".join(errors))
        if copied_count:
            self.statusBar().showMessage(f"Pasted {copied_count} item(s) into '{dest_space}'")

    def _on_rename(self, space: str, cat: str, src: str) -> None:
        if src:
            title, prompt, current = f"Rename source '{src}'", f"New name for source '{src}':", src
        else:
            title, prompt, current = f"Rename category '{cat}'", f"New name for category '{cat}':", cat
        new_name, ok = QInputDialog.getText(self, title, prompt, text=current)
        if not ok or not new_name.strip() or new_name.strip() == current: return
        try:
            if src: self.service.rename_source(space, cat, src, new_name)
            else: self.service.rename_category(space, cat, new_name)
        except Exception as exc:
            QMessageBox.critical(self, "Rename Failed", str(exc)); return
        self._refresh_tree()

    def _on_generate(self) -> None:
        if not (self.active_space and self.active_cat and self.active_source):
            QMessageBox.warning(self, "Warning", "Select a source first!")
            return
        
        mode = "global" if self.radio_global.isChecked() else ("category" if self.radio_category.isChecked() else "none")
        
        # Get text from whichever editor is currently active
        if self.editor_stack.currentIndex() == 1:
            text = self.card_editor.get_raw_text()
        else:
            text = self.text_area.toPlainText()

        try:
            result = self.service.generate_tsv(self.active_space, self.active_cat, self.active_source, text, mode)
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return
        
        # 1. Show the success message FIRST
        msg = f"Added: {result.added} new word(s)"
        if result.skipped: 
            msg += f"\nSkipped: {result.skipped} duplicate(s)"
            
        QMessageBox.information(
            self, "Export Successful!", 
            f"Path: {self.active_space} ➔ {self.active_cat} ➔ {self.active_source}\n\n{msg}\n\nFile saved to:\n{result.file_path}"
        )
        
        # 2. Wipe the editors AFTER the message box is closed
        self.text_area.clear()
        self.card_editor.setRowCount(0)


    def _on_manage_spaces(self):
        dlg = ManageSpacesDialog(self.service, self)
        dlg.exec()
        self._refresh_space_selector()

    def _on_import(self) -> None:
        dlg = ImportDialog(self.service, self)
        if dlg.exec():
            self._refresh_space_selector()
            self._reset_active()
            self.statusBar().showMessage("Data imported")

    def _on_export(self) -> None:
        dlg = ExportDialog(self.service, self)
        dlg.exec()

    def _on_change_theme(self, mode: str) -> None:
        self.theme_manager.apply(mode)
        self.service.settings.set("theme", mode)
        self._apply_titlebar_color()
        self.statusBar().showMessage(f"Theme: {mode}")

    def _on_about(self) -> None:
        about_text = f"""
        <h2>{APP_NAME} <span style="font-size: 14px; color: gray;">v1.1.0</span></h2>
        <p>A vocabulary and flashcard manager for Anki.</p>
        <p><b>Features:</b> Multi-profiles, Node-based Note Type linking, Visual Card Editor, and smart tab normalization.</p>
        <br>
        <p>Created by <b>fearonin</b></p>
        <p>Licensed under the <b>GNU GPLv3</b></p>
        <p><a href="https://github.com/fearonin/PolyMesher" style="color: #3498db;">Visit the GitHub Repository</a></p>
        """
        QMessageBox.about(self, f"About {APP_NAME}", about_text)