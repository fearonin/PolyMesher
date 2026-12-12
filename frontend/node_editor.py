import math
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QGraphicsView, QGraphicsScene, QGraphicsItem,
    QGraphicsRectItem, QGraphicsEllipseItem, QGraphicsPathItem, QLabel, QMenu
)
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QBrush, QPen, QColor, QFont, QPainterPath, QFontMetrics

def get_target_type(port_id: str) -> str:
    """Determine target based on ID structure (Space / Space/Cat / Space/Cat/Src)."""
    slash_count = port_id.count("/")
    if slash_count == 2: return "Sources"
    elif slash_count == 1: return "Categories"
    else: return "Spaces"

class PortItem(QGraphicsEllipseItem):
    def __init__(self, parent, is_output=False, port_id="", service=None):
        super().__init__(-10, -10, 20, 20, parent)
        self.is_output = is_output
        self.port_id = port_id
        self.service = service
        self.connections = []
        
        self.setBrush(QBrush(QColor("#f39c12") if is_output else QColor("#e74c3c")))
        self.setPen(QPen(Qt.white, 2))
        self.setAcceptHoverEvents(True)
        self.setZValue(100)
        self.setCursor(Qt.CrossCursor)

    def hoverEnterEvent(self, event):
        self.setScale(1.5)
        self.setPen(QPen(QColor("#f1c40f"), 3))
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self.setScale(1.0)
        self.setPen(QPen(Qt.white, 2))
        super().hoverLeaveEvent(event)

    def contextMenuEvent(self, event):
        if self.connections:
            menu = QMenu()
            action = menu.addAction("❌ Disconnect")
            if menu.exec(event.screenPos()) == action:
                for conn in list(self.connections):
                    target_type = get_target_type(conn.end_port.port_id)
                    if self.service:
                        self.service.notetypes.set_link(target_type, conn.end_port.port_id, None)
                    conn.remove()


class NodeItem(QGraphicsRectItem):
    def __init__(self, text, target_id="", service=None, node_type="src"):
        self.text = text
        self.target_id = target_id
        self.node_type = node_type
        
        font = QFont("Arial", 10)
        fm = QFontMetrics(font)
        width = max(140, fm.horizontalAdvance(text) + 40)
        height = 40
        
        super().__init__(0, 0, width, height)
        
        # Color coding based on hierarchy
        if node_type == "nt":
            color = "#3498db" # Blue
        elif node_type == "space":
            color = "#27ae60" # Dark Green
        elif node_type == "cat":
            color = "#16a085" # Teal
        else:
            color = "#2ecc71" # Light Green (Source)

        self.setBrush(QBrush(QColor(color)))
        self.setPen(QPen(QColor("#1a252f"), 2))
        self.setFlag(QGraphicsRectItem.ItemIsMovable)
        self.setFlag(QGraphicsRectItem.ItemIsSelectable)
        self.setFlag(QGraphicsRectItem.ItemSendsGeometryChanges)

        if self.node_type == "nt":
            self.port = PortItem(self, is_output=True, port_id=self.text, service=service)
            self.port.setPos(width, height / 2)
        else:
            self.port = PortItem(self, is_output=False, port_id=self.target_id, service=service)
            self.port.setPos(0, height / 2)

    def paint(self, painter, option, widget):
        painter.setBrush(self.brush())
        painter.setPen(self.pen())
        painter.drawRoundedRect(self.rect(), 5, 5)
        
        painter.setPen(Qt.white)
        painter.setFont(QFont("Arial", 10, QFont.Bold))
        painter.drawText(self.rect(), Qt.AlignCenter, self.text)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            for conn in self.port.connections:
                conn.update_path()
        return super().itemChange(change, value)


class ConnectionItem(QGraphicsPathItem):
    def __init__(self, start_port, end_port):
        super().__init__()
        self.start_port = start_port
        self.end_port = end_port
        self.start_port.connections.append(self)
        self.end_port.connections.append(self)
        
        self.setPen(QPen(QColor("#ecf0f1"), 4, Qt.SolidLine, Qt.RoundCap))
        self.setZValue(-1)
        self.update_path()

    def update_path(self):
        p1 = self.start_port.scenePos()
        p2 = self.end_port.scenePos()
        path = QPainterPath(p1)
        dx = max(abs(p2.x() - p1.x()) * 0.5, 50)
        path.cubicTo(p1.x() + dx, p1.y(), p2.x() - dx, p2.y(), p2.x(), p2.y())
        self.setPath(path)
        self.update()

    def remove(self):
        if self in self.start_port.connections:
            self.start_port.connections.remove(self)
        if self in self.end_port.connections:
            self.end_port.connections.remove(self)
        if self.scene():
            self.scene().removeItem(self)


