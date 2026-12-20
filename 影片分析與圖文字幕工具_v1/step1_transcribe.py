# -*- coding: utf-8 -*-
"""
步驟一：抽取影片音軌並執行本機高精度繁體中文語音辨識
用途：
1. 從影片檔抽取 16kHz 單聲道無損音訊檔供語音模型使用
2. 自動優先使用顯卡加速載入本機 large-v3（無顯卡時改用處理器與 small/medium）
3. 透過 OpenCC (s2twp) 轉為台灣慣用繁體中文
4. 輸出帶時間軸的逐字稿 JSON、純文字稿與標準 SRT 字幕檔
"""

import json
import os
import subprocess
import sys
import time
import ctranslate2
from faster_whisper import WhisperModel
from opencc import OpenCC

FFMPEG_PATH = r"F:\STUDIO0808\ffmpeg_bin\ffmpeg.exe"
MODEL_ROOT = r"F:\STUDIO0808\models"


def fmt_srt_time(sec):
    s = max(0.0, float(sec))
    hrs = int(s // 3600)
    mins = int((s % 3600) // 60)
    secs = int(s % 60)
    ms = int(round((s - int(s)) * 1000))
    if ms >= 1000:
        secs += 1
        ms -= 1000
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def fmt_mmss(sec):
    s = max(0.0, float(sec))
    mins = int(s // 60)
    secs = s % 60
    return f"{mins:02d}:{secs:05.2f}"


def main():
    if len(sys.argv) < 2:
        print("請傳入錄影任務資料夾路徑")
        sys.exit(1)

    session_dir = sys.argv[1]
    mp4_path = os.path.join(session_dir, "錄影檔_通用播放版.mp4")
    if not os.path.isfile(mp4_path):
        mp4_path = os.path.join(session_dir, "錄影檔_原始安全版.mkv")

    out_dir = os.path.join(session_dir, "分析產出")
    os.makedirs(out_dir, exist_ok=True)

    wav_path = os.path.join(out_dir, "抽取音軌_16k.wav")
    print("開始抽取音軌:", mp4_path)
    r = subprocess.run(
        [
            FFMPEG_PATH, "-y", "-hide_banner", "-loglevel", "error",
            "-i", mp4_path,
            "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
            wav_path,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    if r.returncode != 0 or not os.path.isfile(wav_path):
        print("抽取音軌失敗:", r.stderr.decode("utf-8", errors="replace"))
        sys.exit(2)

    cuda_cnt = 0
    try:
        cuda_cnt = ctranslate2.get_cuda_device_count()
    except Exception:
        cuda_cnt = 0

    print("偵測到顯卡數量:", cuda_cnt)
    t0 = time.time()
    model = None
    used_cfg = ""

    candidates = []
    if cuda_cnt > 0:
        candidates.extend([
            (os.path.join(MODEL_ROOT, "large-v3"), "cuda", "float16"),
            (os.path.join(MODEL_ROOT, "large-v3"), "cuda", "int8_float16"),
            (os.path.join(MODEL_ROOT, "medium"), "cuda", "float16"),
        ])
    candidates.extend([
        (os.path.join(MODEL_ROOT, "medium"), "cpu", "int8"),
        (os.path.join(MODEL_ROOT, "small"), "cpu", "int8"),
    ])

    for mpath, dev, ctype in candidates:
        if not os.path.isdir(mpath):
            continue
        try:
            print(f"嘗試載入模型: {os.path.basename(mpath)} ({dev}/{ctype})")
            model = WhisperModel(mpath, device=dev, compute_type=ctype)
            used_cfg = f"{os.path.basename(mpath)} ({dev}/{ctype})"
            break
        except Exception as e:
            print(f"  載入失敗，切換備援 ({type(e).__name__}: {e})")

    if model is None:
        print("無法載入任何本機語音模型")
        sys.exit(3)

    print("開始辨識語音，使用配置:", used_cfg)
    cc = OpenCC("s2twp")

    initial_prompt = "以下是台灣繁體中文的電腦軟體操作教學與講解，包含企業商務總管、基本資料、客戶資料、產品資料、進銷存、報價單、訂單、銷貨單、應收帳款、傳票、零用金管理與報表查詢等系統操作說明。"
    segments_gen, info = model.transcribe(
        wav_path,
        language="zh",
        initial_prompt=initial_prompt,
        beam_size=5,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 400},
        condition_on_previous_text=True,
    )

    segments = []
    for idx, seg in enumerate(segments_gen, start=1):
        txt = cc.convert(seg.text.strip())
        if not txt:
            continue
        segments.append({
            "序號": idx,
            "開始秒數": round(float(seg.start), 2),
            "結束秒數": round(float(seg.end), 2),
            "開始時間": fmt_mmss(seg.start),
            "結束時間": fmt_mmss(seg.end),
            "文字": txt,
        })

    elapsed = time.time() - t0
    print(f"辨識完成！共 {len(segments)} 段語音，耗時 {elapsed:.1f} 秒")

    # 輸出 JSON
    json_path = os.path.join(out_dir, "語音逐字稿_時間軸.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({
            "來源影片": os.path.basename(mp4_path),
            "使用模型": used_cfg,
            "總長度秒數": round(float(info.duration), 2),
            "語音段數": len(segments),
            "段落清單": segments,
        }, f, ensure_ascii=False, indent=2)

    # 輸出標準 SRT 字幕檔
    srt_path = os.path.join(out_dir, "標準語音字幕.srt")
    with open(srt_path, "w", encoding="utf-8-sig") as f:
        for i, seg in enumerate(segments, start=1):
            f.write(f"{i}\n")
            f.write(f"{fmt_srt_time(seg['開始秒數'])} --> {fmt_srt_time(seg['結束秒數'])}\n")
            f.write(f"{seg['文字']}\n\n")

    print("已儲存:", json_path)
    print("已儲存:", srt_path)
    for seg in segments[:12]:
        print(f"  [{seg['開始時間']} - {seg['結束時間']}] {seg['文字']}")
    if len(segments) > 12:
        print(f"  ... (其餘共 {len(segments) - 12} 段)")


if __name__ == "__main__":
    main()
