from datetime import datetime
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QMessageBox, QPushButton, QVBoxLayout, QWidget, QInputDialog,
    QGraphicsView, QGraphicsScene, QGraphicsRectItem, QGraphicsLineItem,
    QMenu, QStackedWidget
)
from PySide6.QtCore import Qt, QRectF, QLineF
from PySide6.QtGui import QBrush, QPen, QColor, QFont, QFontMetrics

ALL_LABEL = "All"

class ManageSpacesDialog(QDialog):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.setWindowTitle("Manage Spaces")
        self.setMinimumSize(400, 300)
        self._build_ui()
        self._refresh_list()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)
        btn_layout = QHBoxLayout()
        add_btn = QPushButton("Add Space")
        add_btn.clicked.connect(self._on_add)
        rename_btn = QPushButton("Rename")
        rename_btn.clicked.connect(self._on_rename)
        del_btn = QPushButton("Delete")
        del_btn.clicked.connect(self._on_delete)
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(rename_btn)
        btn_layout.addWidget(del_btn)
        layout.addLayout(btn_layout)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

    def _refresh_list(self):
        self.list_widget.clear()
        for space in self.service.get_tree().keys():
            self.list_widget.addItem(space)

    def _on_add(self):
        name, ok = QInputDialog.getText(self, "New Space", "Space name (e.g., Languages, Programming, Medicine):")
        if ok and name.strip():
            try:
                self.service.add_space(name)
                self._refresh_list()
            except Exception as e: QMessageBox.warning(self, "Error", str(e))

    def _on_rename(self):
        item = self.list_widget.currentItem()
        if not item: return
        old = item.text()
        new, ok = QInputDialog.getText(self, "Rename Space", f"Rename '{old}' to:", text=old)
        if ok and new.strip() and new != old:
            try:
                self.service.rename_space(old, new)
                self._refresh_list()
            except Exception as e: QMessageBox.warning(self, "Error", str(e))

    def _on_delete(self):
        item = self.list_widget.currentItem()
        if not item: return
        space = item.text()
        if QMessageBox.question(self, "Confirm", f"Delete space '{space}' and ALL its contents?") == QMessageBox.Yes:
            try:
                self.service.delete_space(space)
                self._refresh_list()
            except Exception as e: QMessageBox.warning(self, "Error", str(e))


