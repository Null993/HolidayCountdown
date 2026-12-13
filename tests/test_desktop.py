import json
from datetime import datetime, timedelta
from pathlib import Path
from queue import SimpleQueue
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import requests

from PyQt6.QtCore import QSize, Qt, QTime
from PyQt6.QtTest import QSignalSpy, QTest
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QFrame, QLabel

from holidays import fetcher
from ui.main_window import MainWindow
from ui.tray import calendar_icon
from utils import autostart
from utils.storage import DEFAULTS, load_config


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)
        cls.app.setStyle("Fusion")

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "config.json"
        self.w = MainWindow(self.path)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.hide()
        self.w.deleteLater()
        self.app.processEvents()

    def test_pin_does_not_hide_or_recreate_window(self):
        w = self.w
        flag = Qt.WindowType.WindowStaysOnTopHint
        for maximized in (False, True):
            if maximized:
                w.showMaximized()
            self.app.processEvents()
            handle = w.windowHandle()
            changes = QSignalSpy(handle.visibleChanged)
            rect = w.geometry()
            for checked in (True, False):
                w.pin.click()
                self.app.processEvents()
                self.assertIs(w.windowHandle(), handle)
                self.assertEqual(len(changes), 0)
                self.assertEqual(w.geometry(), rect)
                self.assertEqual(w.isMaximized(), maximized)
                self.assertEqual(bool(handle.flags() & flag), checked)
                self.assertEqual(bool(w.windowFlags() & flag), checked)
                self.assertEqual(load_config(self.path)["topmost"], checked)

    def test_lock_preserves_calendar_layout(self):
        w = self.w
        heading = w.findChild(QLabel, "section")
        w.table.show()
        w.empty.hide()
        self.app.processEvents()
        before = heading.geometry(), w.table.geometry()
        for locked in (True, False):
            w.lock.click()
            self.app.processEvents()
            self.assertEqual(w.reload.isVisible(), not locked)
            self.assertEqual((heading.geometry(), w.table.geometry()), before)

    def test_lock_and_restore(self):
        w = self.w
        w.pin.click()
        self.app.processEvents()
        rect = w.geometry()
        w.lock.click()
        self.assertTrue(w.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        self.assertFalse(w.options.isEnabled())
        self.assertFalse(w.table.isEnabled())
        self.assertFalse(w.reload.isEnabled())
        self.assertFalse(w.pin.isEnabled())
        self.assertTrue(w.lock.isEnabled())
        self.assertEqual([a for a in w.tray.menu.actions() if a.isVisible()], [w.tray.lock])
        w.close()
        w.quit()
        w.toggle_visible()
        w.resize(1060, 820)
        w.move(50, 80)
        self.app.processEvents()
        self.assertTrue(w.isVisible())
        self.assertFalse(w.quitting)
        self.assertEqual(w.geometry(), rect)
        self.assertTrue(load_config(self.path)["locked"])
        w.tray.lock.trigger()
        self.app.processEvents()
        self.assertFalse(w.locked)
        self.assertTrue(w.options.isEnabled())
        self.assertTrue(w.pin.isChecked())
        self.assertTrue(w.table.isEnabled())
        self.assertEqual(w.geometry(), rect)
        self.assertGreater(w.maximumWidth(), rect.width())
        self.assertFalse(load_config(self.path)["locked"])

    def test_home_controls(self):
        w = self.w
        w.title.opacity.setValue(72)
        w.times["offwork_time"].setTime(QTime(19, 35))
        w.times["offwork_mid_time"].setTime(QTime(11, 45))
        QTest.qWait(420)
        self.assertAlmostEqual(w.windowOpacity(), .72, places=2)
        restored = MainWindow(self.path)
        self.assertEqual(restored.title.opacity.value(), 72)
        self.assertEqual(restored.times["offwork_time"].text(), "19:35")
        self.assertEqual(restored.times["offwork_mid_time"].text(), "11:45")
        restored.deleteLater()
        w.lock.click()
        self.assertFalse(w.title.opacity.isEnabled())
        self.assertFalse(w.title.close_button.isVisible())
        self.assertTrue(all(not e.isEnabled() for e in w.times.values()))
        w.lock.click()
        self.assertTrue(w.title.opacity.isEnabled())
        self.assertTrue(all(e.isEnabled() for e in w.times.values()))

    def test_title_bar(self):
        w = self.w
        self.assertTrue(w.windowFlags() & Qt.WindowType.FramelessWindowHint)
        w.title.maximum.click()
        self.assertTrue(w.isMaximized())
        w.title.maximum.click()
        self.assertFalse(w.isMaximized())
        w.title.minimum.click()
        self.assertTrue(w.isMinimized())
        w.restore()
        self.assertFalse(w.isMinimized())

    def test_title_separator_and_icons(self):
        w = self.w
        separator = w.findChild(QFrame, "titleSeparator")
        for theme, width in (("light", 740), ("dark", 960)):
            w.resize(width, 620)
            w.config["theme"] = theme
            w.apply_theme()
            self.app.processEvents()
            self.assertEqual(separator.x(), 0)
            self.assertEqual(separator.width(), w.centralWidget().width())
            self.assertEqual(separator.height(), 1)
            self.assertEqual(separator.y(), w.title.geometry().bottom() + 1)
            for button in (w.pin, w.lock):
                icon = button.icon()
                off = icon.pixmap(18, QIcon.Mode.Normal, QIcon.State.Off)
                on = icon.pixmap(18, QIcon.Mode.Normal, QIcon.State.On)
                self.assertFalse(off.isNull() or on.isNull())
                self.assertNotEqual(off.toImage(), on.toImage())
            w.tray.pin.trigger()
            self.assertEqual(w.pin.toolTip(), "取消置顶")
            w.tray.lock.trigger()
            self.assertTrue(w.lock.isChecked())
            self.assertEqual(w.lock.text(), "解除锁定")
            w.lock.click()
            w.pin.click()
            self.assertEqual(w.pin.toolTip(), "窗口置顶")

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_native_commands(self):
        from ctypes import windll, wintypes
        w = self.w
        w.pin.click()
        w.lock.click()
        hwnd = wintypes.HWND(int(w.winId()))
        user = windll.user32
        self.assertTrue(user.GetWindowLongW(hwnd, -20) & 8)
        for msg, command in [(0x112, 0xf020), (0x112, 0xf030), (0x112, 0xf060), (0x10, 0)]:
            user.SendMessageW(hwnd, msg, command, 0)
            self.app.processEvents()
            self.assertTrue(w.isVisible())
            self.assertFalse(w.isMinimized() or w.isMaximized())
        w.lock.click()
        w.pin.click()
        self.assertFalse(user.GetWindowLongW(wintypes.HWND(int(w.winId())), -20) & 8)

    def test_locked_login_has_unlock(self):
        self.path.write_text(json.dumps(dict(locked=True, topmost=True, start_hidden=True)))
        other = MainWindow(self.path)
        with patch.object(other, "refresh"), patch.object(other.tray, "show"):
            other.start(True)
        self.assertTrue(other.isVisible() and other.locked)
        self.assertTrue(other.lock.isVisible())
        other.lock.click()
        self.assertFalse(other.locked)
        other.hide()
        other.deleteLater()

    def test_tray_shortcuts(self):
        w = self.w
        w.tray.pin.trigger()
        self.assertTrue(w.pin.isChecked())
        with patch("ui.main_window.Thread") as thread:
            w.tray.refresh.trigger()
            w.refresh()
            thread.assert_called_once()
        with patch.object(autostart, "set_enabled") as register:
            if sys.platform == "win32":
                w.tray.startup.setChecked(False)
                w.tray.startup.trigger()
                register.assert_called_once_with(True)

    def test_icon_sizes_and_contrast(self):
        for light in [True, False]:
            icon = calendar_icon(light)
            for size in [16, 20, 24, 32, 40, 48, 64]:
                img = icon.pixmap(QSize(size, size), 1.0).toImage()
                self.assertEqual(img.width(), size)
                ink = img.pixelColor(size // 2, size // 4)
                self.assertEqual(ink.alpha(), 255)
                self.assertGreater(abs(ink.lightness() - (243 if light else 32)), 170)


class DataTests(unittest.TestCase):
    @patch("holidays.fetcher.sleep")
    def test_public_feed_retries_with_system_settings(self, sleep):
        routes = []

        def fetch(session, url, timeout):
            routes.append(session.trust_env)
            if len(routes) == 1:
                raise requests.ConnectTimeout()
            return Mock(content=b"calendar")

        with patch.object(requests.Session, "get", fetch):
            self.assertEqual(fetcher.download(DEFAULTS["ics_url"]), "calendar")
        self.assertEqual(routes, [False, True])
        sleep.assert_called_once()

    def test_network_errors(self):
        self.assertIn("代理", fetcher.network_message(requests.exceptions.ProxyError()))
        self.assertIn("超时", fetcher.network_message(requests.ReadTimeout()))
        self.assertIn("证书", fetcher.network_message(requests.exceptions.SSLError()))
        error = requests.HTTPError(response=Mock(status_code=404))
        self.assertIn("404", fetcher.network_message(error))

    def test_cache_first(self):
        date = datetime.now().date() + timedelta(days=14)
        ics = (f"BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:test\nBEGIN:VEVENT\nUID:example\n"
               f"SUMMARY:示例\nDTSTART;VALUE=DATE:{date:%Y%m%d}\n"
               f"DTEND;VALUE=DATE:{date + timedelta(days=1):%Y%m%d}\n"
               "END:VEVENT\nEND:VCALENDAR\n")
        results = SimpleQueue()
        with TemporaryDirectory() as folder, patch("holidays.fetcher.requests.Session.get") as request:
            cache = Path(folder) / "holiday_data.ics"
            cache.write_text(ics, encoding="utf8")
            request.return_value.content = b"<html>Error</html>"
            fetcher.refresh("mock", cache, results, True)
            rows, _, done = results.get_nowait()
            self.assertFalse(done)
            self.assertEqual(rows[0].begin.utcoffset(), timedelta(hours=8))
            self.assertEqual(rows[0].duration, 1)
            self.assertTrue(results.get_nowait()[2])
            self.assertEqual(cache.read_text(encoding="utf8"), ics)

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_registry(self):
        with patch.object(autostart, "winreg") as reg, patch.object(sys, "frozen", True, create=True), \
                patch.object(sys, "executable", r"C:\中文 路径\HolidayCountdown.exe"):
            expected = r'"C:\中文 路径\HolidayCountdown.exe" --autostart'
            autostart.set_enabled(True)
            self.assertEqual(reg.SetValueEx.call_args.args[-1], expected)
            reg.QueryValueEx.return_value = (expected, reg.REG_SZ)
            self.assertTrue(autostart.enabled())
            autostart.set_enabled(False)
            reg.DeleteValue.assert_called_once()
