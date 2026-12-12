from datetime import datetime
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QMessageBox, QPushButton, QVBoxLayout, QWidget, QInputDialog,
    QGraphicsScene, QGraphicsRectItem, QGraphicsView
)
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QBrush, QPen, QColor, QFont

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
        self.target_group.setVisible(not checked)
        self._update_preview()

    def _update_preview(self):
        if not self._file_path:
            self.preview.setText("Choose a file to see a preview.")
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
            if self.meta_check.isChecked():
                stats = self.service.import_database(self._file_path, replace=False)
                QMessageBox.information(self, "Import Complete", f"Recreated structure. Words: {stats.words}")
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
            stats = self.service.export_database(path, tree_filter=tree_filter, with_metadata=self.meta_check.isChecked())
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))
            return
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
        del_btn = QPushButton("Delete")
        del_btn.clicked.connect(self._on_delete)
        btn_layout.addWidget(add_btn)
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

    def _on_delete(self):
        item = self.list_widget.currentItem()
        if not item: return
        name = item.text().split(" (")[0]
        if QMessageBox.question(self, "Confirm", f"Delete '{name}'?") == QMessageBox.Yes:
            self.service.notetypes.delete_type(name)
            self._refresh()


class NodeItem(QGraphicsRectItem):
    def __init__(self, text, is_type=False, target_id=""):
        super().__init__(0, 0, 140, 40)
        self.setBrush(QBrush(QColor("#3498db" if is_type else "#2ecc71")))
        self.setPen(QPen(Qt.black))
        self.setFlag(QGraphicsRectItem.ItemIsMovable)
        self.setFlag(QGraphicsRectItem.ItemIsSelectable)
        self.text = text
        self.target_id = target_id
        self.is_type = is_type
        self.links = []

    def paint(self, painter, option, widget):
        super().paint(painter, option, widget)
        painter.setPen(Qt.white)
        painter.drawText(self.rect(), Qt.AlignCenter, self.text)

class NoteTypeLinkerDialog(QDialog):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.setWindowTitle("Note Type Visual Linker")
        self.resize(900, 600)
        self.scene = QGraphicsScene(self)
        self.scene.setBackgroundBrush(QBrush(QColor("#2b2b2b")))
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(self.view.renderHints())
        
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Drag a Note Type (Blue) and drop it onto a Space/Source (Green). Lines show the link."))
        layout.addWidget(self.view)
        
        self._populate()
        
    def _populate(self):
        self.scene.clear()
        y_types = 50
        for nt_name in self.service.notetypes.get_types().keys():
            item = NodeItem(nt_name, is_type=True)
            item.setPos(50, y_types)
            self.scene.addItem(item)
            y_types += 60

        y_targets = 50
        tree = self.service.get_tree()
        links = self.service.notetypes.get_links()
        
        for space, cats in tree.items():
            item = NodeItem(f"Space: {space}", target_id=space)
            item.setPos(400, y_targets)
            self.scene.addItem(item)
            y_targets += 60
            
            for cat, srcs in cats.items():
                for src in srcs:
                    src_id = f"{space}/{cat}/{src}"
                    item = NodeItem(f"Src: {src}", target_id=src_id)
                    item.setPos(650, y_targets)
                    self.scene.addItem(item)
                    y_targets += 60
        
        self.view.setSceneRect(self.scene.itemsBoundingRect())