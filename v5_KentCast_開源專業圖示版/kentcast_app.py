# -*- coding: utf-8 -*-
"""
KentCast (v5) — 官網品牌色系・極簡圖示化・開源專業版桌面錄影與圖文字幕工具
色彩規範完整對齊品牌官網：
- 頂部漸層：#0b2540 -> #0e4a5c -> #0f6e6a
- 側邊欄深海：#082033
- 強調按鈕亮藍綠：#2bc4b0（墨綠字 #04342c）
- 柔白底色：#f6f7f5 / 淡藍綠區塊：#e3f1ee / 卡片白：#ffffff / 格線：#d3dee1
- 印章朱紅（錄影鍵與點擊紅圈）：#c0392b
"""

import ctypes
import datetime
import json
import os
import shutil
import subprocess
import sys
import threading
import time

# 開啟 Windows 高解析度感知，確保多螢幕實體座標精準
if os.name == "nt":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

APP_ROOT = os.path.dirname(os.path.abspath(__file__))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core import analyzer_core as ac
from core import i18n, icons
from core import recorder_core as rc
from core import settings_manager as sm
from core import vision_refiner as vr


BRAND_QSS = """
QMainWindow {
    background: #f6f7f5;
}
QWidget {
    font-family: "Microsoft JhengHei UI", "Noto Sans TC", "Segoe UI", sans-serif;
    color: #1e2b33;
    font-size: 13px;
}
#TopBar {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0b2540, stop:0.55 #0e4a5c, stop:1 #0f6e6a);
    border-bottom: 1px solid #082033;
}
#BrandTitle {
    color: #ffffff;
    font-size: 20px;
    font-weight: 800;
    letter-spacing: 0.6px;
}
#BrandTagline {
    color: #cfe6e8;
    font-size: 12px;
}
#StatusPill {
    background: rgba(8, 32, 51, 0.55);
    color: #cfe6e8;
    border: 1px solid rgba(255, 255, 255, 0.22);
    border-radius: 15px;
    padding: 0px 14px;
    font-weight: 700;
    font-size: 12px;
}
#LangBtn {
    background: rgba(255, 255, 255, 0.12);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.30);
    border-radius: 8px;
    padding: 5px 11px;
    font-weight: 700;
    font-size: 12px;
}
#LangBtn:hover {
    background: #2bc4b0;
    color: #04342c;
    border-color: #2bc4b0;
}
#SideNav {
    background: #082033;
    border-right: 1px solid #0b2540;
}
QPushButton.navBtn {
    background: transparent;
    color: #9fc0c4;
    border: none;
    border-left: 3px solid transparent;
    padding: 11px 6px;
    font-size: 11px;
    font-weight: 700;
}
QPushButton.navBtn:hover {
    background: rgba(43, 196, 176, 0.12);
    color: #ffffff;
}
QPushButton.navBtn[active="true"] {
    background: rgba(43, 196, 176, 0.18);
    color: #2bc4b0;
    border-left: 3px solid #2bc4b0;
}
QFrame.card {
    background: #ffffff;
    border: 1px solid #d3dee1;
    border-radius: 12px;
}
QFrame.paperCard {
    background: #e3f1ee;
    border: 1px solid #bed9d4;
    border-radius: 12px;
}
QLabel.secTitle {
    color: #0f6e6a;
    font-size: 13px;
    font-weight: 800;
}
QLabel.muted {
    color: #52636b;
    font-size: 12px;
}
QLabel.statNum {
    color: #0b2540;
    font-size: 18px;
    font-weight: 800;
}
QLabel.statCap {
    color: #52636b;
    font-size: 11px;
    font-weight: 600;
}
QComboBox, QLineEdit, QPlainTextEdit {
    background: #ffffff;
    color: #1e2b33;
    border: 1px solid #d3dee1;
    border-radius: 7px;
    padding: 6px 10px;
    selection-background-color: #2bc4b0;
    selection-color: #04342c;
}
QComboBox:focus, QLineEdit:focus, QPlainTextEdit:focus {
    border: 1.5px solid #0f6e6a;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QPushButton.iconBtn {
    background: #f6f7f5;
    color: #1e2b33;
    border: 1px solid #d3dee1;
    border-radius: 8px;
    padding: 6px 10px;
    font-weight: 700;
}
QPushButton.iconBtn:hover {
    background: #e3f1ee;
    border-color: #0f6e6a;
    color: #0f6e6a;
}
QPushButton.iconBtn:disabled {
    background: #edf1f2;
    color: #9aa9b0;
    border-color: #dde5e8;
}
QPushButton.primaryTeal {
    background: #2bc4b0;
    color: #04342c;
    border: none;
    border-radius: 9px;
    padding: 9px 16px;
    font-weight: 800;
    font-size: 13px;
}
QPushButton.primaryTeal:hover {
    background: #4cd4c2;
}
QPushButton.primaryTeal:disabled {
    background: #b9d4d0;
    color: #5c7a76;
}
QPushButton.recSeal {
    background: #c0392b;
    color: #ffffff;
    border: none;
    border-radius: 10px;
    padding: 11px 18px;
    font-weight: 800;
    font-size: 14px;
}
QPushButton.recSeal:hover {
    background: #d64536;
}
QPushButton.recSeal:disabled {
    background: #c9b5b3;
}
QPushButton.stopDeep {
    background: #0b2540;
    color: #ffffff;
    border: none;
    border-radius: 10px;
    padding: 11px 18px;
    font-weight: 800;
    font-size: 14px;
}
QPushButton.stopDeep:hover {
    background: #143a61;
}
QPushButton.stopDeep:disabled {
    background: #b7c2cc;
}
QPushButton.ledgerBtn {
    background: #0f6e6a;
    color: #ffffff;
    border: none;
    border-radius: 9px;
    padding: 9px 14px;
    font-weight: 700;
}
QPushButton.ledgerBtn:hover {
    background: #138580;
}
QPushButton.ledgerBtn:disabled {
    background: #b8cecd;
}
QPushButton.segBtn {
    background: #f6f7f5;
    color: #52636b;
    border: 1px solid #d3dee1;
    border-radius: 8px;
    padding: 7px 12px;
    font-weight: 700;
    font-size: 12px;
}
QPushButton.segBtn:checked {
    background: #0f6e6a;
    color: #ffffff;
    border-color: #0f6e6a;
}
QProgressBar {
    background: #e3f1ee;
    border: 1px solid #bed9d4;
    border-radius: 6px;
    height: 12px;
    text-align: center;
    font-size: 10px;
    color: #04342c;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0f6e6a, stop:1 #2bc4b0);
    border-radius: 5px;
}
QCheckBox {
    spacing: 7px;
    color: #1e2b33;
    font-weight: 600;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1.5px solid #9ab1b6;
    background: #ffffff;
}
QCheckBox::indicator:checked {
    background: #0f6e6a;
    border-color: #0f6e6a;
}
"""


class WorkerSignals(QObject):
    test_done = Signal(str, dict, dict, str)
    finalize_done = Signal(bool, dict)
    an_log = Signal(str)
    an_prog = Signal(int, str)
    an_ok = Signal(dict)
    an_cancel = Signal()
    an_err = Signal(str)
    conn_result = Signal(bool, str)


class ScreenFlashOverlay(QWidget):
    """在選中螢幕閃出品牌朱紅邊框 1.8 秒，讓多螢幕零誤判"""

    def __init__(self, mon):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setWindowOpacity(0.38)
        self.setGeometry(mon["x"], mon["y"], mon["w"], mon["h"])
        self.setStyleSheet("background: #c0392b;")
        inner = QFrame(self)
        inner.setGeometry(14, 14, max(100, mon["w"] - 28), max(100, mon["h"] - 28))
        inner.setStyleSheet("background: #0b2540; border: 3px solid #2bc4b0; border-radius: 10px;")
        lay = QVBoxLayout(inner)
        lbl = QLabel(mon["label"])
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet("color: #2bc4b0; font-size: 30px; font-weight: 800; border: none;")
        lay.addWidget(lbl)
        QTimer.singleShot(1800, self.close)