class NodeScene(QGraphicsScene):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.temp_wire = None
        self.start_port = None
        self.setBackgroundBrush(QBrush(QColor("#2b2b2b")))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            item = self.itemAt(event.scenePos(), self.views()[0].transform())
            if isinstance(item, PortItem) and item.is_output:
                self.start_port = item
                self.temp_wire = QGraphicsPathItem()
                self.temp_wire.setPen(QPen(QColor("#f1c40f"), 3, Qt.DashLine))
                self.temp_wire.setZValue(100)
                self.addItem(self.temp_wire)
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.temp_wire and self.start_port:
            p1 = self.start_port.scenePos()
            p2 = event.scenePos()
            path = QPainterPath(p1)
            dx = max(abs(p2.x() - p1.x()) * 0.5, 50)
            path.cubicTo(p1.x() + dx, p1.y(), p2.x() - dx, p2.y(), p2.x(), p2.y())
            self.temp_wire.setPath(path)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.temp_wire and self.start_port:
            items = self.items(event.scenePos())
            in_port = next((i for i in items if isinstance(i, PortItem) and not i.is_output), None)
            
            if in_port:
                self.create_connection(self.start_port, in_port)
            
            self.removeItem(self.temp_wire)
            self.temp_wire = None
            self.start_port = None
            return
        super().mouseReleaseEvent(event)

    def create_connection(self, out_port, in_port):
        for conn in list(in_port.connections):
            conn.remove()

        wire = ConnectionItem(out_port, in_port)
        self.addItem(wire)
        wire.update_path()

        target_type = get_target_type(in_port.port_id)
        self.service.notetypes.set_link(target_type, in_port.port_id, out_port.port_id)

    def contextMenuEvent(self, event):
        for item in self.items(event.scenePos()):
            if isinstance(item, ConnectionItem):
                menu = QMenu()
                action = menu.addAction("❌ Delete Wire")
                if menu.exec(event.screenPos()) == action:
                    item.remove()
                    target_type = get_target_type(item.end_port.port_id)
                    self.service.notetypes.set_link(target_type, item.end_port.port_id, None)
                return
        super().contextMenuEvent(event)


class NoteTypeLinkerDialog(QDialog):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Note Type Node Editor")
        self.resize(1100, 700) # Widened to fit 4 columns
        self.service = service
        
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Drag from the Yellow pin (Note Type) to a Red pin. Priority: Source > Category > Space. Right-click a wire to delete."))
        
        self.scene = NodeScene(service, self)
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(self.view.renderHints())
        self.view.setDragMode(QGraphicsView.NoDrag)
        layout.addWidget(self.view)

        self._populate()

    def _populate(self):
        self.scene.clear()
        
        # 1. Note Types (Left)
        y_types = 50
        for nt_name in self.service.notetypes.get_types().keys():
            item = NodeItem(nt_name, service=self.service, node_type="nt")
            item.setPos(50, y_types)
            self.scene.addItem(item)
            y_types += 80

        # 2. Spaces, Categories, Sources (Hierarchical layout)
        y_targets = 50
        tree = self.service.get_tree()
        links = self.service.notetypes.get_links()
        
        for space, cats in tree.items():
            # Space Node
            space_item = NodeItem(f"Space: {space}", target_id=space, service=self.service, node_type="space")
            space_item.setPos(350, y_targets)
            self.scene.addItem(space_item)
            y_targets += 60
            
            for cat, srcs in cats.items():
                # Category Node
                cat_id = f"{space}/{cat}"
                cat_item = NodeItem(f"Cat: {cat}", target_id=cat_id, service=self.service, node_type="cat")
                cat_item.setPos(600, y_targets)
                self.scene.addItem(cat_item)
                y_targets += 60
                
                for src in srcs:
                    # Source Node
                    src_id = f"{space}/{cat}/{src}"
                    src_item = NodeItem(f"Src: {src}", target_id=src_id, service=self.service, node_type="src")
                    src_item.setPos(850, y_targets)
                    self.scene.addItem(src_item)
                    y_targets += 60
            y_targets += 20 # Extra spacing between spaces

        self.scene.setSceneRect(self.scene.itemsBoundingRect())
        
        # 3. Draw existing wires
        for item in self.scene.items():
            if isinstance(item, NodeItem) and item.node_type == "nt":
                nt_name = item.text
                # Check Space links
                for target_id, linked_nt in links.get("Spaces", {}).items():
                    if linked_nt == nt_name:
                        target_item = next((i for i in self.scene.items() if isinstance(i, NodeItem) and i.target_id == target_id), None)
                        if target_item:
                            wire = ConnectionItem(item.port, target_item.port)
                            self.scene.addItem(wire)
                            wire.update_path()
                            
                # Check Category links
                for target_id, linked_nt in links.get("Categories", {}).items():
                    if linked_nt == nt_name:
                        target_item = next((i for i in self.scene.items() if isinstance(i, NodeItem) and i.target_id == target_id), None)
                        if target_item:
                            wire = ConnectionItem(item.port, target_item.port)
                            self.scene.addItem(wire)
                            wire.update_path()

                # Check Source links
                for target_id, linked_nt in links.get("Sources", {}).items():
                    if linked_nt == nt_name:
                        target_item = next((i for i in self.scene.items() if isinstance(i, NodeItem) and i.target_id == target_id), None)
                        if target_item:
                            wire = ConnectionItem(item.port, target_item.port)
                            self.scene.addItem(wire)
                            wire.update_path()