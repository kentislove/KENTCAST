# -*- coding: utf-8 -*-
"""針對兩段疑似語音模型重複幻覺之區間進行切片重辨識（關閉前文依賴）"""
import os, subprocess, sys
_SITE_NVIDIA = os.path.join(os.path.dirname(sys.executable), "Lib", "site-packages", "nvidia")
for _d in [os.path.join(_SITE_NVIDIA, "cublas", "bin"), os.path.join(_SITE_NVIDIA, "cudnn", "bin"), r"F:\STUDIO0808\_internal\torch\lib"]:
    if os.path.isdir(_d):
        os.environ["PATH"] = _d + os.pathsep + os.environ.get("PATH", "")
        if hasattr(os, "add_dll_directory"):
            try: os.add_dll_directory(_d)
            except Exception: pass

from faster_whisper import WhisperModel
from opencc import OpenCC

FFMPEG = r"F:\STUDIO0808\ffmpeg_bin\ffmpeg.exe"
WAV = r"F:\雜記\專屬單機長時間錄影小工具\recordings\20261219_234647_TEST\分析產出\抽取音軌_16k.wav"
OUT_DIR = os.path.dirname(WAV)

model = WhisperModel(r"F:\STUDIO0808\models\large-v3", device="cuda", compute_type="float16")
cc = OpenCC("s2twp")

slices = [
    ("slice_p1_project", 195.0, 222.0, "企業商務總管 專案活動資料 活動名稱 活動地點 內容 專案內容 相關文件 進度排程 專案進出貨"),
    ("slice_p2_pettycash", 384.0, 394.0, "零用金管理 新增 類別 零用金收入 零用金支出 費用科目"),
]

for name, s0, s1, prompt in slices:
    clip = os.path.join(OUT_DIR, f"{name}.wav")
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", str(s0), "-to", str(s1), "-i", WAV, clip], creationflags=subprocess.CREATE_NO_WINDOW)
    segs, _ = model.transcribe(clip, language="zh", initial_prompt=prompt, beam_size=5, condition_on_previous_text=False, vad_filter=False, no_speech_threshold=0.5, repetition_penalty=1.2)
    print(f"=== {name} ({s0}s ~ {s1}s) ===")
    for seg in segs:
        print(f"  [{s0+seg.start:.2f} - {s0+seg.end:.2f}] {cc.convert(seg.text.strip())}")
