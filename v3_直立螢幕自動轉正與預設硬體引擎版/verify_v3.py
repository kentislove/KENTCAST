# -*- coding: utf-8 -*-
"""第三版直立螢幕旋轉偵測、自動轉正濾鏡與視窗啟動驗證腳本"""

import os
import sys
import tkinter as tk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
import screen_recorder as sr


def main():
    ff = sr.find_ffmpeg()
    mons = sr.detect_monitors()
    mics = sr.detect_microphones(ff)

    print("偵測螢幕清單與旋轉狀態:")
    for m in mons:
        rot_filter = sr.resolve_rotation_filter(m, "dda", "auto")
        print(f"  - {m['label']} | 系統旋轉值={m['orientation']} | 自動套用濾鏡='{rot_filter}'")

    primary = next(m for m in mons if m["primary"])
    mic = mics[1] if len(mics) > 1 else mics[0]
    cmd = sr.build_ffmpeg_record_cmd(ff, primary, mic, 20, 23, "dda", "auto", "demo.mkv")
    fc_idx = cmd.index("-filter_complex")
    print("主螢幕實際濾鏡鏈:", cmd[fc_idx + 1])
    assert "transpose=2" in cmd[fc_idx + 1], "主螢幕直立自動轉正濾鏡未生效！"

    # 測試第三版介面啟動與安全關閉
    root = tk.Tk()
    app = sr.ScreenRecorderApp(root)
    print("視窗預設選中螢幕:", app.monitor_var.get())
    print("視窗預設擷取引擎:", app.engine_var.get())
    print("視窗預設方向校正:", app.rotation_var.get())
    root.after(800, app.on_close)
    root.mainloop()
    print("第三版介面啟動與安全關閉驗證：全部通過！")


if __name__ == "__main__":
    main()