class ImportDialog(QDialog):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.setWindowTitle("Import Data")
        self.setMinimumWidth(560)
        self._file_path = ""
        self._build_ui()
        self._refresh_spaces()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        file_row = QHBoxLayout()
        file_row.addWidget(QLabel("File:"))
        self.file_label = QLineEdit()
        self.file_label.setReadOnly(True)
        self.file_label.setPlaceholderText("No file selected...")
        file_row.addWidget(self.file_label, stretch=1)
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._on_browse)
        file_row.addWidget(browse_btn)
        layout.addLayout(file_row)

        self.meta_check = QCheckBox("File contains metadata (auto-recreates spaces & categories)")
        self.meta_check.toggled.connect(self._on_meta_toggled)
        layout.addWidget(self.meta_check)

        self.full_cards_check = QCheckBox("File contains full cards")
        self.full_cards_check.setVisible(self.service.settings.get("storeFullCards", False))
        self.full_cards_check.toggled.connect(self._on_meta_toggled)
        layout.addWidget(self.full_cards_check)

        self.target_group = QWidget()
        form = QFormLayout(self.target_group)
        form.setContentsMargins(0, 0, 0, 0)

        self.space_combo = QComboBox()
        self.space_combo.currentIndexChanged.connect(self._refresh_cats)
        form.addRow("Space:", self.space_combo)

        self.cat_combo = QComboBox()
        self.cat_combo.currentIndexChanged.connect(self._refresh_srcs)
        form.addRow("Category:", self.cat_combo)

        self.src_combo = QComboBox()
        self.src_combo.currentIndexChanged.connect(self._update_preview)
        form.addRow("Source:", self.src_combo)
        layout.addWidget(self.target_group)

        self.preview = QLabel("Choose a file to see a preview.")
        self.preview.setWordWrap(True)
        self.preview.setMinimumHeight(90)
        self.preview.setStyleSheet("padding: 10px; background-color: #ecf0f1; border-radius: 4px; color: #2c3e50;")
        layout.addWidget(self.preview)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _refresh_spaces(self):
        self.space_combo.clear()
        for s in self.service.get_tree().keys():
            self.space_combo.addItem(s)
        self._refresh_cats()

    def _refresh_cats(self):
        self.cat_combo.clear()
        space = self.space_combo.currentText()
        tree = self.service.get_tree()
        if space in tree:
            for c in tree[space].keys():
                self.cat_combo.addItem(c)
        self._refresh_srcs()

    def _refresh_srcs(self):
        self.src_combo.clear()
        space, cat = self.space_combo.currentText(), self.cat_combo.currentText()
        tree = self.service.get_tree()
        if space in tree and cat in tree[space]:
            for s in tree[space][cat]:
                self.src_combo.addItem(s)
        self._update_preview()

    def _on_browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select file to import", "", "All files (*);;JSON (*.json);;Text/TSV/CSV (*.txt *.tsv *.csv)")
        if not path: return
        self._file_path = path
        self.file_label.setText(path)
        if path.lower().endswith(".json"): self.meta_check.setChecked(True)
        self._update_preview()

    def _on_meta_toggled(self, checked: bool):
        show_target = not self.meta_check.isChecked() and not self.full_cards_check.isChecked()
        self.target_group.setVisible(show_target)
        self._update_preview()

    def _update_preview(self):
        if not self._file_path:
            self.preview.setText("Choose a file to see a preview.")
            return
        
        if self.full_cards_check.isChecked():
            try:
                import json
                with open(self._file_path, "r", encoding="utf-8") as f: data = json.load(f)
                if "full_cards" in data:
                    cards = sum(len(c) for c in data["full_cards"].values())
                    self.preview.setText(f"<b>Full Cards Import</b><br>Total Cards: {cards}")
                else:
                    self.preview.setText("⚠ Not a valid full cards export file.")
            except Exception as exc: self.preview.setText(f"⚠ Cannot parse file: {exc}")
            return

        if self.meta_check.isChecked():
            try:
                info = self.service.inspect_backup(self._file_path)
                self.preview.setText(
                    f"<b>Metadata file</b><br>Spaces: {info.spaces}<br>Categories: {info.categories}<br>"
                    f"Sources: {info.sources}<br>Words: {info.category_words}"
                )
            except Exception as exc: self.preview.setText(f"⚠ Cannot parse metadata: {exc}")
            return
        space, cat, src = self.space_combo.currentText(), self.cat_combo.currentText(), self.src_combo.currentText()
        if not (space and cat and src):
            self.preview.setText("Select a full path (Space / Category / Source).")
            return
        try:
            new, dup, total = self.service.preview_words(self._file_path, space, cat, src)
            self.preview.setText(
                f"<b>Word list</b><br>Unique words in file: {total}<br>"
                f"Already in {space} / {cat} / {src}: {dup}<br>Will be added: <b>{new}</b>"
            )
        except Exception as exc: self.preview.setText(f"⚠ Cannot parse file: {exc}")

    def _on_accept(self):
        if not self._file_path:
            QMessageBox.warning(self, "Warning", "Select a file first.")
            return
        try:
            # 1. Check if they are importing FULL CARDS
            if self.full_cards_check.isChecked():
                stats = self.service.import_database(self._file_path, replace=False, full_cards=True)
                QMessageBox.information(self, "Import Complete", f"Imported full cards.<br>Total cards processed: {stats.words}")
                
            # 2. Check if they are importing standard metadata
            elif self.meta_check.isChecked():
                stats = self.service.import_database(self._file_path, replace=False)
                QMessageBox.information(self, "Import Complete", f"Recreated structure. Words: {stats.words}")
                
            # 3. Otherwise, standard word list import
            else:
                space, cat, src = self.space_combo.currentText(), self.cat_combo.currentText(), self.src_combo.currentText()
                if not (space and cat and src):
                    QMessageBox.warning(self, "Warning", "Select a full path.")
                    return
                added, dup = self.service.import_words(self._file_path, space, cat, src)
                QMessageBox.information(self, "Import Complete", f"Imported into {space}/{cat}/{src}<br>Added: <b>{added}</b><br>Skipped: {dup}")
        except Exception as exc:
            QMessageBox.critical(self, "Import Failed", str(exc))
            return
        self.accept()


