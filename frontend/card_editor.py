from PySide6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView, QMenu
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt

class CardEditorWidget(QTableWidget):
    OVERFLOW_BG = QColor("#f39c12")   # orange — overflow columns
    CORRUPT_BG  = QColor("#e74c3c")   # red    — short lines
    FG_WHITE    = QColor("white")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlternatingRowColors(True)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._base_count = 0
        self._headers = []
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._on_context_menu)

    # ---- LOAD / SAVE ----

    def load_data(self, raw_text: str, fields: list):
        self.clear()
        self._base_count = len(fields)

        lines = [ln for ln in raw_text.splitlines() if ln.strip()]
        split = [ln.split("\t") for ln in lines]
        max_cols = max([len(fields)] + [len(p) for p in split]) if split else len(fields)

        self._headers = list(fields) + [
            f"Field {len(fields) + i + 1}" for i in range(max_cols - len(fields))
        ]
        self.setColumnCount(max_cols)
        self.setHorizontalHeaderLabels(self._headers)
        self.setRowCount(len(split))

        for row, parts in enumerate(split):
            short = len(parts) < len(fields)
            for col in range(max_cols):
                val = parts[col] if col < len(parts) else ""
                item = QTableWidgetItem(val)
                if col >= len(fields):
                    item.setBackground(self.OVERFLOW_BG)
                    item.setForeground(self.FG_WHITE)
                elif short:
                    item.setBackground(self.CORRUPT_BG)
                    item.setForeground(self.FG_WHITE)
                self.setItem(row, col, item)

    def get_raw_text(self) -> str:
        lines = []
        for row in range(self.rowCount()):
            parts = []
            for col in range(self.columnCount()):
                item = self.item(row, col)
                parts.append(item.text() if item else "")
            while len(parts) > self._base_count and parts[-1] == "":
                parts.pop()
            lines.append("\t".join(parts))
        return "\n".join(lines)

    def get_base_field_count(self) -> int:
        return self._base_count

    # ---- OVERFLOW OPERATIONS ----

    def delete_overflow_column(self, col: int):
        if col < self._base_count: return
        self.removeColumn(col)
        self._headers.pop(col)
        self.setHorizontalHeaderLabels(self._headers)

    def merge_columns_into(self, source_cols: list, target_col: int) -> bool:
        """
        Append source_cols (left-to-right) into target_col with space separation.
        Never overwrites existing target_col content.
        """
        hardcoded = [c for c in source_cols if c < self._base_count]
        if len(hardcoded) > 1:
            return False

        for row in range(self.rowCount()):
            tgt = self.item(row, target_col)
            target_text = (tgt.text() if tgt else "").strip()

            source_parts = []
            for c in source_cols:
                if c == target_col:
                    continue
                it = self.item(row, c)
                val = (it.text() if it else "").strip()
                if val:
                    source_parts.append(val)

            # Append overflow to existing target text with space separation
            combined_parts = []
            if target_text:
                combined_parts.append(target_text)
            combined_parts.extend(source_parts)
            merged = " ".join(combined_parts)

            if tgt is None:
                tgt = QTableWidgetItem()
                self.setItem(row, target_col, tgt)
            tgt.setText(merged)

        for c in sorted([c for c in source_cols if c != target_col], reverse=True):
            self.removeColumn(c)
            self._headers.pop(c)
        self.setHorizontalHeaderLabels(self._headers)
        return True

    # ---- CONTEXT MENU ----

    def _on_context_menu(self, pos):
        idx = self.indexAt(pos)
        if not idx.isValid(): return
        col = idx.column()
        if col < self._base_count: return

        menu = QMenu(self)
        del_act = menu.addAction("🗑️ Delete this overflow column")
        merge_menu = menu.addMenu("➡️ Merge this column into…")
        merge_actions = {}
        for target in range(self.columnCount()):
            if target == col: continue
            label = self._headers[target] if target < len(self._headers) else f"Col {target}"
            merge_actions[merge_menu.addAction(label)] = target

        chosen = menu.exec(self.viewport().mapToGlobal(pos))
        if chosen is del_act:
            self.delete_overflow_column(col)
        elif chosen in merge_actions:
            self.merge_columns_into([col], merge_actions[chosen])