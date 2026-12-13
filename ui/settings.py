import sys

from PyQt6 import QtCore as C, QtGui as G, QtWidgets as W

from utils import autostart


class CheckBox(W.QCheckBox):
    """Keep the native keyboard and accessibility behavior with a high-contrast tick."""
    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.isChecked():
            return
        opt = W.QStyleOptionButton()
        self.initStyleOption(opt)
        rect = self.style().subElementRect(W.QStyle.SubElement.SE_CheckBoxIndicator, opt, self)
        painter = G.QPainter(self)
        painter.setRenderHint(G.QPainter.RenderHint.Antialiasing)
        painter.translate(rect.topLeft())
        painter.scale(rect.width() / 18, rect.height() / 18)
        painter.setPen(G.QPen(G.QColor("white"), 2, C.Qt.PenStyle.SolidLine,
                              C.Qt.PenCapStyle.RoundCap, C.Qt.PenJoinStyle.RoundJoin))
        painter.drawPolyline(G.QPolygonF([C.QPointF(4.5, 9), C.QPointF(8, 12.5), C.QPointF(14, 5.5)]))
        painter.end()


class Settings(W.QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.setWindowTitle("设置")
        self.setMinimumWidth(360)
        config = window.config
        form = W.QFormLayout(self)
        form.setContentsMargins(22, 22, 22, 22)
        form.setSpacing(14)
        self.theme = W.QComboBox()
        for text, key in [("跟随系统", "system"), ("浅色", "light"), ("深色", "dark")]:
            self.theme.addItem(text, key)
        self.theme.setCurrentIndex(max(0, self.theme.findData(config["theme"])))
        form.addRow("外观", self.theme)
        self.interval = W.QSpinBox()
        self.interval.setRange(1, 1440)
        self.interval.setSuffix(" 分钟")
        self.interval.setValue(config["refresh_interval_minutes"])
        form.addRow("日历同步间隔", self.interval)
        self.startup = CheckBox("登录 Windows 时自动启动")
        self.startup.setChecked(autostart.enabled())
        if sys.platform == "win32":
            form.addRow(self.startup)
        self.checks = {}
        for key, text in [("start_hidden", "自动启动时隐藏到托盘"), ("close_to_tray", "关闭窗口时隐藏到托盘")]:
            check = CheckBox(text)
            check.setChecked(config[key])
            self.checks[key] = check
            form.addRow(check)
        hidden = self.checks["start_hidden"]
        hidden.setEnabled(self.startup.isChecked())
        self.startup.toggled.connect(hidden.setEnabled)
        buttons = W.QDialogButtonBox()
        buttons.addButton("保存", buttons.ButtonRole.AcceptRole)
        buttons.addButton("取消", buttons.ButtonRole.RejectRole)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def save(self):
        window = self.parent()
        if self.startup.isChecked() != autostart.enabled():
            if not window.set_startup(self.startup.isChecked()):
                return
        config = window.config
        config.update(theme=self.theme.currentData(), refresh_interval_minutes=self.interval.value())
        config.update({key: check.isChecked() for key, check in self.checks.items()})
        self.accept()