class ExportDialog(QDialog):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.setWindowTitle("Export Data")
        self.setMinimumWidth(580)
        self._build_ui()
        self._refresh_spaces()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        dest_row = QHBoxLayout()
        dest_row.addWidget(QLabel("Destination:"))
        self.path_label = QLineEdit()
        self.path_label.setReadOnly(True)
        self.path_label.setPlaceholderText("Click Browse to choose...")
        dest_row.addWidget(self.path_label, stretch=1)
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._on_browse)
        dest_row.addWidget(browse_btn)
        layout.addLayout(dest_row)

        self.meta_check = QCheckBox("Include metadata (preserves structure for re-import)")
        self.meta_check.setChecked(True)
        self.meta_check.toggled.connect(self._update_preview)
        layout.addWidget(self.meta_check)

        self.full_cards_check = QCheckBox("Export full cards instead of words (if available)")
        self.full_cards_check.setVisible(self.service.settings.get("storeFullCards", False))
        self.full_cards_check.toggled.connect(self._update_preview)
        layout.addWidget(self.full_cards_check)

        form = QFormLayout()
        self.space_combo = QComboBox()
        self.space_combo.currentIndexChanged.connect(self._refresh_cats)
        form.addRow("Space:", self.space_combo)

        self.cat_combo = QComboBox()
        self.cat_combo.currentIndexChanged.connect(self._refresh_srcs)
        form.addRow("Category:", self.cat_combo)

        self.src_combo = QComboBox()
        self.src_combo.currentIndexChanged.connect(self._update_preview)
        form.addRow("Source:", self.src_combo)
        layout.addLayout(form)

        self.preview = QLabel("Make a selection to see a preview.")
        self.preview.setWordWrap(True)
        self.preview.setMinimumHeight(80)
        self.preview.setStyleSheet("padding: 10px; background-color: #ecf0f1; border-radius: 4px; color: #2c3e50;")
        layout.addWidget(self.preview)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _refresh_spaces(self):
        self.space_combo.clear()
        self.space_combo.addItem(ALL_LABEL, None)
        for s in self.service.get_tree().keys():
            self.space_combo.addItem(s, s)
        self._refresh_cats()

    def _refresh_cats(self):
        self.cat_combo.clear()
        space = self.space_combo.currentData()
        if space is None:
            self.cat_combo.addItem(ALL_LABEL, None)
            self.cat_combo.setEnabled(False)
        else:
            self.cat_combo.addItem(ALL_LABEL, None)
            for c in self.service.get_tree().get(space, {}).keys():
                self.cat_combo.addItem(c, c)
            self.cat_combo.setEnabled(True)
        self._refresh_srcs()

    def _refresh_srcs(self):
        self.src_combo.clear()
        space, cat = self.space_combo.currentData(), self.cat_combo.currentData()
        if space is None or cat is None:
            self.src_combo.addItem(ALL_LABEL, None)
            self.src_combo.setEnabled(False)
        else:
            self.src_combo.addItem(ALL_LABEL, None)
            for s in self.service.get_tree().get(space, {}).get(cat, []):
                self.src_combo.addItem(s, s)
            self.src_combo.setEnabled(True)
        self._update_preview()

    def _build_filter(self):
        space, cat, src = self.space_combo.currentData(), self.cat_combo.currentData(), self.src_combo.currentData()
        if space is None: return None
        tree = self.service.get_tree()
        if space not in tree: return {}
        if cat is None: return {space: {c: list(s) for c, s in tree[space].items()}}
        if cat not in tree[space]: return {}
        if src is None: return {space: {cat: list(tree[space][cat])}}
        return {space: {cat: [src]}}

    def _on_browse(self):
        default_name = self._suggest_filename()
        path, _ = QFileDialog.getSaveFileName(self, "Save export to...", default_name, "JSON (*.json);;Text (*.txt)")
        if path:
            self.path_label.setText(path)
            self._update_preview()

    def _suggest_filename(self):
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        ext = "json" if self.meta_check.isChecked() else "txt"
        return f"polymesher_export_{stamp}.{ext}"

    def _update_preview(self):
        # 1. If they checked Full Cards, show a different preview
        if self.full_cards_check.isChecked():
            self.preview.setText("<b>Export preview</b><br>Format: Full Cards Export<br>(Exports the entire card content)")
            return
            
        # 2. Standard word count preview
        tree_filter = self._build_filter()
        selection = self.service.get_tree() if tree_filter is None else tree_filter
        word_count = sum(self.service.count_words(sp, ca, sr) for sp, cats in selection.items() for ca, srcs in cats.items() for sr in srcs)
        fmt = "with metadata" if self.meta_check.isChecked() else "plain word list"
        self.preview.setText(f"<b>Export preview</b><br>Format: {fmt}<br>Total Words: <b>{word_count}</b>")

    def _on_accept(self):
        path = self.path_label.text().strip()
        if not path:
            QMessageBox.warning(self, "Warning", "Choose a destination first.")
            return
        tree_filter = self._build_filter()
        try:
            stats = self.service.export_database(
                path, 
                tree_filter=tree_filter, 
                with_metadata=self.meta_check.isChecked(),
                full_cards=self.full_cards_check.isChecked()
            )
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))
            return
        
        if self.full_cards_check.isChecked():
            QMessageBox.information(self, "Export Complete", f"Saved to {path}<br>Full cards exported: {stats.words}")
        else:
            QMessageBox.information(self, "Export Complete", f"Saved to {path}<br>Words: {stats.words}<br>Metadata: {'Yes' if stats.metadata else 'No'}")
        self.accept()

