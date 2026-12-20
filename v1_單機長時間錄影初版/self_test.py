# -*- coding: utf-8 -*-
"""
單機長時間錄影小工具 — 自動實機檢測腳本
用途：驗證多螢幕偵測、麥克風辨識、3.5 秒實際錄影與收音、無損標準影片封裝、以及介面啟動與自動關閉。
"""

import json
import os
import subprocess
import sys
import time
import tkinter as tk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
import screen_recorder as sr


def main():
    ff = sr.find_ffmpeg()
    print("影音核心路徑:", ff)
    assert ff and os.path.isfile(ff), "找不到影音核心"

    mons = sr.detect_monitors()
    print("偵測到螢幕選項數:", len(mons))
    for m in mons:
        print("  -", m["label"])
    assert len(mons) >= 1, "未偵測到螢幕"

    mics = sr.detect_microphones(ff)
    print("偵測到音訊選項數:", len(mics))
    for d in mics:
        print("  -", d["label"], "=>", d["id"])

    mon = next((m for m in mons if m["device"] != "ALL" and m["w"] >= m["h"]), mons[0])
    mic = mics[1] if len(mics) > 1 else mics[0]

    test_dir = os.path.join(os.path.dirname(BASE_DIR), "recordings", "20261219_系統自動實機測試驗證")
    os.makedirs(test_dir, exist_ok=True)
    mkv_path = os.path.join(test_dir, "錄影檔_原始安全版.mkv")
    mp4_path = os.path.join(test_dir, "錄影檔_通用播放版.mp4")
    log_path = os.path.join(test_dir, "錄影執行紀錄.log")
    act_path = os.path.join(test_dir, "動作與點擊時間點紀錄.json")

    cmd = [
        ff, "-y", "-hide_banner",
        "-thread_queue_size", "1024",
        "-f", "gdigrab", "-framerate", "20", "-draw_mouse", "1",
        "-offset_x", str(mon["x"]), "-offset_y", str(mon["y"]),
        "-video_size", f"{mon['w']}x{mon['h']}",
        "-i", "desktop",
    ]
    if mic["id"]:
        cmd.extend(["-thread_queue_size", "1024", "-f", "dshow", "-rtbufsize", "128M", "-i", f"audio={mic['id']}"])
    cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-g", "40"])
    if mic["id"]:
        cmd.extend(["-c:a", "aac", "-b:a", "128k", "-ac", "1", "-ar", "44100", "-af", "aresample=async=1"])
    cmd.append(mkv_path)

    with open(log_path, "wb") as lf:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=lf,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        tracker = sr.ActionTracker(mon, time.monotonic())
        tracker.start()
        time.sleep(1.5)
        tracker.add_manual_marker("系統自動實機測試標記")
        time.sleep(2.0)
        tracker.stop()
        proc.stdin.write(b"q\n")
        proc.stdin.flush()
        ret = proc.wait(timeout=12)

    print("錄影結束代碼:", ret)
    print("原始安全檔大小:", os.path.getsize(mkv_path) if os.path.isfile(mkv_path) else 0)

    r2 = subprocess.run(
        [ff, "-y", "-hide_banner", "-i", mkv_path, "-c", "copy", "-movflags", "+faststart", mp4_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=60,
    )
    print("無損封裝代碼:", r2.returncode)
    print("通用標準檔大小:", os.path.getsize(mp4_path) if os.path.isfile(mp4_path) else 0)

    with open(act_path, "w", encoding="utf-8") as f:
        json.dump({
            "測試說明": "系統自動實機驗證紀錄",
            "錄製螢幕": mon,
            "收音麥克風": mic["display"],
            "事件清單": tracker.snapshot(),
        }, f, ensure_ascii=False, indent=2)

    ffprobe = os.path.join(os.path.dirname(ff), "ffprobe.exe")
    p = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,sample_rate:format=duration", "-of", "json", mp4_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    print("影音軌驗證結果:\n", p.stdout.decode("utf-8", errors="replace"))

    # 測試視窗介面啟動並於 0.8 秒後自動安全關閉
    root = tk.Tk()
    app = sr.ScreenRecorderApp(root)
    root.after(800, app.on_close)
    root.mainloop()
    print("視窗介面啟動與自動關閉驗證：成功！")


if __name__ == "__main__":
    main()
