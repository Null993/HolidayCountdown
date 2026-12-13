import sys

from PyQt6 import QtCore as C, QtGui as G, QtWidgets as W

from utils import autostart


def light_taskbar():
    if sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
                return bool(winreg.QueryValueEx(key, "SystemUsesLightTheme")[0])
        except OSError:
            pass
    return G.QGuiApplication.styleHints().colorScheme() != C.Qt.ColorScheme.Dark


def calendar_icon(light):
    """Render each native size separately to keep the calendar legible at 100–300% DPI."""
    icon = G.QIcon()
    ink, paper = ("#172337", "#ffffff") if light else ("#f6f9ff", "#182339")
    for size in (16, 20, 24, 32, 40, 48, 64):
        pix = G.QPixmap(size, size)
        pix.fill(C.Qt.GlobalColor.transparent)
        painter = G.QPainter(pix)
        painter.setRenderHint(G.QPainter.RenderHint.Antialiasing)
        painter.scale(size / 16, size / 16)
        painter.setPen(C.Qt.PenStyle.NoPen)
        painter.setBrush(G.QColor(ink))
        painter.drawRoundedRect(C.QRectF(1, 2, 14, 13), 2, 2)
        for x in (4, 10):
            painter.drawRoundedRect(C.QRectF(x, 0, 2, 4), 1, 1)
        painter.fillRect(3, 6, 10, 7, G.QColor(paper))
        painter.setPen(G.QPen(G.QColor(ink), 1.6, C.Qt.PenStyle.SolidLine,
                              C.Qt.PenCapStyle.RoundCap, C.Qt.PenJoinStyle.RoundJoin))
        painter.drawPolyline(G.QPolygonF([C.QPointF(5, 9), C.QPointF(7, 11), C.QPointF(11, 8)]))
        painter.end()
        icon.addPixmap(pix)
    return icon


class Tray(W.QSystemTrayIcon):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.light = None
        self.update_icon()
        self.setToolTip("节假日倒计时")
        self.menu = W.QMenu(window)
        self.setContextMenu(self.menu)
        self.menu.aboutToShow.connect(self.sync)
        self.toggle = self.menu.addAction("显示主窗口", window.toggle_visible)
        self.refresh = self.menu.addAction("刷新假期", window.refresh)
        self.pin = self.menu.addAction("窗口置顶", window.pin.click)
        self.pin.setCheckable(True)
        self.lock = self.menu.addAction("锁定窗口", window.lock.click)
        self.startup = self.menu.addAction("开机自启")
        self.startup.triggered.connect(window.set_startup)
        self.startup.setCheckable(True)
        self.settings = self.menu.addAction("设置", window.settings)
        self.menu.addSeparator()
        self.exit = self.menu.addAction("退出", window.quit)
        self.activated.connect(self.activate)
        self.click = C.QTimer(self, singleShot=True)
        self.click.timeout.connect(window.toggle_visible)

    def update_icon(self):
        light = light_taskbar()
        if self.light != light:
            self.light = light
            self.setIcon(calendar_icon(light))

    def sync(self):
        w = self.window
        self.click.stop()
        for action in self.menu.actions():
            action.setVisible(not w.locked or action == self.lock)
        self.startup.setVisible(not w.locked and sys.platform == "win32")
        self.startup.setChecked(autostart.enabled())
        self.pin.setChecked(w.pin.isChecked())
        self.refresh.setEnabled(not w.busy)
        self.toggle.setText("隐藏主窗口" if w.isVisible() and not w.isMinimized() else "显示主窗口")
        self.lock.setText("解除锁定" if w.locked else "锁定窗口")

    def activate(self, reason):
        if self.window.locked:
            return
        if reason == self.ActivationReason.Trigger:
            self.click.start(W.QApplication.doubleClickInterval())
        elif reason == self.ActivationReason.DoubleClick:
            self.click.stop()
            self.window.restore()