class ManageNoteTypesDialog(QDialog):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.setWindowTitle("Manage Note Types")
        self.resize(500, 400)
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)
        
        btn_layout = QVBoxLayout()
        add_btn = QPushButton("Create")
        add_btn.clicked.connect(self._on_add)
        rename_btn = QPushButton("Rename")
        rename_btn.clicked.connect(self._on_rename)
        edit_btn = QPushButton("Edit Fields")
        edit_btn.clicked.connect(self._on_edit)
        del_btn = QPushButton("Delete")
        del_btn.clicked.connect(self._on_delete)
        
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(rename_btn)
        btn_layout.addWidget(edit_btn)
        btn_layout.addWidget(del_btn)
        layout.addLayout(btn_layout)

    def _refresh(self):
        self.list_widget.clear()
        for name, fields in self.service.notetypes.get_types().items():
            self.list_widget.addItem(f"{name} ({len(fields)} fields)")

    def _on_add(self):
        name, ok = QInputDialog.getText(self, "New Note Type", "Note Type Name (e.g., Basic, Vocab):")
        if not ok or not name.strip(): return
        fields_str, ok = QInputDialog.getText(self, "Fields", "Comma-separated fields (e.g., Front, Back, Example):")
        if not ok or not fields_str.strip(): return
        fields = [f.strip() for f in fields_str.split(",") if f.strip()]
        try:
            self.service.notetypes.add_type(name, fields)
            self._refresh()
        except Exception as e:
            QMessageBox.warning(self, "Error", str(e))

    def _on_rename(self):
        item = self.list_widget.currentItem()
        if not item: return
        old = item.text().split(" (")[0]
        new, ok = QInputDialog.getText(self, "Rename Note Type", "New name:", text=old)
        if ok and new.strip() and new != old:
            try:
                self.service.notetypes.rename_type(old, new)
                self._refresh()
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))

    def _on_edit(self):
        item = self.list_widget.currentItem()
        if not item: return
        name = item.text().split(" (")[0]
        fields = self.service.notetypes.get_types().get(name, [])
        fields_str = ", ".join(fields)
        new_fields_str, ok = QInputDialog.getText(self, "Edit Fields", "Comma-separated fields:", text=fields_str)
        if ok and new_fields_str.strip():
            new_fields = [f.strip() for f in new_fields_str.split(",") if f.strip()]
            try:
                self.service.notetypes.update_fields(name, new_fields)
                self._refresh()
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))

    def _on_delete(self):
        item = self.list_widget.currentItem()
        if not item: return
        name = item.text().split(" (")[0]
        if QMessageBox.question(self, "Confirm", f"Delete '{name}'?") == QMessageBox.Yes:
            self.service.notetypes.delete_type(name)
            self._refresh()


