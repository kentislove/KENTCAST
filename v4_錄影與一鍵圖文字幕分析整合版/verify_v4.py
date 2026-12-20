# -*- coding: utf-8 -*-
"""第四版完整整合驗證腳本：測試分析引擎全流程、詞庫載入與雙分頁視窗安全啟閉"""

import os
import sys
import tkinter as tk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

import analyzer_engine as ae
import screen_recorder_v4 as sr4


def main():
    ff = sr4.find_ffmpeg()
    print("影音核心:", ff)
    assert ff and os.path.isfile(ff)

    models = ae.list_available_models()
    print("偵測到本機語音模型數:", len(models))
    for m in models:
        print("  -", m["key"], "=>", m["label"])

    terms = ae.load_custom_terms()
    print("載入商用校對詞庫筆數:", len(terms))
    assert len(terms) >= 20

    # 用 3 秒快測短片實測完整一鍵分析流水線（不觸碰已精修定稿的 TEST 資料夾）
    sample_dir = r"F:\雜記\專屬單機長時間錄影小工具\recordings\20261219_233229_錄前3秒快測"
    res = ae.run_full_analysis(
        ffmpeg_path=ff,
        target_path=sample_dir,
        manual_title="第四版整合流程實機驗證手冊",
        model_key="small",
        enable_speech=True,
        draw_red_circle=True,
        make_sheets=True,
        log_cb=lambda m: print("  [日誌]", m),
        progress_cb=lambda p, m: print(f"  [進度 {p:3d}%] {m}"),
    )
    print("實機分析產出結果:", res)
    for k in ["html_path", "md_path", "txt_path", "srt_path", "json_path"]:
        assert os.path.isfile(res[k]), f"缺少產出檔: {k}"
        print(f"  已驗證存在 ({os.path.getsize(res[k])} 位元組): {res[k]}")

    # 測試雙分頁主視窗啟動、切換分頁與安全關閉
    root = tk.Tk()
    app = sr4.RecorderAndAnalyzerApp(root)
    print("視窗預設螢幕:", app.monitor_var.get())
    print("視窗預設引擎:", app.engine_var.get())
    print("視窗預設方向:", app.rotation_var.get())
    root.after(400, lambda: app.notebook.select(app.tab_analyze))
    root.after(900, app.on_close)
    root.mainloop()
    print("第四版雙分頁視窗啟動、分頁切換與安全關閉：全部通過！")


if __name__ == "__main__":
    main()
