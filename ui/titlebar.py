"""Client-side Windows title bar. Use native system moves and edge resizing."""
from PyQt6 import QtCore as C, QtGui as G, QtWidgets as W

Qt = C.Qt


def state_icon(kind, ink, accent):
    """Supply both Qt button states, including for changes made via the tray."""
    icon = G.QIcon()
    for checked in (False, True):
        pixmap = G.QPixmap(72, 72)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = G.QPainter(pixmap)
        p.setRenderHint(G.QPainter.RenderHint.Antialiasing)
        p.scale(4, 4)
        color = G.QColor(accent if checked else ink)
        p.setPen(G.QPen(color, 1.5, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        if kind == "pin":
            if not checked:
                p.translate(9, 9)
                p.rotate(40)
                p.translate(-9, -9)
            else:
                p.setBrush(color)
            p.drawPolygon(G.QPolygonF([C.QPointF(x, y) for x, y in (
                (5, 2), (13, 2), (12, 4), (12, 8), (15, 11), (3, 11), (6, 8), (6, 4)
            )]))
            p.drawLine(9, 11, 9, 16)
        else:
            shackle = G.QPainterPath(C.QPointF(5.5, 8))
            top = 2 if checked else 1
            shackle.lineTo(5.5, top + 3)
            shackle.arcTo(C.QRectF(5.5, top, 7, 6), 180, -180)
            if checked:
                shackle.lineTo(12.5, 8)
            p.drawPath(shackle)
            if checked:
                p.setBrush(color)
            p.drawRoundedRect(C.QRectF(3, 8, 12, 8), 2, 2)
            if checked:
                p.setCompositionMode(G.QPainter.CompositionMode.CompositionMode_Clear)
            p.drawLine(9, 11, 9, 13)
        p.end()
        state = G.QIcon.State.On if checked else G.QIcon.State.Off
        icon.addPixmap(pixmap, G.QIcon.Mode.Normal, state)
    return icon


class TitleBar(W.QWidget):
    def __init__(self, window):
        super().__init__(window)
        self.setObjectName("titleBar")
        self.setFixedHeight(48)
        self.row = W.QHBoxLayout(self)
        self.row.setContentsMargins(18, 0, 6, 0)
        self.row.setSpacing(3)
        mark = W.QLabel("\ue787", objectName="brand")
        self.row.addWidget(mark)
        self.row.addSpacing(5)
        self.row.addWidget(W.QLabel(window.windowTitle(), objectName="heading"))
        self.row.addStretch()

        self.transparency = W.QWidget()
        controls = W.QHBoxLayout(self.transparency)
        controls.setContentsMargins(0, 0, 12, 0)
        controls.setSpacing(8)
        controls.addWidget(W.QLabel("透明度", objectName="secondary"))
        self.opacity = W.QSlider(Qt.Orientation.Horizontal)
        self.opacity.setAccessibleName("窗口透明度")
        self.opacity.setRange(30, 100)
        self.opacity.setFixedWidth(96)
        self.opacity.setValue(round(window.config["opacity"] * 100))
        controls.addWidget(self.opacity)
        self.percent = W.QLabel(f"{self.opacity.value()}%", objectName="secondary")
        self.percent.setFixedWidth(38)
        controls.addWidget(self.percent)
        self.row.addWidget(self.transparency)
        self.pin = self.button("", "窗口置顶")
        self.pin.setCheckable(True)
        self.pin.toggled.connect(self.update_pin)
        self.options = self.button("\ue713", "设置")
        self.options.clicked.connect(window.settings)
        self.lock = self.button("", "锁定窗口")
        self.lock.setCheckable(True)
        self.divider = W.QFrame(objectName="divider")
        self.divider.setFixedSize(1, 18)
        self.row.addSpacing(6)
        self.row.addWidget(self.divider)
        self.row.addSpacing(6)
        self.minimum = self.button("\ue921", "最小化")
        self.minimum.clicked.connect(window.showMinimized)
        self.maximum = self.button("\ue922", "最大化")
        self.maximum.clicked.connect(self.toggle_maximized)
        self.close_button = self.button("\ue8bb", "关闭")
        self.close_button.setObjectName("close")
        self.close_button.clicked.connect(window.close)

    def button(self, glyph, name):
        button = W.QPushButton(glyph)
        button.setToolTip(name)
        button.setAccessibleName(name)
        button.setFixedSize(36, 32)
        self.row.addWidget(button)
        return button

    def update_icons(self, ink, accent):
        for button, kind in ((self.pin, "pin"), (self.lock, "lock")):
            button.setIconSize(C.QSize(18, 18))
            button.setIcon(state_icon(kind, ink, accent))

    def update_pin(self, checked):
        self.pin.setToolTip("取消置顶" if checked else "窗口置顶")
        self.pin.setAccessibleName(self.pin.toolTip())

    def set_locked(self, locked):
        for widget in (self.pin, self.options, self.transparency, self.divider,
                       self.minimum, self.maximum, self.close_button):
            widget.setEnabled(not locked)
            widget.setVisible(not locked)
        self.lock.setChecked(locked)
        self.lock.setText("解除锁定" if locked else "")
        self.lock.setObjectName("unlock" if locked else "")
        self.lock.setFixedWidth(100 if locked else 36)
        self.lock.setToolTip("解除锁定" if locked else "锁定窗口")
        self.lock.setAccessibleName(self.lock.toolTip())
        self.lock.style().unpolish(self.lock)
        self.lock.style().polish(self.lock)

    def update_maximize(self):
        maximized = self.window().isMaximized()
        self.maximum.setText("\ue923" if maximized else "\ue922")
        self.maximum.setToolTip("还原" if maximized else "最大化")
        self.maximum.setAccessibleName(self.maximum.toolTip())

    def toggle_maximized(self):
        window = self.window()
        if not window.locked:
            window.showNormal() if window.isMaximized() else window.showMaximized()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_maximized()

    def mousePressEvent(self, event):
        window = self.window()
        if not window.locked and event.button() == Qt.MouseButton.LeftButton:
            window.windowHandle().startSystemMove()


def resize_hit(window, lparam):
    """WM_NCHITTEST carries signed physical screen coordinates, including on secondary monitors."""
    from ctypes import byref, c_short, windll, wintypes
    rect = wintypes.RECT()
    windll.user32.GetWindowRect(wintypes.HWND(int(window.winId())), byref(rect))
    x, y = c_short(lparam).value, c_short(lparam >> 16).value
    border = round(6 * window.devicePixelRatioF())
    col = 0 if x < rect.left + border else 2 if x >= rect.right - border else 1
    row = 0 if y < rect.top + border else 2 if y >= rect.bottom - border else 1
    # HTTOPLEFT, HTTOP, HTTOPRIGHT / HTLEFT, client, HTRIGHT / bottom edge
    return ((13, 12, 14), (10, 0, 11), (16, 15, 17))[row][col]
