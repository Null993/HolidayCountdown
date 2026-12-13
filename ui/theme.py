from PyQt6 import QtCore as C, QtGui as G


def is_dark(mode):
    return mode == "dark" or (mode == "system" and
                              G.QGuiApplication.styleHints().colorScheme() == C.Qt.ColorScheme.Dark)


def title_colors(mode):
    dark = is_dark(mode)
    return ("#eef1fc", "#b1c4ff") if dark else ("#19253c", "#354fb7")


def stylesheet(mode):
    dark = is_dark(mode)
    ink, accent = title_colors(mode)
    if dark:
        bg, panel, muted, line = "#13161e", "#1e232f", "#aab4ca", "#313949"
        tint, green, mint = "#283557", "#84e1ca", "#1a3c3a"
    else:
        bg, panel, muted, line = "#f3f5fa", "#ffffff", "#566581", "#e2e7f1"
        tint, green, mint = "#e4eaff", "#106854", "#dcf5ec"
    return f"""
    QWidget {{ color:{ink}; font: 13px 'Microsoft YaHei UI'; }}
    QMainWindow, QDialog {{background:{bg};}}
    QLabel {{background:transparent;}}
    QLabel#heading {{font-size:16px;font-weight:600;}}
    QLabel#brand {{font:20px "Segoe MDL2 Assets";color:{accent};}}
    QFrame#divider {{background:{line};}}
    QFrame#titleSeparator {{background:{"#2c3341" if dark else "#dce2ed"};border:none;}}
    #titleBar QPushButton {{
        background:transparent;border:none;border-radius:8px;padding:0;
        color:{ink};font:14px "Segoe MDL2 Assets";
    }}
    #titleBar QPushButton:hover, #titleBar QPushButton:checked, #titleBar QPushButton:focus {{
        background:{tint};color:{accent};
    }}
    #titleBar QPushButton#unlock {{font:13px "Microsoft YaHei UI";}}
    #titleBar QPushButton#close:hover {{background:#c42b1c;color:white;}}
    QSlider::groove:horizontal {{height:4px;background:{line};border-radius:2px;}}
    QSlider::sub-page:horizontal {{background:{accent};border-radius:2px;}}
    QSlider::handle:horizontal {{width:14px;margin:-5px 0;border-radius:7px;background:{accent};}}
    QCheckBox {{spacing:10px;padding:3px 0;}}
    QCheckBox:disabled {{color:{muted};}}
    QCheckBox::indicator {{width:16px;height:16px;border:1px solid {muted};border-radius:5px;background:{panel};}}
    QCheckBox::indicator:hover, QCheckBox::indicator:focus {{border-color:{accent};}}
    QCheckBox::indicator:checked {{background:#405dca;border-color:#405dca;}}
    QCheckBox::indicator:disabled {{background:{line};border-color:{muted};}}
    QCheckBox::indicator:checked:disabled {{background:#74829b;border-color:#74829b;}}
    QFrame#work QTimeEdit {{
        color:{green};background:{panel};border:1px solid transparent;border-radius:6px;
        font:600 13px "Segoe UI";padding:0 4px;
    }}
    QFrame#work QTimeEdit:hover, QFrame#work QTimeEdit:focus {{border-color:{green};}}
    QFrame#work QTimeEdit:disabled {{background:transparent;}}
    QLabel#section {{font-size:15px;font-weight:600;}}
    QLabel#secondary, QHeaderView::section {{color:{muted};font-size:12px;}}
    QFrame#list, QMenu, QToolTip {{background:{panel};border:1px solid {line};border-radius:14px;}}
    QFrame#holiday {{background:{tint};border-radius:17px;}}
    QFrame#work {{background:{mint};border-radius:17px;}}
    QFrame#holiday QLabel {{color:{accent};}}
    QFrame#work QLabel {{color:{green};}}
    QLabel#value {{font-size:26px;font-weight:700;}}
    QLabel#clock {{font: bold 28px 'Consolas';}}
    QPushButton, QTimeEdit, QComboBox, QSpinBox {{
        background:{panel};border:1px solid {line};border-radius:9px;padding:6px 12px;
    }}
    QPushButton:hover, QMenu::item:selected, QPushButton:checked {{
        background:{tint};color:{accent};border-color:{accent};
    }}
    QPushButton:focus, QComboBox:focus, QTimeEdit:focus {{border-color:{accent};}}
    QPushButton:disabled {{color:{muted};}}
    QMenu {{padding:6px; border-radius:8px;}}
    QMenu::item {{padding:7px 22px;border-radius:5px;}}
    QMenu::separator {{background:{line};height:1px;margin:5px;}}
    QToolTip {{padding:6px;border-radius:4px;}}
    QTableWidget, QHeaderView, QHeaderView::section {{
        background:{panel};border:0;outline:none;
    }}
    QHeaderView::section {{padding:6px 0;border-bottom:1px solid {line};}}
    QTableWidget::item {{border-bottom:1px solid {line};}}
    QComboBox QAbstractItemView {{background:{panel};selection-background-color:{tint};selection-color:{accent};}}
    QScrollBar:vertical {{width:8px;background:transparent;}}
    QScrollBar::handle:vertical {{background:{muted};border-radius:4px;min-height:22px;}}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{height:0;}}
    """