class KentCastWindow(QMainWindow):
    QUALITY_LIST = [
        ("20fps · Clear", "20格・教學清晰", 20, 23),
        ("15fps · Long", "15格・超長省空間", 15, 25),
        ("30fps · Smooth", "30格・高流暢", 30, 21),
    ]
    ENGINE_LIST = [
        ("DXGI GPU (Recommended)", "高速硬體複製（推薦）", "dda"),
        ("GDI Compatible (All)", "相容繪圖引擎（全景）", "gdi"),
    ]
    ROT_LIST = [
        ("Auto Rotate", "自動轉正", "auto"),
        ("No Rotate", "不旋轉", "none"),
        ("CCW 90°", "逆時針 90°", "ccw90"),
        ("CW 90°", "順時針 90°", "cw90"),
        ("180°", "旋轉 180°", "rot180"),
    ]

    def __init__(self):
        super().__init__()
        self.cfg = sm.load_settings()
        self.lang = self.cfg.get("language", "zh-TW")
        self.signals = WorkerSignals()

        self.monitors = []
        self.microphones = []
        self.local_models = []

        # 錄影狀態
        self.is_recording = False
        self.is_finalizing = False
        self.is_testing = False
        self.record_process = None
        self.log_file_handle = None
        self.action_tracker = None
        self.record_start_mono = 0.0
        self.current_session_dir = ""
        self.current_mkv_path = ""
        self.current_mp4_path = ""
        self.current_action_path = ""
        self.current_log_path = ""
        self.current_mon = None
        self.current_mic = None
        self.blink_on = False

        # 分析狀態
        self.is_analyzing = False
        self.cancel_event = threading.Event()
        self.last_analysis_result = None

        self.setWindowTitle("KentCast")
        self.setWindowIcon(icons.make_icon("brand", "#2bc4b0", 32))
        self.resize(920, 700)
        self.setMinimumSize(840, 650)

        self._build_ui()
        self._connect_signals()
        self._apply_language()
        self._reload_devices()
        self._reload_local_models()
        self._load_settings_into_ui()
        self._load_terms_into_ui()
        self._update_disk_space()

        self.poll_timer = QTimer(self)
        self.poll_timer.setInterval(500)
        self.poll_timer.timeout.connect(self._poll_recording)

    def _t(self, key, **kw):
        return i18n.tr(self.lang, key, **kw)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_lay = QVBoxLayout(central)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # 1. 頂部官網漸層品牌列
        top = QFrame()
        top.setObjectName("TopBar")
        top.setFixedHeight(62)
        tlay = QHBoxLayout(top)
        tlay.setContentsMargins(18, 0, 18, 0)
        tlay.setSpacing(12)

        logo = QLabel()
        logo.setPixmap(icons.make_pixmap("brand", "#ffffff", 30))
        tlay.addWidget(logo)

        name_col = QVBoxLayout()
        name_col.setSpacing(0)
        self.brand_title = QLabel("KentCast")
        self.brand_title.setObjectName("BrandTitle")
        self.brand_sub = QLabel()
        self.brand_sub.setObjectName("BrandTagline")
        name_col.addWidget(self.brand_title)
        name_col.addWidget(self.brand_sub)
        tlay.addLayout(name_col)
        tlay.addStretch()

        self.status_pill = QLabel()
        self.status_pill.setObjectName("StatusPill")
        self.status_pill.setFixedHeight(30)
        self.status_pill.setMinimumWidth(92)
        self.status_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tlay.addWidget(self.status_pill)

        self.lang_btn = QPushButton("繁中 / EN")
        self.lang_btn.setObjectName("LangBtn")
        self.lang_btn.setFixedHeight(30)
        self.lang_btn.setIcon(icons.make_icon("globe", "#ffffff", 16))
        self.lang_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lang_btn.clicked.connect(self.toggle_language)
        tlay.addWidget(self.lang_btn)

        root_lay.addWidget(top)

        # 2. 主體：左側圖標導覽列 + 右側堆疊頁面
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        side = QFrame()
        side.setObjectName("SideNav")
        side.setFixedWidth(96)
        slay = QVBoxLayout(side)
        slay.setContentsMargins(0, 12, 0, 12)
        slay.setSpacing(4)

        self.nav_buttons = []
        nav_specs = [
            ("video", "nav_record", "nav_record_tip"),
            ("sparkles", "nav_analyze", "nav_analyze_tip"),
            ("book", "nav_terms", "nav_terms_tip"),
            ("settings", "nav_settings", "nav_settings_tip"),
        ]
        for idx, (ico, lbl_key, tip_key) in enumerate(nav_specs):
            btn = QPushButton()
            btn.setProperty("class", "navBtn")
            btn.setObjectName(f"nav_{idx}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(64)
            btn.setIconSize(QSize(22, 22))
            btn.setStyleSheet("text-align: center;")
            btn.clicked.connect(lambda _=False, i=idx: self.switch_page(i))
            self.nav_buttons.append((btn, ico, lbl_key, tip_key))
            slay.addWidget(btn)

        slay.addStretch()
        ver_lbl = QLabel("v5.0")
        ver_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ver_lbl.setStyleSheet("color: #5b7c8a; font-size: 11px; font-weight: 700;")
        slay.addWidget(ver_lbl)

        body.addWidget(side)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_record_page())
        self.pages.addWidget(self._build_analyze_page())
        self.pages.addWidget(self._build_terms_page())
        self.pages.addWidget(self._build_settings_page())
        body.addWidget(self.pages, 1)

        root_lay.addLayout(body, 1)
        self.switch_page(0)

    def _icon_label(self, icon_name, color="#0f6e6a", size=18):
        lbl = QLabel()
        lbl.setPixmap(icons.make_pixmap(icon_name, color, size))
        lbl.setFixedWidth(size + 6)
        return lbl

    # ---------- 頁面 0：極簡圖示錄影台 ----------

    def _build_record_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        # 卡片 1：輸入來源（全圖示列，零冗字）
        src_card = QFrame()
        src_card.setProperty("class", "card")
        g = QGridLayout(src_card)
        g.setContentsMargins(16, 14, 16, 14)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(10)

        # Row 0: 螢幕 + 紅框預覽
        g.addWidget(self._icon_label("monitor"), 0, 0)
        self.mon_combo = QComboBox()
        g.addWidget(self.mon_combo, 0, 1, 1, 3)
        self.preview_btn = QPushButton()
        self.preview_btn.setProperty("class", "iconBtn")
        self.preview_btn.setIcon(icons.make_icon("eye", "#0f6e6a", 18))
        self.preview_btn.setFixedWidth(44)
        self.preview_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.preview_btn.clicked.connect(self.preview_monitor)
        g.addWidget(self.preview_btn, 0, 4)

        # Row 1: 麥克風 + 重新偵測
        g.addWidget(self._icon_label("mic"), 1, 0)
        self.mic_combo = QComboBox()
        g.addWidget(self.mic_combo, 1, 1, 1, 3)
        self.refresh_btn = QPushButton()
        self.refresh_btn.setProperty("class", "iconBtn")
        self.refresh_btn.setIcon(icons.make_icon("refresh", "#0f6e6a", 18))
        self.refresh_btn.setFixedWidth(44)
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self._reload_devices)
        g.addWidget(self.refresh_btn, 1, 4)

        # Row 2: 方向 + 引擎 + 畫質（精簡三合一）
        g.addWidget(self._icon_label("rotate"), 2, 0)
        self.rot_combo = QComboBox()
        self.eng_combo = QComboBox()
        self.qual_combo = QComboBox()
        g.addWidget(self.rot_combo, 2, 1)
        g.addWidget(self.eng_combo, 2, 2)
        g.addWidget(self.qual_combo, 2, 3, 1, 2)

        # Row 3: 任務名稱 + 存檔資料夾圖示鈕
        g.addWidget(self._icon_label("file_text"), 3, 0)
        self.task_input = QLineEdit()
        g.addWidget(self.task_input, 3, 1, 1, 3)
        self.out_browse_btn = QPushButton()
        self.out_browse_btn.setProperty("class", "iconBtn")
        self.out_browse_btn.setIcon(icons.make_icon("folder", "#0f6e6a", 18))
        self.out_browse_btn.setFixedWidth(44)
        self.out_browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.out_browse_btn.clicked.connect(self.choose_recordings_dir)
        g.addWidget(self.out_browse_btn, 3, 4)

        # Row 4: 三個俐落勾選
        chk_row = QHBoxLayout()
        chk_row.setSpacing(18)
        self.chk_track = QCheckBox()
        self.chk_track.setChecked(True)
        self.chk_mp4 = QCheckBox()
        self.chk_mp4.setChecked(True)
        self.chk_min = QCheckBox()
        self.chk_min.setChecked(False)
        chk_row.addWidget(self.chk_track)
        chk_row.addWidget(self.chk_mp4)
        chk_row.addWidget(self.chk_min)
        chk_row.addStretch()
        g.addLayout(chk_row, 4, 0, 1, 5)
        g.setColumnStretch(1, 2)
        g.setColumnStretch(2, 3)
        g.setColumnStretch(3, 3)
        lay.addWidget(src_card)

        # 卡片 2：核心錄影控制與純數字儀表（官網淡藍綠 #e3f1ee 區隔）
        ctrl_card = QFrame()
        ctrl_card.setProperty("class", "paperCard")
        clay = QVBoxLayout(ctrl_card)
        clay.setContentsMargins(18, 16, 18, 16)
        clay.setSpacing(14)

        btn_bar = QHBoxLayout()
        btn_bar.setSpacing(10)

        self.test_btn = QPushButton()
        self.test_btn.setProperty("class", "ledgerBtn")
        self.test_btn.setIcon(icons.make_icon("bolt", "#ffffff", 18))
        self.test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_btn.clicked.connect(self.run_quick_test)
        btn_bar.addWidget(self.test_btn, 1)

        self.rec_btn = QPushButton()
        self.rec_btn.setProperty("class", "recSeal")
        self.rec_btn.setIcon(icons.make_icon("record", "#ffffff", 20))
        self.rec_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rec_btn.clicked.connect(self.start_recording)
        btn_bar.addWidget(self.rec_btn, 2)

        self.stop_btn = QPushButton()
        self.stop_btn.setProperty("class", "stopDeep")
        self.stop_btn.setIcon(icons.make_icon("stop", "#ffffff", 18))
        self.stop_btn.setEnabled(False)
        self.stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stop_btn.clicked.connect(self.stop_recording)
        btn_bar.addWidget(self.stop_btn, 2)

        self.flag_btn = QPushButton()
        self.flag_btn.setProperty("class", "iconBtn")
        self.flag_btn.setIcon(icons.make_icon("flag", "#c0392b", 18))
        self.flag_btn.setEnabled(False)
        self.flag_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.flag_btn.clicked.connect(self.add_marker)
        btn_bar.addWidget(self.flag_btn, 1)
        clay.addLayout(btn_bar)

        # 四格極簡儀表
        stat_grid = QHBoxLayout()
        stat_grid.setSpacing(10)
        self.stat_time_val = QLabel("00:00:00")
        self.stat_size_val = QLabel("0.0 MB")
        self.stat_click_val = QLabel("0")
        self.stat_disk_val = QLabel("--")
        self.stat_caps = []
        for cap_key, val_lbl in [
            ("stat_time", self.stat_time_val),
            ("stat_size", self.stat_size_val),
            ("stat_clicks", self.stat_click_val),
            ("stat_disk", self.stat_disk_val),
        ]:
            box = QFrame()
            box.setProperty("class", "card")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(10, 8, 10, 8)
            bl.setSpacing(2)
            cap = QLabel()
            cap.setProperty("class", "statCap")
            cap.setAlignment(Qt.AlignmentFlag.AlignCenter)
            val_lbl.setProperty("class", "statNum")
            val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(cap)
            bl.addWidget(val_lbl)
            self.stat_caps.append((cap, cap_key))
            stat_grid.addWidget(box, 1)
        clay.addLayout(stat_grid)
        lay.addWidget(ctrl_card)

        # 卡片 3：精簡狀態與一鍵交接
        foot_card = QFrame()
        foot_card.setProperty("class", "card")
        fl = QVBoxLayout(foot_card)
        fl.setContentsMargins(16, 12, 16, 12)
        fl.setSpacing(10)

        self.rec_msg = QLabel("Ready")
        self.rec_msg.setWordWrap(True)
        self.rec_msg.setProperty("class", "muted")
        fl.addWidget(self.rec_msg)

        prow = QHBoxLayout()
        prow.setSpacing(8)
        self.last_path_edit = QLineEdit()
        self.last_path_edit.setReadOnly(True)
        prow.addWidget(self.last_path_edit, 1)

        self.open_dir_btn = QPushButton()
        self.open_dir_btn.setProperty("class", "iconBtn")
        self.open_dir_btn.setIcon(icons.make_icon("folder", "#0f6e6a", 18))
        self.open_dir_btn.setFixedWidth(44)
        self.open_dir_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_dir_btn.clicked.connect(self.open_latest_folder)
        prow.addWidget(self.open_dir_btn)

        self.copy_path_btn = QPushButton()
        self.copy_path_btn.setProperty("class", "iconBtn")
        self.copy_path_btn.setIcon(icons.make_icon("copy", "#0f6e6a", 18))
        self.copy_path_btn.setFixedWidth(44)
        self.copy_path_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_path_btn.clicked.connect(self.copy_latest_path)
        prow.addWidget(self.copy_path_btn)

        self.to_analyze_btn = QPushButton()
        self.to_analyze_btn.setProperty("class", "primaryTeal")
        self.to_analyze_btn.setIcon(icons.make_icon("arrow_right", "#04342c", 18))
        self.to_analyze_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.to_analyze_btn.clicked.connect(self.send_to_analyze)
        prow.addWidget(self.to_analyze_btn)

        fl.addLayout(prow)
        lay.addWidget(foot_card)
        lay.addStretch()
        return page

    # ---------- 頁面 1：一鍵影片分析產出 ----------

    def _build_analyze_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        cfg_card = QFrame()
        cfg_card.setProperty("class", "card")
        g = QGridLayout(cfg_card)
        g.setContentsMargins(16, 14, 16, 14)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(10)

        # Row 0: 路徑 + 選資料夾 + 選影片
        g.addWidget(self._icon_label("film"), 0, 0)
        self.an_target_edit = QLineEdit()
        g.addWidget(self.an_target_edit, 0, 1, 1, 2)

        self.pick_dir_btn = QPushButton()
        self.pick_dir_btn.setProperty("class", "iconBtn")
        self.pick_dir_btn.setIcon(icons.make_icon("folder", "#0f6e6a", 18))
        self.pick_dir_btn.setFixedWidth(44)
        self.pick_dir_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pick_dir_btn.clicked.connect(self.pick_analysis_dir)
        g.addWidget(self.pick_dir_btn, 0, 3)

        self.pick_file_btn = QPushButton()
        self.pick_file_btn.setProperty("class", "iconBtn")
        self.pick_file_btn.setIcon(icons.make_icon("film", "#0f6e6a", 18))
        self.pick_file_btn.setFixedWidth(44)
        self.pick_file_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pick_file_btn.clicked.connect(self.pick_analysis_file)
        g.addWidget(self.pick_file_btn, 0, 4)

        # Row 1: 手冊標題 + 本地語音模型
        g.addWidget(self._icon_label("file_text"), 1, 0)
        self.an_title_edit = QLineEdit()
        g.addWidget(self.an_title_edit, 1, 1)
        self.an_model_combo = QComboBox()
        g.addWidget(self.an_model_combo, 1, 2, 1, 3)

        # Row 2: 本地 ⇄ 雲端視覺大腦四段圖標切換
        g.addWidget(self._icon_label("cloud"), 2, 0)
        brain_row = QHBoxLayout()
        brain_row.setSpacing(6)
        self.brain_group = QButtonGroup(self)
        self.brain_group.setExclusive(True)
        self.brain_btns = {}
        for key, ico in [("local", "cpu"), ("ollama", "eye"), ("gemini", "sparkles"), ("claude", "cloud")]:
            b = QPushButton()
            b.setProperty("class", "segBtn")
            b.setCheckable(True)
            b.setIcon(icons.make_icon(ico, "#52636b", 15))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.on_quick_brain_switch(k))
            self.brain_group.addButton(b)
            self.brain_btns[key] = (b, ico)
            brain_row.addWidget(b, 1)

        self.go_key_btn = QPushButton()
        self.go_key_btn.setProperty("class", "iconBtn")
        self.go_key_btn.setIcon(icons.make_icon("key", "#0f6e6a", 16))
        self.go_key_btn.setFixedWidth(40)
        self.go_key_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.go_key_btn.clicked.connect(lambda: self.switch_page(3))
        brain_row.addWidget(self.go_key_btn)
        g.addLayout(brain_row, 2, 1, 1, 4)

        # Row 3: 三個精簡勾選
        opt_row = QHBoxLayout()
        opt_row.setSpacing(18)
        self.chk_speech = QCheckBox()
        self.chk_speech.setChecked(True)
        self.chk_red = QCheckBox()
        self.chk_red.setChecked(True)
        self.chk_sheets = QCheckBox()
        self.chk_sheets.setChecked(True)
        opt_row.addWidget(self.chk_speech)
        opt_row.addWidget(self.chk_red)
        opt_row.addWidget(self.chk_sheets)
        opt_row.addStretch()
        g.addLayout(opt_row, 3, 0, 1, 5)
        g.setColumnStretch(1, 2)
        g.setColumnStretch(2, 2)
        lay.addWidget(cfg_card)

        # 卡片 2：執行列與進度條
        run_card = QFrame()
        run_card.setProperty("class", "paperCard")
        rl = QVBoxLayout(run_card)
        rl.setContentsMargins(16, 14, 16, 14)
        rl.setSpacing(10)

        rb = QHBoxLayout()
        rb.setSpacing(10)
        self.an_run_btn = QPushButton()
        self.an_run_btn.setProperty("class", "primaryTeal")
        self.an_run_btn.setIcon(icons.make_icon("play", "#04342c", 18))
        self.an_run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.an_run_btn.clicked.connect(self.start_analysis)
        rb.addWidget(self.an_run_btn, 3)

        self.an_cancel_btn = QPushButton()
        self.an_cancel_btn.setProperty("class", "stopDeep")
        self.an_cancel_btn.setIcon(icons.make_icon("stop", "#ffffff", 16))
        self.an_cancel_btn.setEnabled(False)
        self.an_cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.an_cancel_btn.clicked.connect(self.cancel_analysis)
        rb.addWidget(self.an_cancel_btn, 1)
        rl.addLayout(rb)

        self.an_prog = QProgressBar()
        self.an_prog.setRange(0, 100)
        self.an_prog.setValue(0)
        rl.addWidget(self.an_prog)

        self.an_status_lbl = QLabel("")
        self.an_status_lbl.setProperty("class", "muted")
        rl.addWidget(self.an_status_lbl)
        lay.addWidget(run_card)

        # 卡片 3：日誌與成果快捷開啟鈕
        log_card = QFrame()
        log_card.setProperty("class", "card")
        ll = QVBoxLayout(log_card)
        ll.setContentsMargins(16, 12, 16, 12)
        ll.setSpacing(10)

        self.an_log = QPlainTextEdit()
        self.an_log.setReadOnly(True)
        self.an_log.setStyleSheet("background: #f6f7f5; font-size: 12px;")
        ll.addWidget(self.an_log, 1)

        out_row = QHBoxLayout()
        out_row.setSpacing(10)
        self.open_html_btn = QPushButton()
        self.open_html_btn.setProperty("class", "primaryTeal")
        self.open_html_btn.setIcon(icons.make_icon("globe", "#04342c", 18))
        self.open_html_btn.setEnabled(False)
        self.open_html_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_html_btn.clicked.connect(lambda: self.open_result_key("html_path"))
        out_row.addWidget(self.open_html_btn, 1)

        self.open_txt_btn = QPushButton()
        self.open_txt_btn.setProperty("class", "ledgerBtn")
        self.open_txt_btn.setIcon(icons.make_icon("file_text", "#ffffff", 18))
        self.open_txt_btn.setEnabled(False)
        self.open_txt_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_txt_btn.clicked.connect(lambda: self.open_result_key("txt_path"))
        out_row.addWidget(self.open_txt_btn, 1)

        self.open_out_btn = QPushButton()
        self.open_out_btn.setProperty("class", "iconBtn")
        self.open_out_btn.setIcon(icons.make_icon("folder", "#0f6e6a", 18))
        self.open_out_btn.setEnabled(False)
        self.open_out_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_out_btn.clicked.connect(lambda: self.open_result_key("out_dir"))
        out_row.addWidget(self.open_out_btn, 1)

        ll.addLayout(out_row)
        lay.addWidget(log_card, 1)
        return page

    # ---------- 頁面 2：專有名詞校對詞庫 ----------

    def _build_terms_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        card = QFrame()
        card.setProperty("class", "card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(10)

        self.terms_hint_lbl = QLabel()
        self.terms_hint_lbl.setWordWrap(True)
        self.terms_hint_lbl.setProperty("class", "muted")
        cl.addWidget(self.terms_hint_lbl)

        self.terms_edit = QPlainTextEdit()
        cl.addWidget(self.terms_edit, 1)

        bar = QHBoxLayout()
        bar.addStretch()
        self.save_terms_btn = QPushButton()
        self.save_terms_btn.setProperty("class", "primaryTeal")
        self.save_terms_btn.setIcon(icons.make_icon("save", "#04342c", 18))
        self.save_terms_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_terms_btn.clicked.connect(self.save_terms)
        bar.addWidget(self.save_terms_btn)
        cl.addLayout(bar)

        lay.addWidget(card, 1)
        return page

    # ---------- 頁面 3：設定（本機路徑、本地模型建議卡、雲端金鑰開關） ----------

    def _build_settings_page(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: #f6f7f5;")

        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        # 卡片 1：手動本機路徑
        p_card = QFrame()
        p_card.setProperty("class", "card")
        pg = QGridLayout(p_card)
        pg.setContentsMargins(16, 14, 16, 14)
        pg.setSpacing(8)
        self.sec_paths_lbl = QLabel()
        self.sec_paths_lbl.setProperty("class", "secTitle")
        pg.addWidget(self.sec_paths_lbl, 0, 0, 1, 3)

        self.lbl_ffmpeg = QLabel()
        self.cfg_ffmpeg = QLineEdit()
        b_ff = QPushButton()
        b_ff.setProperty("class", "iconBtn")
        b_ff.setIcon(icons.make_icon("folder", "#0f6e6a", 16))
        b_ff.setFixedWidth(40)
        b_ff.clicked.connect(self.browse_ffmpeg)
        pg.addWidget(self.lbl_ffmpeg, 1, 0)
        pg.addWidget(self.cfg_ffmpeg, 1, 1)
        pg.addWidget(b_ff, 1, 2)

        self.lbl_models = QLabel()
        self.cfg_models = QLineEdit()
        b_md = QPushButton()
        b_md.setProperty("class", "iconBtn")
        b_md.setIcon(icons.make_icon("folder", "#0f6e6a", 16))
        b_md.setFixedWidth(40)
        b_md.clicked.connect(self.browse_models_dir)
        pg.addWidget(self.lbl_models, 2, 0)
        pg.addWidget(self.cfg_models, 2, 1)
        pg.addWidget(b_md, 2, 2)

        self.lbl_outroot = QLabel()
        self.cfg_outroot = QLineEdit()
        b_or = QPushButton()
        b_or.setProperty("class", "iconBtn")
        b_or.setIcon(icons.make_icon("folder", "#0f6e6a", 16))
        b_or.setFixedWidth(40)
        b_or.clicked.connect(self.choose_recordings_dir)
        pg.addWidget(self.lbl_outroot, 3, 0)
        pg.addWidget(self.cfg_outroot, 3, 1)
        pg.addWidget(b_or, 3, 2)
        pg.setColumnStretch(1, 1)
        lay.addWidget(p_card)

        # 卡片 2：本地語音模型選用建議卡（官網淡藍綠 #e3f1ee）
        g_card = QFrame()
        g_card.setProperty("class", "paperCard")
        gl = QVBoxLayout(g_card)
        gl.setContentsMargins(16, 14, 16, 14)
        gl.setSpacing(6)
        gh = QHBoxLayout()
        gh.addWidget(self._icon_label("cpu", "#0f6e6a", 18))
        self.sec_guide_lbl = QLabel()
        self.sec_guide_lbl.setProperty("class", "secTitle")
        gh.addWidget(self.sec_guide_lbl)
        gh.addStretch()
        gl.addLayout(gh)

        self.guide_lines = []
        for k in ["guide_gpu", "guide_mid", "guide_cpu", "guide_manual"]:
            lb = QLabel()
            lb.setWordWrap(True)
            lb.setStyleSheet("color: #1e2b33; font-size: 12px;")
            self.guide_lines.append((lb, k))
            gl.addWidget(lb)
        lay.addWidget(g_card)

        # 卡片 3：本地 ⇄ 雲端視覺大腦設定（Gemini / Claude / Ollama）
        b_card = QFrame()
        b_card.setProperty("class", "card")
        bg = QGridLayout(b_card)
        bg.setContentsMargins(16, 14, 16, 14)
        bg.setSpacing(8)

        bh = QHBoxLayout()
        bh.addWidget(self._icon_label("cloud", "#0f6e6a", 18))
        self.sec_brain_lbl = QLabel()
        self.sec_brain_lbl.setProperty("class", "secTitle")
        bh.addWidget(self.sec_brain_lbl)
        bh.addStretch()
        bg.addLayout(bh, 0, 0, 1, 4)

        self.brain_desc_lbl = QLabel()
        self.brain_desc_lbl.setWordWrap(True)
        self.brain_desc_lbl.setProperty("class", "muted")
        bg.addWidget(self.brain_desc_lbl, 1, 0, 1, 4)

        self.lbl_provider = QLabel()
        self.cfg_provider = QComboBox()
        self.cfg_provider.addItems(["local", "ollama", "gemini", "claude"])
        bg.addWidget(self.lbl_provider, 2, 0)
        bg.addWidget(self.cfg_provider, 2, 1, 1, 3)

        self.lbl_gkey = QLabel()
        self.cfg_gkey = QLineEdit()
        self.cfg_gkey.setEchoMode(QLineEdit.EchoMode.Password)
        self.lbl_gmodel = QLabel()
        self.cfg_gmodel = QLineEdit()
        bg.addWidget(self.lbl_gkey, 3, 0)
        bg.addWidget(self.cfg_gkey, 3, 1)
        bg.addWidget(self.lbl_gmodel, 3, 2)
        bg.addWidget(self.cfg_gmodel, 3, 3)

        self.lbl_ckey = QLabel()
        self.cfg_ckey = QLineEdit()
        self.cfg_ckey.setEchoMode(QLineEdit.EchoMode.Password)
        self.lbl_cmodel = QLabel()
        self.cfg_cmodel = QLineEdit()
        bg.addWidget(self.lbl_ckey, 4, 0)
        bg.addWidget(self.cfg_ckey, 4, 1)
        bg.addWidget(self.lbl_cmodel, 4, 2)
        bg.addWidget(self.cfg_cmodel, 4, 3)

        self.lbl_ourl = QLabel()
        self.cfg_ourl = QLineEdit()
        self.lbl_omodel = QLabel()
        self.cfg_omodel = QLineEdit()
        bg.addWidget(self.lbl_ourl, 5, 0)
        bg.addWidget(self.cfg_ourl, 5, 1)
        bg.addWidget(self.lbl_omodel, 5, 2)
        bg.addWidget(self.cfg_omodel, 5, 3)

        action_row = QHBoxLayout()
        self.conn_status_lbl = QLabel("")
        self.conn_status_lbl.setProperty("class", "muted")
        action_row.addWidget(self.conn_status_lbl, 1)

        self.test_conn_btn = QPushButton()
        self.test_conn_btn.setProperty("class", "iconBtn")
        self.test_conn_btn.setIcon(icons.make_icon("key", "#0f6e6a", 16))
        self.test_conn_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_conn_btn.clicked.connect(self.test_brain_connection)
        action_row.addWidget(self.test_conn_btn)

        self.save_cfg_btn = QPushButton()
        self.save_cfg_btn.setProperty("class", "primaryTeal")
        self.save_cfg_btn.setIcon(icons.make_icon("save", "#04342c", 16))
        self.save_cfg_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_cfg_btn.clicked.connect(self.save_all_settings)
        action_row.addWidget(self.save_cfg_btn)

        bg.addLayout(action_row, 6, 0, 1, 4)
        bg.setColumnStretch(1, 3)
        bg.setColumnStretch(3, 2)
        lay.addWidget(b_card)
        lay.addStretch()

        scroll.setWidget(inner)
        return scroll

    def _connect_signals(self):
        self.signals.test_done.connect(self._on_test_done)
        self.signals.finalize_done.connect(self._on_finalize_done)
        self.signals.an_log.connect(self._append_log)
        self.signals.an_prog.connect(self._on_an_prog)
        self.signals.an_ok.connect(self._on_an_ok)
        self.signals.an_cancel.connect(self._on_an_cancel)
        self.signals.an_err.connect(self._on_an_err)
        self.signals.conn_result.connect(self._on_conn_result)

    # ---------- 介面切換與雙語更新 ----------

    def switch_page(self, idx):
        self.pages.setCurrentIndex(idx)
        for i, (btn, ico, _lk, _tk) in enumerate(self.nav_buttons):
            active = (i == idx)
            btn.setProperty("active", "true" if active else "false")
            btn.setIcon(icons.make_icon(ico, "#2bc4b0" if active else "#9fc0c4", 21))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def toggle_language(self):
        self.lang = "en" if self.lang == "zh-TW" else "zh-TW"
        self.cfg["language"] = self.lang
        sm.save_settings(self.cfg)
        self._apply_language()
        self._reload_devices()
        self._reload_local_models()

    def _apply_language(self):
        self.brand_sub.setText(self._t("app_tagline"))
        self.brand_sub.adjustSize()
        self.lang_btn.setText(" EN" if self.lang == "zh-TW" else " 繁中")
        self.lang_btn.setToolTip(self._t("lang_tip"))
        self.status_pill.setText(f"● {self._t('status_idle')}")
        if not self.is_recording and not self.current_session_dir:
            self.rec_msg.setText("準備就緒" if self.lang != "en" else "Ready")

        for idx, (btn, ico, lbl_key, tip_key) in enumerate(self.nav_buttons):
            btn.setText(f" {self._t(lbl_key)}")
            btn.setToolTip(self._t(tip_key))

        # 錄影頁
        self.task_input.setPlaceholderText(self._t("task_placeholder"))
        self.preview_btn.setToolTip(self._t("tip_preview"))
        self.refresh_btn.setToolTip(self._t("tip_refresh"))
        self.out_browse_btn.setToolTip(self._t("tip_browse_out"))
        self.test_btn.setText(f" {self._t('btn_test')}")
        self.test_btn.setToolTip(self._t("tip_quick_test"))
        self.rec_btn.setText(f" {self._t('btn_rec')}")
        self.rec_btn.setToolTip(self._t("tip_record"))
        self.stop_btn.setText(f" {self._t('btn_stop')}")
        self.stop_btn.setToolTip(self._t("tip_stop"))
        self.flag_btn.setText(f" {self._t('btn_flag')}")
        self.flag_btn.setToolTip(self._t("tip_flag"))
        self.open_dir_btn.setToolTip(self._t("tip_open_dir"))
        self.copy_path_btn.setToolTip(self._t("tip_copy_path"))
        self.to_analyze_btn.setText(f" {self._t('btn_to_analyze')}")
        self.to_analyze_btn.setToolTip(self._t("tip_send_analyze"))
        self.chk_track.setText(self._t("chk_track"))
        self.chk_mp4.setText(self._t("chk_mp4"))
        self.chk_min.setText(self._t("chk_min"))
        for cb in [self.chk_track, self.chk_mp4, self.chk_min]:
            cb.adjustSize()
            cb.updateGeometry()
        for cap, k in self.stat_caps:
            cap.setText(self._t(k))

        # 下拉選單雙語重填（保留索引）
        self._refill_combo(self.rot_combo, [x[0] if self.lang == "en" else x[1] for x in self.ROT_LIST])
        self._refill_combo(self.eng_combo, [x[0] if self.lang == "en" else x[1] for x in self.ENGINE_LIST])
        self._refill_combo(self.qual_combo, [x[0] if self.lang == "en" else x[1] for x in self.QUALITY_LIST])

        # 分析頁
        self.an_target_edit.setPlaceholderText(self._t("an_target_ph"))
        self.an_title_edit.setPlaceholderText(self._t("an_title_ph"))
        self.pick_dir_btn.setToolTip(self._t("tip_pick_dir"))
        self.pick_file_btn.setToolTip(self._t("tip_pick_file"))
        self.chk_speech.setText(self._t("chk_speech"))
        self.chk_red.setText(self._t("chk_red"))
        self.chk_sheets.setText(self._t("chk_sheets"))
        for cb in [self.chk_speech, self.chk_red, self.chk_sheets]:
            cb.adjustSize()
            cb.updateGeometry()
        self.an_run_btn.setText(f" {self._t('btn_run_analyze')}")
        self.an_cancel_btn.setText(f" {self._t('btn_cancel')}")
        self.open_html_btn.setText(f" {self._t('btn_open_html')}")
        self.open_html_btn.setToolTip(self._t("tip_open_html"))
        self.open_txt_btn.setText(f" {self._t('btn_open_txt')}")
        self.open_txt_btn.setToolTip(self._t("tip_open_txt"))
        self.open_out_btn.setText(f" {self._t('btn_open_dir')}")
        self.open_out_btn.setToolTip(self._t("tip_open_out"))
        for key, (b, ico) in self.brain_btns.items():
            b.setText(f" {self._t('brain_' + key)}")

        # 詞庫與設定頁
        self.terms_hint_lbl.setText(self._t("terms_hint"))
        self.save_terms_btn.setText(f" {self._t('btn_save')}")
        self.sec_paths_lbl.setText(self._t("sec_paths"))
        self.lbl_ffmpeg.setText(self._t("lbl_ffmpeg"))
        self.lbl_models.setText(self._t("lbl_models"))
        self.lbl_outroot.setText(self._t("lbl_outroot"))
        self.sec_guide_lbl.setText(self._t("sec_model_guide"))
        for lb, k in self.guide_lines:
            lb.setText(f"• {self._t(k)}")
        self.sec_brain_lbl.setText(self._t("sec_brain"))
        self.brain_desc_lbl.setText(self._t("brain_desc"))
        self.lbl_provider.setText(self._t("lbl_provider"))
        self.lbl_gkey.setText(self._t("lbl_gemini_key"))
        self.lbl_gmodel.setText(self._t("lbl_gemini_model"))
        self.lbl_ckey.setText(self._t("lbl_claude_key"))
        self.lbl_cmodel.setText(self._t("lbl_claude_model"))
        self.lbl_ourl.setText(self._t("lbl_ollama_url"))
        self.lbl_omodel.setText(self._t("lbl_ollama_model"))
        self.test_conn_btn.setText(f" {self._t('btn_test_conn')}")
        self.save_cfg_btn.setText(f" {self._t('btn_save_cfg')}")
        self._sync_brain_buttons_style()

    def _refill_combo(self, combo, items):
        cur = max(0, combo.currentIndex())
        combo.clear()
        combo.addItems(items)
        combo.setCurrentIndex(min(cur, len(items) - 1))

    def _reload_devices(self):
        self.monitors = rc.detect_monitors(self.lang)
        self.microphones = rc.detect_microphones(self.cfg.get("ffmpeg_path", ""), self.lang)
        self.mon_combo.clear()
        self.mon_combo.addItems([m["label"] for m in self.monitors])
        prim = next((i for i, m in enumerate(self.monitors) if m["primary"]), 0)
        if self.monitors:
            self.mon_combo.setCurrentIndex(prim)
        self.mic_combo.clear()
        self.mic_combo.addItems([m["label"] for m in self.microphones])
        if len(self.microphones) > 1:
            self.mic_combo.setCurrentIndex(1)

    def _reload_local_models(self):
        self.local_models = ac.list_local_models(self.cfg.get("models_dir", ""), self.lang)
        self.an_model_combo.clear()
        if self.local_models:
            self.an_model_combo.addItems([m["label"] for m in self.local_models])
        else:
            empty_msg = "No local model found (set in Setup)" if self.lang == "en" else "未偵測到離線模型（請至設定頁手動指定）"
            self.an_model_combo.addItem(empty_msg)

    def _load_settings_into_ui(self):
        self.cfg_ffmpeg.setText(self.cfg.get("ffmpeg_path", ""))
        self.cfg_models.setText(self.cfg.get("models_dir", ""))
        self.cfg_outroot.setText(self.cfg.get("recordings_dir", ""))
        prov = self.cfg.get("vision_provider", "local")
        idx = self.cfg_provider.findText(prov)
        self.cfg_provider.setCurrentIndex(max(0, idx))
        self.cfg_gkey.setText(self.cfg.get("gemini_api_key", ""))
        self.cfg_gmodel.setText(self.cfg.get("gemini_model", "gemini-2.5-flash"))
        self.cfg_ckey.setText(self.cfg.get("claude_api_key", ""))
        self.cfg_cmodel.setText(self.cfg.get("claude_model", "claude-sonnet-4-20250514"))
        self.cfg_ourl.setText(self.cfg.get("ollama_url", "http://127.0.0.1:11434"))
        self.cfg_omodel.setText(self.cfg.get("ollama_model", "qwen2.5vl:7b"))
        if prov in self.brain_btns:
            self.brain_btns[prov][0].setChecked(True)
        self._sync_brain_buttons_style()

    def _sync_brain_buttons_style(self):
        for key, (btn, ico) in self.brain_btns.items():
            btn.setIcon(icons.make_icon(ico, "#ffffff" if btn.isChecked() else "#52636b", 15))

    def on_quick_brain_switch(self, key):
        self.cfg["vision_provider"] = key
        idx = self.cfg_provider.findText(key)
        if idx >= 0:
            self.cfg_provider.setCurrentIndex(idx)
        sm.save_settings(self.cfg)
        self._sync_brain_buttons_style()
        if key == "gemini" and not self.cfg.get("gemini_api_key"):
            self.an_status_lbl.setText("尚未填入 Gemini 金鑰，請點右側鑰匙圖示前往設定。" if self.lang != "en" else "Gemini API key missing — click the key icon to configure.")
        elif key == "claude" and not self.cfg.get("claude_api_key"):
            self.an_status_lbl.setText("尚未填入 Claude 金鑰，請點右側鑰匙圖示前往設定。" if self.lang != "en" else "Claude API key missing — click the key icon to configure.")

    def _load_terms_into_ui(self):
        pairs = sm.load_custom_terms()
        self.terms_edit.setPlainText("\n".join(f"{a} => {b}" for a, b in pairs))

    def save_terms(self):
        parsed = []
        for ln in self.terms_edit.toPlainText().splitlines():
            if "=>" in ln:
                a, b = ln.split("=>", 1)
                if a.strip():
                    parsed.append((a.strip(), b.strip()))
        sm.save_custom_terms(parsed)
        QMessageBox.information(self, "KentCast", self._t("terms_saved", n=len(parsed)))

    def browse_ffmpeg(self):
        fn, _ = QFileDialog.getOpenFileName(self, "Select ffmpeg", self.cfg_ffmpeg.text(), "Executable (*.exe);;All (*.*)")
        if fn:
            self.cfg_ffmpeg.setText(fn)

    def browse_models_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Select Models Folder", self.cfg_models.text())
        if d:
            self.cfg_models.setText(d)

    def choose_recordings_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Select Recordings Folder", self.cfg.get("recordings_dir", ""))
        if d:
            self.cfg["recordings_dir"] = d
            self.cfg_outroot.setText(d)
            sm.save_settings(self.cfg)
            self._update_disk_space()

    def save_all_settings(self):
        self.cfg["ffmpeg_path"] = self.cfg_ffmpeg.text().strip()
        self.cfg["models_dir"] = self.cfg_models.text().strip()
        self.cfg["recordings_dir"] = self.cfg_outroot.text().strip()
        self.cfg["vision_provider"] = self.cfg_provider.currentText()
        self.cfg["gemini_api_key"] = self.cfg_gkey.text().strip()
        self.cfg["gemini_model"] = self.cfg_gmodel.text().strip() or "gemini-2.5-flash"
        self.cfg["claude_api_key"] = self.cfg_ckey.text().strip()
        self.cfg["claude_model"] = self.cfg_cmodel.text().strip() or "claude-sonnet-4-20250514"
        self.cfg["ollama_url"] = self.cfg_ourl.text().strip() or "http://127.0.0.1:11434"
        self.cfg["ollama_model"] = self.cfg_omodel.text().strip() or "qwen2.5vl:7b"
        sm.save_settings(self.cfg)
        if self.cfg["vision_provider"] in self.brain_btns:
            self.brain_btns[self.cfg["vision_provider"]][0].setChecked(True)
            self._sync_brain_buttons_style()
        self._reload_devices()
        self._reload_local_models()
        self._update_disk_space()
        self.conn_status_lbl.setText(self._t("cfg_saved"))

    def test_brain_connection(self):
        tmp = dict(self.cfg)
        tmp["vision_provider"] = self.cfg_provider.currentText()
        tmp["gemini_api_key"] = self.cfg_gkey.text().strip()
        tmp["gemini_model"] = self.cfg_gmodel.text().strip()
        tmp["claude_api_key"] = self.cfg_ckey.text().strip()
        tmp["claude_model"] = self.cfg_cmodel.text().strip()
        tmp["ollama_url"] = self.cfg_ourl.text().strip()
        tmp["ollama_model"] = self.cfg_omodel.text().strip()
        self.conn_status_lbl.setText("..." if self.lang == "en" else "連線測試中...")
        self.test_conn_btn.setEnabled(False)
        threading.Thread(target=lambda: self.signals.conn_result.emit(*vr.test_connection(tmp, self.lang)), daemon=True).start()

    def _on_conn_result(self, ok, msg):
        self.test_conn_btn.setEnabled(True)
        self.conn_status_lbl.setText(msg)
        self.conn_status_lbl.setStyleSheet(f"color: {'#0f6e6a' if ok else '#c0392b'}; font-weight: 700;")

    # ---------- 錄影功能實作 ----------

    def _cur_mon(self):
        idx = self.mon_combo.currentIndex()
        return self.monitors[idx] if 0 <= idx < len(self.monitors) else self.monitors[0]

    def _cur_mic(self):
        idx = self.mic_combo.currentIndex()
        return self.microphones[idx] if 0 <= idx < len(self.microphones) else self.microphones[0]

    def _cur_engine(self):
        return self.ENGINE_LIST[max(0, self.eng_combo.currentIndex())][2]

    def _cur_rot(self):
        return self.ROT_LIST[max(0, self.rot_combo.currentIndex())][2]

    def _cur_quality(self):
        q = self.QUALITY_LIST[max(0, self.qual_combo.currentIndex())]
        return q[2], q[3]

    def _update_disk_space(self):
        p = self.cfg.get("recordings_dir") or APP_ROOT
        while p and not os.path.exists(p):
            par = os.path.dirname(p)
            if par == p:
                break
            p = par
        try:
            gb = shutil.disk_usage(p or APP_ROOT).free / (1024.0 ** 3)
            self.stat_disk_val.setText(f"{gb:.1f} GB")
        except Exception:
            self.stat_disk_val.setText("--")

    def preview_monitor(self):
        self._flash = ScreenFlashOverlay(self._cur_mon())
        self._flash.show()

    def run_quick_test(self):
        if self.is_recording or self.is_finalizing or self.is_testing:
            return
        ff = self.cfg.get("ffmpeg_path", "")
        if not ff or not os.path.isfile(ff):
            QMessageBox.warning(self, "KentCast", "找不到影音核心 (ffmpeg)，請先至「設定」頁指定。")
            return
        mon, mic, eng, rot = self._cur_mon(), self._cur_mic(), self._cur_engine(), self._cur_rot()
        if eng == "dda" and mon["device"] == "ALL":
            QMessageBox.information(self, "KentCast", "高速硬體引擎僅支援單顆螢幕，錄全景請切換相容引擎。")
            return
        self.is_testing = True
        self.test_btn.setEnabled(False)
        self.rec_btn.setEnabled(False)
        self.status_pill.setText(f"● {self._t('status_test')}")
        self.rec_msg.setText("3 秒快測進行中..." if self.lang != "en" else "Running 3s check...")

        def worker():
            out_root = self.cfg.get("recordings_dir") or os.path.join(APP_ROOT, "recordings")
            tdir = os.path.join(out_root, f"{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_錄前3秒快測")
            os.makedirs(tdir, exist_ok=True)
            mkv = os.path.join(tdir, "快測影片.mkv")
            logp = os.path.join(tdir, "快測紀錄.log")
            cmd = rc.build_record_cmd(ff, mon, mic, 15, 25, eng, rot, mkv)
            cf = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            with open(logp, "wb") as lf:
                proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=lf, stderr=subprocess.STDOUT, creationflags=cf)
                time.sleep(3.2)
                if proc.poll() is None:
                    try:
                        proc.stdin.write(b"q\n")
                        proc.stdin.flush()
                    except Exception:
                        pass
                    try:
                        proc.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        proc.terminate()
            probe = rc.probe_media_streams(rc.find_ffprobe(ff), mkv)
            log_txt = open(logp, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(logp) else ""
            self.signals.test_done.emit(tdir, mic, probe, log_txt)

        threading.Thread(target=worker, daemon=True).start()

    def _on_test_done(self, tdir, mic, probe, log_txt):
        self.is_testing = False
        self.test_btn.setEnabled(True)
        self.rec_btn.setEnabled(True)
        self.current_session_dir = tdir
        self.last_path_edit.setText(tdir)
        need_a = bool(mic.get("id"))
        if probe["has_video"] and probe["width"] > 0 and ((not need_a) or probe["has_audio"]):
            self.status_pill.setText(f"● {self._t('status_done')}")
            self.rec_msg.setText(f"快測通過！{probe['width']}×{probe['height']} · {probe['duration']:.1f}s")
        else:
            err = rc.translate_ffmpeg_error(log_txt, self.lang)
            self.status_pill.setText(f"● {self._t('status_err')}")
            self.rec_msg.setText(err)
            QMessageBox.warning(self, "KentCast", err)

    def start_recording(self):
        if self.is_recording or self.is_finalizing or self.is_testing:
            return
        ff = self.cfg.get("ffmpeg_path", "")
        if not ff or not os.path.isfile(ff):
            QMessageBox.warning(self, "KentCast", "找不到影音核心 (ffmpeg)，請先至「設定」頁指定。")
            return
        mon, mic, eng, rot = self._cur_mon(), self._cur_mic(), self._cur_engine(), self._cur_rot()
        if eng == "dda" and mon["device"] == "ALL":
            QMessageBox.information(self, "KentCast", "高速硬體引擎僅支援單顆螢幕，錄全景請切換相容引擎。")
            return
        fps, crf = self._cur_quality()
        out_root = self.cfg.get("recordings_dir") or os.path.join(APP_ROOT, "recordings")
        os.makedirs(out_root, exist_ok=True)
        cname = rc.sanitize_name(self.task_input.text())
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        sdir = os.path.join(out_root, f"{ts}_{cname}" if cname else f"{ts}_KentCast")
        os.makedirs(sdir, exist_ok=True)

        self.current_session_dir = sdir
        self.current_mkv_path = os.path.join(sdir, "錄影檔_原始安全版.mkv")
        self.current_mp4_path = os.path.join(sdir, "錄影檔_通用播放版.mp4")
        self.current_action_path = os.path.join(sdir, "動作與點擊時間點紀錄.json")
        self.current_log_path = os.path.join(sdir, "錄影執行紀錄.log")
        self.current_mon, self.current_mic = mon, mic

        cmd = rc.build_record_cmd(ff, mon, mic, fps, crf, eng, rot, self.current_mkv_path)
        cf = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            self.log_file_handle = open(self.current_log_path, "wb")
            self.record_process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=self.log_file_handle, stderr=subprocess.STDOUT, creationflags=cf)
        except Exception as e:
            if self.log_file_handle:
                self.log_file_handle.close()
                self.log_file_handle = None
            QMessageBox.critical(self, "KentCast", str(e))
            return

        self.record_start_mono = time.monotonic()
        self.action_tracker = rc.ActionTracker(mon, self.record_start_mono) if self.chk_track.isChecked() else None
        if self.action_tracker:
            self.action_tracker.start()

        self.is_recording = True
        self.rec_btn.setEnabled(False)
        self.test_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.flag_btn.setEnabled(bool(self.action_tracker))
        self.last_path_edit.setText(sdir)
        self.rec_msg.setText(f"{mon['label']}")
        self.poll_timer.start()
        if self.chk_min.isChecked():
            QTimer.singleShot(500, self.showMinimized)

    def _poll_recording(self):
        if not self.is_recording:
            self.poll_timer.stop()
            return
        if self.record_process and self.record_process.poll() is not None:
            self.poll_timer.stop()
            self._handle_rec_crash()
            return
        el = time.monotonic() - self.record_start_mono
        self.stat_time_val.setText(rc.format_duration(el))
        if os.path.isfile(self.current_mkv_path):
            self.stat_size_val.setText(rc.format_size_short(os.path.getsize(self.current_mkv_path), self.lang))
        if self.action_tracker:
            self.stat_click_val.setText(str(self.action_tracker.count()))
        self.blink_on = not self.blink_on
        self.status_pill.setText(f"{'●' if self.blink_on else '○'} {self._t('status_rec')}")
        self.status_pill.setStyleSheet(
            "background: #c0392b; color: #ffffff; border: 1px solid #f5b7b1; border-radius: 13px; padding: 4px 12px; font-weight: 700;"
        )

    def _handle_rec_crash(self):
        self.is_recording = False
        if self.action_tracker:
            self.action_tracker.stop()
            self._save_actions()
        if self.log_file_handle:
            self.log_file_handle.close()
            self.log_file_handle = None
        txt = open(self.current_log_path, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(self.current_log_path) else ""
        err = rc.translate_ffmpeg_error(txt, self.lang)
        self.rec_btn.setEnabled(True)
        self.test_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.flag_btn.setEnabled(False)
        self.status_pill.setStyleSheet("")
        self.status_pill.setText(f"● {self._t('status_err')}")
        self.rec_msg.setText(err)
        QMessageBox.warning(self, "KentCast", err)

    def add_marker(self):
        if self.is_recording and self.action_tracker:
            self.action_tracker.add_manual_marker("Bookmark")
            self.stat_click_val.setText(str(self.action_tracker.count()))

    def _save_actions(self):
        if not self.action_tracker:
            return
        with open(self.current_action_path, "w", encoding="utf-8") as f:
            json.dump({
                "建立時間": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "錄製螢幕": self.current_mon,
                "收音麥克風": self.current_mic.get("display", "") if self.current_mic else "",
                "事件總數": self.action_tracker.count(),
                "事件清單": self.action_tracker.snapshot(),
            }, f, ensure_ascii=False, indent=2)

    def stop_recording(self):
        if not self.is_recording or self.is_finalizing:
            return
        self.is_recording = False
        self.is_finalizing = True
        self.poll_timer.stop()
        self.stop_btn.setEnabled(False)
        self.flag_btn.setEnabled(False)
        self.status_pill.setStyleSheet("")
        self.status_pill.setText(f"● {self._t('status_pack')}")
        if self.action_tracker:
            self.action_tracker.stop()
            self._save_actions()

        ff = self.cfg.get("ffmpeg_path", "")
        do_mp4 = self.chk_mp4.isChecked()

        def worker():
            proc = self.record_process
            self.record_process = None
            if proc and proc.poll() is None:
                try:
                    proc.stdin.write(b"q\n")
                    proc.stdin.flush()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.terminate()
            if self.log_file_handle:
                try:
                    self.log_file_handle.close()
                except Exception:
                    pass
                self.log_file_handle = None
            mp4_ok = False
            if do_mp4 and os.path.isfile(self.current_mkv_path) and os.path.getsize(self.current_mkv_path) > 0:
                cf = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                r = subprocess.run([ff, "-y", "-hide_banner", "-i", self.current_mkv_path, "-c", "copy", "-movflags", "+faststart", self.current_mp4_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=cf, timeout=180)
                mp4_ok = (r.returncode == 0 and os.path.isfile(self.current_mp4_path))
            probe = rc.probe_media_streams(rc.find_ffprobe(ff), self.current_mp4_path if mp4_ok else self.current_mkv_path)
            self.signals.finalize_done.emit(mp4_ok, probe)

        threading.Thread(target=worker, daemon=True).start()

    def _on_finalize_done(self, mp4_ok, probe):
        self.is_finalizing = False
        self.rec_btn.setEnabled(True)
        self.test_btn.setEnabled(True)
        self._update_disk_space()
        if probe["has_video"]:
            self.status_pill.setText(f"● {self._t('status_done')}")
            self.rec_msg.setText(f"{probe['width']}×{probe['height']} · {probe['duration']:.1f}s")
            self.an_target_edit.setText(self.current_session_dir)
        else:
            self.status_pill.setText(f"● {self._t('status_err')}")

    def open_latest_folder(self):
        p = self.current_session_dir if os.path.isdir(self.current_session_dir) else self.cfg.get("recordings_dir", "")
        if p and os.path.isdir(p):
            os.startfile(p)

    def copy_latest_path(self):
        p = self.last_path_edit.text().strip()
        if p:
            QApplication.clipboard().setText(p)

    def send_to_analyze(self):
        if self.current_session_dir and os.path.isdir(self.current_session_dir):
            self.an_target_edit.setText(self.current_session_dir)
        self.switch_page(1)

    # ---------- 一鍵分析產出實作 ----------

    def pick_analysis_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Select Folder", self.cfg.get("recordings_dir", ""))
        if d:
            self.an_target_edit.setText(d)

    def pick_analysis_file(self):
        fn, _ = QFileDialog.getOpenFileName(self, "Select Video", self.cfg.get("recordings_dir", ""), "Video (*.mp4 *.mkv *.mov *.webm *.avi);;All (*.*)")
        if fn:
            self.an_target_edit.setText(fn)

    def start_analysis(self):
        if self.is_analyzing or self.is_recording or self.is_finalizing:
            return
        target = self.an_target_edit.text().strip()
        if not target or not os.path.exists(target):
            QMessageBox.warning(self, "KentCast", "請先選擇錄影資料夾或影片檔案。" if self.lang != "en" else "Please select a recording folder or video file first.")
            return
        idx = self.an_model_combo.currentIndex()
        mkey = self.local_models[idx]["key"] if 0 <= idx < len(self.local_models) else "large-v3"

        self.is_analyzing = True
        self.cancel_event.clear()
        self.last_analysis_result = None
        self.an_run_btn.setEnabled(False)
        self.an_cancel_btn.setEnabled(True)
        for b in [self.open_html_btn, self.open_txt_btn, self.open_out_btn]:
            b.setEnabled(False)
        self.an_prog.setValue(0)
        self.an_log.clear()
        self.status_pill.setText(f"● {self._t('status_analyze')}")

        cfg_snap = dict(self.cfg)
        terms = sm.load_custom_terms()
        title = self.an_title_edit.text()
        en_sp, dr_red, mk_sh = self.chk_speech.isChecked(), self.chk_red.isChecked(), self.chk_sheets.isChecked()

        def worker():
            try:
                res = ac.run_full_analysis(
                    cfg=cfg_snap, target_path=target, manual_title=title, model_key=mkey,
                    enable_speech=en_sp, draw_red=dr_red, make_sheets=mk_sh, terms=terms,
                    log_cb=lambda m: self.signals.an_log.emit(m),
                    progress_cb=lambda p, m: self.signals.an_prog.emit(p, m),
                    cancel_event=self.cancel_event,
                )
                self.signals.an_ok.emit(res)
            except InterruptedError:
                self.signals.an_cancel.emit()
            except Exception as e:
                self.signals.an_err.emit(str(e))

        threading.Thread(target=worker, daemon=True).start()

    def cancel_analysis(self):
        self.cancel_event.set()
        self.an_cancel_btn.setEnabled(False)

    def _append_log(self, msg):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.an_log.appendPlainText(f"[{ts}] {msg}")

    def _on_an_prog(self, pct, msg):
        self.an_prog.setValue(pct)
        self.an_status_lbl.setText(msg)

    def _on_an_ok(self, res):
        self.is_analyzing = False
        self.last_analysis_result = res
        self.an_run_btn.setEnabled(True)
        self.an_cancel_btn.setEnabled(False)
        for b in [self.open_html_btn, self.open_txt_btn, self.open_out_btn]:
            b.setEnabled(True)
        self.status_pill.setText(f"● {self._t('status_done')}")

    def _on_an_cancel(self):
        self.is_analyzing = False
        self.an_run_btn.setEnabled(True)
        self.an_cancel_btn.setEnabled(False)
        self.status_pill.setText(f"● {self._t('status_idle')}")

    def _on_an_err(self, msg):
        self.is_analyzing = False
        self.an_run_btn.setEnabled(True)
        self.an_cancel_btn.setEnabled(False)
        self.status_pill.setText(f"● {self._t('status_err')}")
        self.an_status_lbl.setText(msg)
        QMessageBox.critical(self, "KentCast", msg)

    def open_result_key(self, key):
        if self.last_analysis_result and os.path.exists(self.last_analysis_result.get(key, "")):
            os.startfile(self.last_analysis_result[key])

    def closeEvent(self, event):
        if self.is_recording:
            self.is_recording = False
            if self.action_tracker:
                self.action_tracker.stop()
                self._save_actions()
            if self.record_process and self.record_process.poll() is None:
                try:
                    self.record_process.stdin.write(b"q\n")
                    self.record_process.stdin.flush()
                    self.record_process.wait(timeout=5)
                except Exception:
                    self.record_process.terminate()
            if self.log_file_handle:
                try:
                    self.log_file_handle.close()
                except Exception:
                    pass
        if self.is_analyzing:
            self.cancel_event.set()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(BRAND_QSS)
    app.setFont(QFont("Microsoft JhengHei UI", 10))
    win = KentCastWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
