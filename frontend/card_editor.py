from PySide6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView
from PySide6.QtGui import QColor

class CardEditorWidget(QTableWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlternatingRowColors(True)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

    def load_data(self, raw_text: str, fields: list):
        self.clear()
        self.setColumnCount(len(fields))
        self.setHorizontalHeaderLabels(fields)
        self.setRowCount(0)

        lines = [ln for ln in raw_text.splitlines() if ln.strip()]
        self.setRowCount(len(lines))

        for row, line in enumerate(lines):
            parts = line.split("\t")
            is_corrupt = len(parts) != len(fields)

            for col in range(len(fields)):
                val = parts[col] if col < len(parts) else ""
                item = QTableWidgetItem(val)
                if is_corrupt:
                    item.setBackground(QColor("#e74c3c")) # Red for mismatch
                    item.setForeground(QColor("white"))
                self.setItem(row, col, item)

    def get_raw_text(self) -> str:
        lines = []
        for row in range(self.rowCount()):
            parts = []
            for col in range(self.columnCount()):
                item = self.item(row, col)
                parts.append(item.text() if item else "")
            # Trim trailing empties but keep required tabs
            lines.append("\t".join(parts))
        return "\n".join(lines)