class NodeItem(QGraphicsRectItem):
    def __init__(self, text, is_type=False, target_id="", parent_dialog=None):
        # Auto-calculate width based on text length
        font = QFont("Arial", 10)
        fm = QFontMetrics(font)
        width = max(140, fm.horizontalAdvance(text) + 30)
        
        super().__init__(0, 0, width, 40)
        self.parent_dialog = parent_dialog
        self.is_type = is_type
        self.target_id = target_id
        self.text = text
        
        self.setBrush(QBrush(QColor("#3498db" if is_type else "#2ecc71")))
        self.setPen(QPen(Qt.white, 2))
        self.setFlag(QGraphicsRectItem.ItemIsMovable)
        self.setFlag(QGraphicsRectItem.ItemIsSelectable)

    def paint(self, painter, option, widget):
        # Draw background
        painter.setBrush(self.brush())
        painter.setPen(self.pen())
        painter.drawRect(self.rect())

        # Draw text
        painter.setPen(Qt.white)
        painter.setFont(QFont("Arial", 10))
        painter.drawText(self.rect(), Qt.AlignCenter, self.text)

    def mouseReleaseEvent(self, event):
        # Logic for dropping a Note Type onto a Space/Source
        if self.is_type and self.parent_dialog:
            colliding_items = self.scene().collidingItems(self)
            for item in colliding_items:
                if isinstance(item, NodeItem) and not item.is_type:
                    self.parent_dialog.create_link(self.text, item.target_id)
                    break
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event):
        # Right-click on a Space/Source to remove its link
        if not self.is_type and self.parent_dialog:
            menu = QMenu()
            remove_action = menu.addAction("❌ Remove Link")
            action = menu.exec(event.screenPos())
            if action == remove_action:
                self.parent_dialog.remove_link(self.target_id)


