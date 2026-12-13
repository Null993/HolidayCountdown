import hashlib
import sys

from PyQt6 import QtCore, QtNetwork, QtWidgets

from ui.main_window import MainWindow
from utils.storage import DATA

VERSION = "1.4.4"


def activate_existing(name):
    """Pre-1.4.3 instances restore their window but never report a version."""
    client = QtNetwork.QLocalSocket()
    client.connectToServer(name)
    if not client.waitForConnected(1500):
        return False
    if not client.canReadLine():
        client.waitForReadyRead(1500)
    return bytes(client.readLine()).strip() == VERSION.encode()


def main():
    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName("HolidayCountdown")
    app.setApplicationVersion(VERSION)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    DATA.mkdir(parents=True, exist_ok=True)
    login = "--autostart" in sys.argv
    name = "HolidayCountdown-" + hashlib.sha256(str(DATA).encode()).hexdigest()[:20]
    lock = QtCore.QLockFile(str(DATA / "instance.lock"))
    lock.setStaleLockTime(0)
    while not lock.tryLock():
        if login or activate_existing(name):
            return
        dialog = QtWidgets.QMessageBox()
        dialog.setWindowTitle(f"节假日倒计时 v{VERSION}")
        dialog.setWindowFlag(QtCore.Qt.WindowType.WindowStaysOnTopHint)
        dialog.setText(f"未能启动 v{VERSION}，无法确认正在运行的版本。")
        dialog.setInformativeText("请先解除锁定，右键托盘图标选择「退出」，再点击「重试」。关闭窗口可能只会隐藏到托盘。")
        retry = dialog.addButton("重试", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        dialog.addButton("取消", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        dialog.exec()
        if dialog.clickedButton() != retry:
            return
    server = QtNetwork.QLocalServer()
    server.setSocketOptions(QtNetwork.QLocalServer.SocketOption.UserAccessOption)
    server.removeServer(name)
    server.listen(name)
    window = MainWindow()

    def activate():
        client = server.nextPendingConnection()
        client.write((VERSION + "\n").encode())
        client.flush()
        client.disconnectFromServer()
        client.deleteLater()
        window.restore()

    server.newConnection.connect(activate)
    window.start(login)
    app.aboutToQuit.connect(window.shutdown)
    app.exec()
    server.close()
    lock.unlock()


if __name__ == "__main__":
    main()
