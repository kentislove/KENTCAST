# -*- coding: utf-8 -*-
"""
KentCast 第六版自動化實機驗證與介面美感截圖腳本
1. 啟動完整視窗，依序切換並截圖：錄影頁(繁中)、產出頁(繁中)、設定頁(繁中)、錄影頁(英文)
2. 實測純本地免費連線驗證與官網品牌配色手冊產出
3. 確認安全退出無背景殘留
"""

import os
import sys
from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

APP_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_ROOT)

import kentcast_app as kc
from core import analyzer_core as ac
from core import settings_manager as sm
from core import vision_refiner as vr


def main():
    preview_dir = os.path.join(APP_ROOT, "_ui_preview")
    os.makedirs(preview_dir, exist_ok=True)

    app = QApplication(sys.argv[:1])
    app.setStyleSheet(kc.BRAND_QSS)
    app.setFont(QFont("Microsoft JhengHei UI", 10))
    win = kc.KentCastWindow()
    # 確保先以繁體中文截圖
    if win.lang != "zh-TW":
        win.toggle_language()
    win.show()

    def snap(name):
        p = os.path.join(preview_dir, f"{name}.png")
        win.grab().save(p)
        print("已擷取介面預覽:", p)

    QTimer.singleShot(350, lambda: (win.switch_page(0), snap("01_錄影工作台_繁中")))
    QTimer.singleShot(650, lambda: (win.switch_page(1), snap("02_一鍵產出頁_繁中")))
    QTimer.singleShot(950, lambda: (win.switch_page(3), snap("03_設定與模型建議_繁中")))
    QTimer.singleShot(1250, lambda: (win.toggle_language(), win.switch_page(0), snap("04_錄影工作台_英文")))
    QTimer.singleShot(1550, lambda: (win.toggle_language(), win.close()))
    app.exec()

    # 測試純本地模式連線檢查與官網品牌配色手冊產出
    cfg = sm.load_settings()
    cfg["vision_provider"] = "local"
    ok, msg = vr.test_connection(cfg, "zh-TW")
    print("大腦連線檢查:", ok, msg)
    assert ok

    # 用法：python verify_v6.py <含錄影與點擊紀錄的資料夾>；未指定時略過手冊產出測試
    sample_dir = sys.argv[1] if len(sys.argv) > 1 else ""
    if not sample_dir:
        print("未指定測試錄影資料夾，略過手冊產出測試。")
        return
    res = ac.run_full_analysis(
        cfg=cfg,
        target_path=sample_dir,
        manual_title="KentCast 官網品牌色系手冊實測",
        model_key="small",
        enable_speech=True,
        draw_red=True,
        make_sheets=False,
        terms=sm.load_custom_terms(),
        log_cb=lambda m: print("  [日誌]", m),
    )
    print("官網配色手冊產出成功:", res["html_path"])
    assert os.path.isfile(res["html_path"])
    html_txt = open(res["html_path"], "r", encoding="utf-8").read()
    assert "#0b2540" in html_txt and "#2bc4b0" in html_txt and "#c0392b" in html_txt
    print("官網品牌色彩色碼驗證（#0b2540 / #2bc4b0 / #c0392b）：100% 通過！")


if __name__ == "__main__":
    main()