class NoteTypeLinkerDialog(QDialog):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.setWindowTitle("Note Type Visual Linker")
        self.resize(900, 600)
        self.scene = QGraphicsScene(self)
        self.scene.setBackgroundBrush(QBrush(QColor("#2b2b2b")))
        self.view = QGraphicsView(self.scene)
        
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Drag a Note Type (Blue) and drop it onto a Space/Source (Green). Right-click a green box to remove a link."))
        layout.addWidget(self.view)
        
        self._populate()
        
    def _populate(self):
        self.scene.clear()
        
        # 1. Add Note Types
        y_types = 50
        for nt_name in self.service.notetypes.get_types().keys():
            item = NodeItem(nt_name, is_type=True, parent_dialog=self)
            item.setPos(50, y_types)
            self.scene.addItem(item)
            y_types += 60

        # 2. Add Spaces and Sources
        y_targets = 50
        tree = self.service.get_tree()
        
        for space, cats in tree.items():
            item = NodeItem(f"Space: {space}", target_id=space, parent_dialog=self)
            item.setPos(400, y_targets)
            self.scene.addItem(item)
            y_targets += 60
            
            for cat, srcs in cats.items():
                for src in srcs:
                    src_id = f"{space}/{cat}/{src}"
                    item = NodeItem(f"Src: {src}", target_id=src_id, parent_dialog=self)
                    item.setPos(650, y_targets)
                    self.scene.addItem(item)
                    y_targets += 60
        
        self.view.setSceneRect(self.scene.itemsBoundingRect())
        self._draw_lines()

    def create_link(self, notetype_name, target_id):
        # If ID has slashes, it's a Source. Otherwise, it's a Space.
        target_type = "Sources" if "/" in target_id else "Spaces"
        self.service.notetypes.set_link(target_type, target_id, notetype_name)
        self._draw_lines()

    def remove_link(self, target_id):
        target_type = "Sources" if "/" in target_id else "Spaces"
        self.service.notetypes.set_link(target_type, target_id, None)
        self._draw_lines()

    def _draw_lines(self):
        # Remove existing lines
        for item in self.scene.items():
            if isinstance(item, QGraphicsLineItem):
                self.scene.removeItem(item)
                
        links = self.service.notetypes.get_links()
        
        # Map target IDs to their UI nodes
        node_map = {}
        nt_map = {}
        for item in self.scene.items():
            if isinstance(item, NodeItem):
                if item.is_type:
                    nt_map[item.text] = item
                else:
                    node_map[item.target_id] = item
                
        # Draw Source links (Red)
        for src_id, nt_name in links.get("Sources", {}).items():
            if src_id in node_map and nt_name in nt_map:
                self._draw_line(nt_map[nt_name], node_map[src_id], QColor("#e74c3c"))

        # Draw Space links (White)
        for space_id, nt_name in links.get("Spaces", {}).items():
            if space_id in node_map and nt_name in nt_map:
                self._draw_line(nt_map[nt_name], node_map[space_id], QColor("#ffffff"))

    def _draw_line(self, node1, node2, color):
        p1 = node1.scenePos() + node1.rect().center()
        p2 = node2.scenePos() + node2.rect().center()
        line = QGraphicsLineItem(QLineF(p1, p2))
        line.setPen(QPen(color, 2, Qt.DashLine))
        line.setZValue(-1) # Send to back so it's behind the boxes
        self.scene.addItem(line)

class SettingsDialog(QDialog):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.setWindowTitle("Settings")
        self.resize(640, 420)

        outer = QVBoxLayout(self)
        content = QHBoxLayout()

        self.cat_list = QListWidget()
        self.cat_list.addItem("Cards editor")
        self.cat_list.addItem("Data")
        self.cat_list.setFixedWidth(180)
        self.cat_list.currentRowChanged.connect(self._on_cat_changed)
        content.addWidget(self.cat_list)

        self.stack = QStackedWidget()

        # --- Cards editor page ---
        page = QWidget()
        vbox = QVBoxLayout(page)
        self.merge_check = QCheckBox("Merge overflow into the last field of the current note type")
        self.merge_check.setChecked(self.service.settings.get("mergeOverflowIntoLastField", False))
        vbox.addWidget(self.merge_check)
        helper = QLabel("When off, extra pasted columns are discarded on export.")
        helper.setStyleSheet("color: gray;")
        helper.setWordWrap(True)
        vbox.addWidget(helper)
        vbox.addStretch()
        self.stack.addWidget(page)

        # --- Data page ---
        data_page = QWidget()
        data_layout = QVBoxLayout(data_page)
        self.full_cards_check = QCheckBox("Store full cards (saves all fields, not just first word)")
        self.full_cards_check.setChecked(self.service.settings.get("storeFullCards", False))
        data_layout.addWidget(self.full_cards_check)
        data_helper = QLabel("If active, the app saves the entire card into a space-level database.")
        data_helper.setStyleSheet("color: gray;")
        data_helper.setWordWrap(True)
        data_layout.addWidget(data_helper)
        data_layout.addStretch()
        self.stack.addWidget(data_page)

        content.addWidget(self.stack, stretch=1)
        outer.addLayout(content)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Apply | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_ok)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.Apply).clicked.connect(self._on_apply)
        outer.addWidget(buttons)

        self.cat_list.setCurrentRow(0)

    def _on_cat_changed(self, row):
        self.stack.setCurrentIndex(max(0, row))

    def _on_apply(self):
        self.service.settings.set("mergeOverflowIntoLastField", self.merge_check.isChecked())
        self.service.settings.set("storeFullCards", self.full_cards_check.isChecked())

    def _on_ok(self):
        self._on_apply()
        self.accept()