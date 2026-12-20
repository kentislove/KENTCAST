# -*- coding: utf-8 -*-
"""第二版功能與強制影像軌防呆驗證腳本"""

import os
import subprocess
import sys
import tkinter as tk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
import screen_recorder as sr


def main():
    ff = sr.find_ffmpeg()
    fp = sr.find_ffprobe(ff)
    mons = sr.detect_monitors()
    mics = sr.detect_microphones(ff)
    print("影音核心:", ff)
    print("影音檢驗核心:", fp)
    print("螢幕選項數:", len(mons))
    print("麥克風選項數:", len(mics))

    # 測試強制影像軌防呆（遇到系統拒絕擷取時，應立即回傳非 0 代碼並由中文翻譯器清楚解釋）
    mon = next((m for m in mons if m["device"] != "ALL" and m["w"] >= m["h"]), mons[0])
    mic = mics[1] if len(mics) > 1 else mics[0]
    test_dir = os.path.join(os.path.dirname(BASE_DIR), "recordings", "20261219_第二版防呆與介面測試")
    os.makedirs(test_dir, exist_ok=True)
    mkv = os.path.join(test_dir, "測試輸出.mkv")

    cmd = sr.build_ffmpeg_record_cmd(ff, mon, mic, 15, 25, "gdi", mkv)
    res = subprocess.run(
        cmd,
        input=b"q\n",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=15,
    )
    out_text = res.stdout.decode("utf-8", errors="replace")
    print("防呆測試結束代碼:", res.returncode)
    if res.returncode != 0:
        print("中文防呆翻譯輸出:\n", sr.translate_ffmpeg_error(out_text))
    else:
        probe = sr.probe_media_streams(fp, mkv)
        print("影像與聲音檢驗:", probe)

    # 測試第二版視窗正常啟動與自動關閉
    root = tk.Tk()
    app = sr.ScreenRecorderApp(root)
    root.after(800, app.on_close)
    root.mainloop()
    print("第二版視窗啟動與安全關閉：完全成功！")


if __name__ == "__main__":
    main()
