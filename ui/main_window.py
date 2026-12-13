import json
import sys
from datetime import datetime
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread

from PyQt6 import QtCore as C, QtGui as G, QtWidgets as W

from holidays import fetcher
from holidays.scheduler import compute_smart_holiday_days, time_until
from ui.settings import Settings
from ui.theme import stylesheet, title_colors
from ui.titlebar import TitleBar, resize_hit
from ui.tray import Tray
from utils import autostart
from utils.storage import DATA, DEFAULTS, ROOT, load_config, write_atomic

Qt = C.Qt


def label(text, role="secondary"):
    widget = W.QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(role)
    return widget


def card(name):
    frame = W.QFrame()
    frame.setObjectName(name)
    layout = W.QVBoxLayout(frame)
    layout.setContentsMargins(20, 14, 20, 14)
    layout.setSpacing(4)
    return frame, layout


def countdown(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}"


class MainWindow(W.QMainWindow):
    def __init__(self, config_path=DATA / "config.json"):
        super().__init__()
        self.path = Path(config_path)
        self.config = load_config(self.path)
        for key in ("offwork_mid_time", "offwork_time"):
            value = C.QTime.fromString(self.config[key].strip(), "H:m")
            self.config[key] = value.toString("HH:mm") if value.isValid() else DEFAULTS[key]
        self.locked = False
        self.busy = False
        self.quitting = False
        self.rows = []
        self.results = SimpleQueue()
        self.setWindowTitle("节假日倒计时")
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setWindowIcon(G.QIcon(str(ROOT / "icon.ico")))
        self.setMinimumSize(740, 475)
        self.resize(820, 620)
        self.build_ui()
        self.tray = Tray(self)
        self.poll = C.QTimer(self, interval=100)
        self.poll.timeout.connect(self.receive)
        self.clock = C.QTimer(self, interval=1000)
        self.clock.timeout.connect(self.tick)
        self.sync = C.QTimer(self)
        self.sync.timeout.connect(self.refresh)
        self.theme_timer = C.QTimer(self, interval=3000)
        self.theme_timer.timeout.connect(self.tray.update_icon)
        self.apply_settings()
        G.QGuiApplication.styleHints().colorSchemeChanged.connect(self.apply_theme)
        self.pin.setChecked(self.config["topmost"])
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.pin.isChecked())
        self.pin.clicked.connect(self.toggle_pin)
        self.lock.clicked.connect(self.toggle_lock)
        self.restoreGeometry(C.QByteArray.fromBase64(self.config["geometry"].encode()))
        if self.config["locked"]:
            self.toggle_lock(True)

    def build_ui(self):
        central = W.QWidget()
        self.setCentralWidget(central)
        outer = W.QVBoxLayout(central)
        outer.setContentsMargins(0, 2, 0, 0)
        outer.setSpacing(0)
        self.title = TitleBar(self)
        outer.addWidget(self.title)
        separator = W.QFrame(objectName="titleSeparator")
        separator.setFixedHeight(1)
        outer.addWidget(separator)
        self.pin, self.lock, self.options = self.title.pin, self.title.lock, self.title.options
        self.save_timer = C.QTimer(self, interval=300, singleShot=True)
        self.save_timer.timeout.connect(self.save)
        self.title.opacity.valueChanged.connect(self.change_opacity)
        layout = W.QVBoxLayout()
        outer.addLayout(layout, 1)
        layout.setContentsMargins(20, 7, 20, 14)
        layout.setSpacing(14)

        cards = W.QHBoxLayout()
        cards.setSpacing(14)
        holiday, left = card("holiday")
        self.upcoming = label("下一个假期")
        self.remaining = label("正在加载…", "value")
        self.dates = label("正在读取本地日历")
        for widget in (self.upcoming, self.remaining, self.dates):
            left.addWidget(widget)
        work, right = card("work")
        self.shift = label("今日下班")
        self.timer_text = label("--:--:--", "clock")
        right.addWidget(self.shift)
        right.addWidget(self.timer_text)
        times = W.QHBoxLayout()
        times.setSpacing(8)
        self.times = {}
        for name, key in [("午间", "offwork_mid_time"), ("晚间", "offwork_time")]:
            edit = W.QTimeEdit(C.QTime.fromString(self.config[key], "HH:mm"))
            edit.setDisplayFormat("HH:mm")
            edit.setAccessibleName(name + "下班时间")
            edit.setToolTip("点击修改" + name + "下班时间")
            edit.setKeyboardTracking(False)
            edit.setButtonSymbols(W.QAbstractSpinBox.ButtonSymbols.NoButtons)
            edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
            edit.setFixedSize(64, 26)
            edit.timeChanged.connect(lambda value, k=key: self.change_time(k, value))
            self.times[key] = edit
            times.addWidget(label(name))
            times.addWidget(edit)
            times.addSpacing(4)
        times.addStretch()
        right.addLayout(times)
        cards.addWidget(holiday, 1)
        cards.addWidget(work, 1)
        layout.addLayout(cards)

        panel, content = card("list")
        bar = W.QHBoxLayout()
        bar.addWidget(label("假期安排", "section"))
        bar.addStretch()
        self.reload = W.QPushButton("刷新日历")
        # Keep the heading and table in place while the lock hides this button.
        policy = self.reload.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.reload.setSizePolicy(policy)
        self.reload.clicked.connect(self.refresh)
        bar.addWidget(self.reload)
        content.addLayout(bar)
        self.table = W.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["节日", "日期", "放假天数", "扣除调休", "再扣除周末", "倒计时"])
        self.table.setShowGrid(False)
        self.table.setSelectionMode(W.QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(38)
        head = self.table.horizontalHeader()
        head.setSectionsClickable(False)
        head.setSectionResizeMode(W.QHeaderView.ResizeMode.Stretch)
        for col, size in [(1, 174), (5, 135)]:
            head.setSectionResizeMode(col, W.QHeaderView.ResizeMode.Fixed)
            head.resizeSection(col, size)
        self.empty = label("正在加载假期安排…")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content.addWidget(self.empty, 1)
        content.addWidget(self.table, 1)
        self.table.hide()
        layout.addWidget(panel, 1)
        footer = W.QHBoxLayout()
        self.stats = label("")
        self.status = label("正在同步…")
        footer.addWidget(self.stats)
        footer.addStretch()
        footer.addWidget(self.status)
        layout.addLayout(footer)

    def start(self, login=False):
        self.tray.show()
        if self.locked or not (login and self.config["start_hidden"] and self.tray.isSystemTrayAvailable()):
            self.show()
        self.clock.start()
        self.theme_timer.start()
        self.refresh(initial=True)

    def apply_theme(self):
        self.setStyleSheet(stylesheet(self.config["theme"]))
        self.title.update_icons(*title_colors(self.config["theme"]))

    def change_opacity(self, value):
        self.title.percent.setText(f"{value}%")
        self.config["opacity"] = value / 100
        self.setWindowOpacity(self.config["opacity"])
        self.save_timer.start()

    def change_time(self, key, value):
        self.config[key] = value.toString("HH:mm")
        self.tick()
        self.save_timer.start()

    def apply_settings(self):
        self.apply_theme()
        self.setWindowOpacity(self.config["opacity"])
        self.sync.start(self.config["refresh_interval_minutes"] * 60000)
        self.tick()

    def settings(self):
        if self.locked or W.QApplication.activeModalWidget():
            return
        dialog = Settings(self)
        if dialog.exec():
            self.apply_settings()
            self.save()
        dialog.deleteLater()

    def set_startup(self, enabled):
        if self.locked or sys.platform != "win32":
            return False
        try:
            autostart.set_enabled(enabled)
            return True
        except OSError as exc:
            W.QMessageBox.warning(W.QApplication.activeModalWidget() or self, "无法修改启动项", str(exc))
            return False

    def save(self):
        if not self.isMinimized() and not self.locked:
            self.config["geometry"] = bytes(self.saveGeometry().toBase64()).decode()
        self.config.update(locked=self.locked, topmost=self.pin.isChecked())
        try:
            write_atomic(self.path, json.dumps(self.config, indent=2, ensure_ascii=False))
        except OSError:
            self.status.setText("设置保存失败，请检查目录权限")

    def toggle_pin(self, checked):
        if self.locked:
            return
        flag = Qt.WindowType.WindowStaysOnTopHint
        handle = self.windowHandle()
        if handle is None:
            # A login launch can start in the tray before a native window exists.
            self.setWindowFlag(flag, checked)
        else:
            # QWidget.setWindowFlag hides a visible window. Update the native
            # window in place, then mirror only this bit in QWidget's flags.
            handle.setFlag(flag, checked)
            flags = self.windowFlags()
            self.overrideWindowFlags(flags | flag if checked else flags & ~flag)
        self.save()

    def toggle_lock(self, checked):
        if checked == self.locked:
            return
        visible = self.isVisible()
        self.tray.click.stop()
        if checked:
            if self.isMinimized() or (not visible and self.tray.isVisible()):
                self.restore()
                visible = True
            self.before_lock = self.saveGeometry()
            self.config["geometry"] = bytes(self.before_lock.toBase64()).decode()
            rect = self.geometry()
            self.setWindowState(Qt.WindowState.WindowNoState)
            self.setFixedSize(rect.size())
            self.setGeometry(rect)
            self.anchor = rect.topLeft()
        else:
            self.locked = False
            self.setMaximumSize(16777215, 16777215)
            self.setMinimumSize(740, 475)
            self.restoreGeometry(self.before_lock)
        self.locked = checked
        self.title.set_locked(checked)
        for edit in self.times.values():
            edit.setEnabled(not checked)
        self.reload.setVisible(not checked)
        self.reload.setEnabled(not checked and not self.busy)
        self.table.setEnabled(not checked)
        self.tray.sync()
        if visible:
            self.show()
        self.save()

    def moveEvent(self, event):
        super().moveEvent(event)
        if self.locked and self.isVisible() and self.geometry().topLeft() != self.anchor:
            # Keep the unlock button reachable if the active monitor disappears.
            area = self.screen().availableGeometry()
            if not any(screen.availableGeometry().contains(
                    self.anchor + self.lock.mapTo(self, self.lock.rect().center()))
                    for screen in G.QGuiApplication.screens()):
                self.anchor = C.QPoint(area.right() - self.width(), area.top())
            self.setGeometry(C.QRect(self.anchor, self.size()))

    def nativeEvent(self, event_type, message):
        if sys.platform == "win32" and not self.quitting:
            from ctypes.wintypes import MSG
            msg = MSG.from_address(int(message))
            if not self.locked:
                if msg.message == 0x0084 and not self.isMaximized():
                    hit = resize_hit(self, msg.lParam)
                    if hit:
                        return True, hit
                return False, 0
            # Block system-menu and keyboard requests, including Alt+F4 and Win+Down.
            if msg.message == 0x0010 or (msg.message == 0x0112 and
                    (msg.wParam & 0xfff0) in (0xf000, 0xf010, 0xf020, 0xf030, 0xf060)):
                return True, 0
        return False, 0

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == C.QEvent.Type.WindowStateChange:
            self.title.update_maximize()
        if (event.type() == C.QEvent.Type.WindowStateChange and self.locked
                and (self.isMinimized() or self.isMaximized())):
            self.showNormal()

    def restore(self):
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

    def toggle_visible(self):
        if self.locked:
            return
        if self.isVisible() and not self.isMinimized() and self.tray.isSystemTrayAvailable():
            self.save()
            self.hide()
        else:
            self.restore()

    def closeEvent(self, event):
        if self.quitting:
            event.accept()
            return
        event.ignore()
        if self.locked:
            return
        if self.config["close_to_tray"] and self.tray.isSystemTrayAvailable() and self.tray.isVisible():
            self.hide()
            if self.config["tray_tip"]:
                self.tray.showMessage("节假日倒计时", "已隐藏至托盘，单击图标即可恢复。")
                self.config["tray_tip"] = False
            self.save()
        else:
            self.quit()

    def quit(self):
        if not self.locked:
            self.quitting = True
            W.QApplication.quit()

    def shutdown(self):
        self.save()
        self.tray.hide()

    def refresh(self, *, initial=False):
        if self.busy:
            return
        self.busy = True
        self.reload.setEnabled(False)
        self.status.setText("正在同步…")
        args = (self.config["ics_url"], self.path.with_name("holiday_data.ics"), self.results, initial)
        Thread(target=fetcher.refresh, args=args, daemon=True).start()
        self.poll.start()

    def receive(self):
        try:
            rows, status, finished = self.results.get_nowait()
        except Empty:
            return
        if finished:
            self.poll.stop()
            self.busy = False
            self.reload.setEnabled(not self.locked)
        if rows is None and self.rows:
            status += " · 显示本地日历"
        self.status.setText(status)
        if rows is not None or not self.rows:
            self.display(rows or [])

    def display(self, rows):
        self.rows = rows
        self.empty.setVisible(not rows)
        self.table.setVisible(bool(rows))
        self.table.setRowCount(len(rows))
        for index, h in enumerate(rows):
            dates = f"{h.begin:%Y.%m.%d}"
            if h.begin.date() != h.end.date():
                dates += f" – {h.end:%m.%d}"
            values = (h.name, dates, h.duration, h.days_excl_makeup, h.days_excl_makeup_weekend, "")
            for col, value in enumerate(values):
                item = W.QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(index, col, item)
        if rows:
            total, adjusted, net = compute_smart_holiday_days(rows)
            self.stats.setText(f"总计 {total} 天     扣除调休 {adjusted} 天     再扣除周末 {net} 天")
        else:
            self.stats.clear()
            self.empty.setText("暂无后续假期，请检查网络或稍后刷新日历")
            self.upcoming.setText("下一个假期")
            self.remaining.setText("暂无安排")
            self.dates.setText("等待日历更新")
        self.tick()

    def tick(self):
        now = datetime.now()
        if self.rows and self.rows[0].end.date() < now.date():
            self.display([h for h in self.rows if h.end.date() >= now.date()])
            return
        tip = [f"节假日倒计时 v{W.QApplication.applicationVersion()}"]
        for index, h in enumerate(self.rows):
            delta = time_until(h.begin, now)
            active = delta.total_seconds() <= 0
            value = "进行中" if active else f"{delta.days}天 {countdown(delta.seconds)}"
            self.table.item(index, 5).setText(value)
            if index == 0:
                self.upcoming.setText("当前假期" if active else "下一个假期")
                days = delta.days
                if active:
                    state = "进行中"
                elif days:
                    hours = delta.seconds // 3600
                    state = f"还有 {days} 天" + (f" {hours} 小时" if hours else "")
                else:
                    state = "明天放假"
                title = f"{h.name}   {state}"
                self.remaining.setText(title)
                dates = f"{h.begin:%m月%d日}"
                if h.duration > 1:
                    dates += f" – {h.end:%m月%d日}"
                self.dates.setText(f"{dates}    共 {h.duration} 天")
                tip.append(title)
        mid, night = self.config["offwork_mid_time"], self.config["offwork_time"]
        shifts = sorted([(mid, "午间"), (night, "晚间")])
        upcoming = []
        for text, period in shifts:
            hour, minute = map(int, text.split(":"))
            seconds = (now.replace(hour=hour, minute=minute, second=0, microsecond=0) - now).total_seconds()
            if seconds > 0:
                upcoming.append((period, countdown(seconds)))
                tip.append(f"{period}下班还有 {countdown(seconds)}")
        if upcoming:
            period, remaining = upcoming[0]
            self.shift.setText(f"距{period}下班")
            self.timer_text.setText(remaining)
            if len(upcoming) == 2:
                self.shift.setText(f"距{period}下班      ·      距{upcoming[1][0]}下班 {upcoming[1][1]}")
        else:
            self.shift.setText("今日下班")
            self.timer_text.setText("已下班")
            tip.append("今日已下班")
        self.tray.setToolTip("\n".join(tip))
