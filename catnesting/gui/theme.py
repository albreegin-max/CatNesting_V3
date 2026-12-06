"""Оформление CatNesting в стиле Windows 11 dock-панели (DockTheme):
закруглённые карточки, шрифт Segoe UI, голубой акцент, тёмная/светлая тема по системе."""
from __future__ import annotations

import sys

from PySide6.QtGui import QColor, QFont, QPalette

DARK = {
    "bg": "#1c1c20", "card": "#26262b", "card2": "#303037", "border": "rgba(255,255,255,30)",
    "text": "#f0f0f2", "sub": "#a4a4ae", "hover": "rgba(255,255,255,28)", "press": "rgba(255,255,255,44)",
    "sel": "rgba(96,165,250,70)", "accent": "#60a5fa", "canvas": (24, 24, 28), "tip": "#242428",
    "ok": "#4cc38a", "bad": "#f0675c",
}
LIGHT = {
    "bg": "#f3f3f6", "card": "#ffffff", "card2": "#ececf1", "border": "rgba(0,0,0,32)",
    "text": "#141416", "sub": "#5e5e68", "hover": "rgba(0,0,0,18)", "press": "rgba(0,0,0,30)",
    "sel": "rgba(43,125,233,60)", "accent": "#2b7de9", "canvas": (226, 228, 235), "tip": "#fafafc",
    "ok": "#1e8e56", "bad": "#d63e33",
}

QSS = """
* { font-family: "Segoe UI", "Noto Sans", sans-serif; }
QMainWindow, QDialog { background: @bg; }
QWidget { color: @text; }
QSplitter::handle { background: transparent; }
QLabel { background: transparent; }

QToolBar#TopBar { background: @card; border: 1px solid @border; border-radius: 14px;
                  margin: 10px 12px 2px 12px; padding: 6px 8px; spacing: 4px; }
QToolBar#TopBar::separator { background: @border; width: 1px; margin: 6px 6px; }
QToolButton { background: transparent; border: none; border-radius: 9px; padding: 7px 13px; color: @text; }
QToolButton:hover { background: @hover; }
QToolButton:pressed { background: @press; }
QToolButton:checked { background: @sel; color: @accent; font-weight: 600; }
QToolButton:disabled { color: @sub; }

#Panel, #RightScroll { background: @card; border: 1px solid @border; border-radius: 14px; }
#Center { background: transparent; }
QScrollArea#RightScroll > QWidget > QWidget { background: transparent; }

QGroupBox { background: @card2; border: 1px solid @border; border-radius: 12px; margin-top: 16px;
            padding: 14px 10px 10px 10px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; color: @sub; background: transparent; }

QPushButton { background: @card2; border: 1px solid @border; border-radius: 9px; padding: 7px 14px; }
QPushButton:hover { background: @hover; }
QPushButton:pressed { background: @press; }
QPushButton:disabled { color: @sub; }
QPushButton#RunButton { border: none; color: white; font-size: 15px; font-weight: 700; border-radius: 12px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #5abeff, stop:1 #0064d7); }
QPushButton#RunButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7acbff, stop:1 #1a78ea); }
QPushButton#RunButton:disabled { background: @card2; color: @sub; }

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox { background: @card; border: 1px solid @border; border-radius: 8px;
    padding: 4px 8px; selection-background-color: @accent; min-height: 20px; }
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus { border: 1px solid @accent; }
QComboBox QAbstractItemView { background: @card; border: 1px solid @border; selection-background-color: @sel;
    selection-color: @text; outline: none; padding: 4px; }

QCheckBox { spacing: 8px; background: transparent; }
QCheckBox::indicator, QTableView::indicator, QListView::indicator { width: 18px; height: 18px; border-radius: 5px;
    border: 1px solid @sub; background: @card; }
QCheckBox::indicator:checked, QTableView::indicator:checked, QListView::indicator:checked {
    background: @accent; border: 1px solid @accent; }
QCheckBox::indicator:hover { border: 1px solid @accent; }

QTableWidget, QListWidget, QTextEdit { background: @card; border: 1px solid @border; border-radius: 12px; padding: 4px; }
QTableWidget { gridline-color: transparent; }
QTableWidget::item { padding: 3px 4px; border: none; }
QTableWidget::item:selected, QListWidget::item:selected { background: @sel; color: @text; border-radius: 6px; }
QListWidget::item { padding: 5px 6px; border-radius: 6px; }
QListWidget::item:hover { background: @hover; }
QHeaderView::section { background: transparent; color: @sub; border: none; padding: 6px 4px; font-weight: 600; }
QTableCornerButton::section { background: transparent; border: none; }

QScrollBar:vertical { background: transparent; width: 12px; margin: 2px; }
QScrollBar::handle:vertical { background: @press; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: @sub; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 2px; }
QScrollBar::handle:horizontal { background: @press; border-radius: 4px; min-width: 30px; }
QScrollBar::handle:horizontal:hover { background: @sub; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

Canvas { border: 1px solid @border; border-radius: 14px; }
#StatsCard { background: @card; border: 1px solid @border; border-radius: 12px; padding: 10px 14px; }
QProgressBar { background: @card2; border: none; border-radius: 6px; text-align: center; min-height: 14px; }
QProgressBar::chunk { background: @accent; border-radius: 6px; }
QStatusBar { background: transparent; color: @sub; }
QToolTip { background: @tip; color: @text; border: 1px solid @border; padding: 6px 8px; }
QMessageBox { background: @bg; }
"""


def system_is_light() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        return int(winreg.QueryValueEx(key, "AppsUseLightTheme")[0]) == 1
    except OSError:
        return False


def apply_theme(app, mode: str = "auto") -> dict:
    """mode: auto (как в системе) / dark / light. Возвращает палитру цветов темы."""
    light = system_is_light() if mode == "auto" else mode == "light"
    t = LIGHT if light else DARK
    app.setStyle("Fusion")
    f = QFont("Segoe UI", 10)
    app.setFont(f)

    pal = QPalette()
    c = QColor
    pal.setColor(QPalette.Window, c(t["bg"]))
    pal.setColor(QPalette.WindowText, c(t["text"]))
    pal.setColor(QPalette.Base, c(t["card"]))
    pal.setColor(QPalette.AlternateBase, c(t["card2"]))
    pal.setColor(QPalette.Text, c(t["text"]))
    pal.setColor(QPalette.Button, c(t["card2"]))
    pal.setColor(QPalette.ButtonText, c(t["text"]))
    pal.setColor(QPalette.Highlight, c(t["accent"]))
    pal.setColor(QPalette.HighlightedText, c("#ffffff"))
    pal.setColor(QPalette.ToolTipBase, c(t["tip"]))
    pal.setColor(QPalette.ToolTipText, c(t["text"]))
    pal.setColor(QPalette.PlaceholderText, c(t["sub"]))
    app.setPalette(pal)

    qss = QSS
    for k in sorted(t, key=len, reverse=True):      # сначала длинные имена: @card2 раньше @card
        if isinstance(t[k], str):
            qss = qss.replace("@" + k, t[k])
    app.setStyleSheet(qss)
    out = dict(t)
    out["light"] = light
    return out
