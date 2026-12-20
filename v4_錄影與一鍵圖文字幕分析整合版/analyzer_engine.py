# -*- coding: utf-8 -*-
"""
專屬單機長時間錄影小工具（第四版）— 一鍵影片分析與圖文字幕核心引擎
功能：
1. 自動掛載本機顯卡運算加速函式庫，執行高精度繁體中文語音辨識（內建防跳針重複保護）
2. 支援「本工具錄影資料夾（含滑鼠點擊紀錄）」與「外部任意單一影片檔（自動畫面變化偵測）」雙模式
3. 同時產出「截圖_乾淨原圖」與「截圖_紅圈標註版」雙資料夾（可選開關）
4. 自動套用可編輯之台灣商用名詞校對詞庫，並依視窗、點擊區域與語音自動生成步驟標題與動作解說
5. 一次產出全套四份交付檔：互動式網頁圖文手冊、圖文文件檔、純文字字幕紀錄檔、標準校對字幕檔
6. 絕不覆蓋既有產出資料夾（若已存在既有分析結果，自動建立時間戳記新資料夾安全留存）
"""

import datetime
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

# 自動掛載本機既有的顯卡運算加速函式庫目錄（確保顯卡全速執行）
def ensure_cuda_dll_paths():
    site_nvidia = os.path.join(os.path.dirname(sys.executable), "Lib", "site-packages", "nvidia")
    extra_dirs = [
        os.path.join(site_nvidia, "cublas", "bin"),
        os.path.join(site_nvidia, "cudnn", "bin"),
        os.path.join(site_nvidia, "cuda_runtime", "bin"),
        r"F:\STUDIO0808\_internal\torch\lib",
    ]
    for d in extra_dirs:
        if os.path.isdir(d):
            if d not in os.environ.get("PATH", ""):
                os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(d)
                except Exception:
                    pass


ensure_cuda_dll_paths()

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_TERMS_PATH = os.path.join(BASE_DIR, "custom_terms.json")
MODEL_ROOT_CANDIDATES = [
    r"F:\STUDIO0808\models",
    os.path.join(BASE_DIR, "models"),
]
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msjhbd.ttc",
    r"C:\Windows\Fonts\msjh.ttc",
    r"C:\Windows\Fonts\mingliu.ttc",
]


def find_model_root():
    for path in MODEL_ROOT_CANDIDATES:
        if os.path.isdir(path):
            return path
    return MODEL_ROOT_CANDIDATES[0]


def list_available_models():
    root = find_model_root()
    ordered = [
        ("large-v3", "高精度推薦：大型三代模型（準確度最高，建議搭配顯卡）"),
        ("medium", "平衡推薦：中型模型（速度與準確度均衡）"),
        ("small", "快速輕量：小型模型（電腦無顯卡時最流暢）"),
        ("large-v2", "高精度備援：大型二代模型"),
        ("base", "極速基礎模型"),
    ]
    found = []
    for folder, label in ordered:
        full = os.path.join(root, folder)
        if os.path.isdir(full):
            found.append({"key": folder, "path": full, "label": label})
    return found


def load_custom_terms(terms_path=DEFAULT_TERMS_PATH):
    if not os.path.isfile(terms_path):
        return []
    try:
        with open(terms_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        pairs = data.get("詞庫", [])
        return [(str(a), str(b)) for a, b in pairs if isinstance(a, str) and a.strip()]
    except Exception:
        return []


def save_custom_terms(pairs, terms_path=DEFAULT_TERMS_PATH):
    payload = {
        "說明": "台灣繁體中文與商用系統專有名詞自動校對詞庫（格式：辨識誤字 -> 正確繁體用詞）",
        "詞庫": [[a, b] for a, b in pairs if a.strip()],
    }
    with open(terms_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def apply_terms(text, terms):
    if not text:
        return ""
    res = text
    for old, new in terms:
        if old:
            res = res.replace(old, new)
    return res


def load_font(size):
    for fp in FONT_CANDIDATES:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def fmt_mmss(sec):
    s = max(0.0, float(sec))
    mins = int(s // 60)
    secs = s % 60
    return f"{mins:02d}:{secs:05.2f}"


def fmt_file_ts(sec):
    s = max(0.0, float(sec))
    mins = int(s // 60)
    secs = int(s % 60)
    return f"{mins:02d}m{secs:02d}s"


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


def resolve_input_target(target_path):
    """解析使用者指定的錄影資料夾或單一影片檔，找出影片、動作紀錄檔與安全輸出目錄"""
    target_path = os.path.abspath(target_path)
    video_path = ""
    action_path = ""
    base_out_dir = ""
    default_title = ""

    if os.path.isdir(target_path):
        default_title = os.path.basename(target_path)
        for name in ["錄影檔_通用播放版.mp4", "錄影檔_原始安全版.mkv", "快測影片.mkv"]:
            cand = os.path.join(target_path, name)
            if os.path.isfile(cand) and os.path.getsize(cand) > 0:
                video_path = cand
                break
        if not video_path:
            for fn in sorted(os.listdir(target_path)):
                if fn.lower().endswith((".mp4", ".mkv", ".mov", ".webm", ".avi")):
                    cand = os.path.join(target_path, fn)
                    if os.path.getsize(cand) > 0:
                        video_path = cand
                        break
        act_cand = os.path.join(target_path, "動作與點擊時間點紀錄.json")
        if os.path.isfile(act_cand):
            action_path = act_cand
        base_out_dir = os.path.join(target_path, "分析產出")
    elif os.path.isfile(target_path):
        video_path = target_path
        stem = os.path.splitext(os.path.basename(target_path))[0]
        default_title = stem
        parent = os.path.dirname(target_path)
        act_cand = os.path.join(parent, "動作與點擊時間點紀錄.json")
        if os.path.isfile(act_cand):
            action_path = act_cand
        base_out_dir = os.path.join(parent, f"{stem}_分析產出")
    else:
        raise FileNotFoundError(f"找不到指定的影片或資料夾路徑：{target_path}")

    if not video_path:
        raise FileNotFoundError("該資料夾內找不到任何有效的影片檔案。")

    # 絕不覆蓋已經存在的分析結果：若該目錄已含檔案，改開帶時間戳記的新資料夾
    out_dir = base_out_dir
    if os.path.isdir(out_dir) and os.listdir(out_dir):
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        out_dir = f"{base_out_dir}_{ts}"

    return {
        "video_path": video_path,
        "action_path": action_path,
        "out_dir": out_dir,
        "default_title": default_title,
    }


def extract_audio_wav(ffmpeg_path, video_path, wav_path):
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    r = subprocess.run(
        [
            ffmpeg_path, "-y", "-hide_banner", "-loglevel", "error",
            "-i", video_path,
            "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
            wav_path,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=creationflags,
        timeout=300,
    )
    if r.returncode != 0 or not os.path.isfile(wav_path) or os.path.getsize(wav_path) < 100:
        return False
    return True


def run_speech_transcription(wav_path, model_key, terms, log_cb, progress_cb, cancel_event):
    """使用本機語音模型進行繁體中文語音辨識（含顯卡自動加速與防跳針機制）"""
    import ctranslate2
    from faster_whisper import WhisperModel
    from opencc import OpenCC

    model_root = find_model_root()
    cuda_cnt = 0
    try:
        cuda_cnt = ctranslate2.get_cuda_device_count()
    except Exception:
        cuda_cnt = 0

    candidates = []
    preferred_path = os.path.join(model_root, model_key)
    if cuda_cnt > 0:
        if os.path.isdir(preferred_path):
            candidates.append((preferred_path, "cuda", "float16"))
            candidates.append((preferred_path, "cuda", "int8_float16"))
        for fb in ["large-v3", "medium", "small"]:
            p = os.path.join(model_root, fb)
            if os.path.isdir(p) and fb != model_key:
                candidates.append((p, "cuda", "float16"))
    if os.path.isdir(preferred_path):
        candidates.append((preferred_path, "cpu", "int8"))
    for fb in ["medium", "small", "base"]:
        p = os.path.join(model_root, fb)
        if os.path.isdir(p) and fb != model_key:
            candidates.append((p, "cpu", "int8"))

    if not candidates:
        raise RuntimeError("找不到任何可用的本機語音辨識模型，請確認模型資料夾是否存在。")

    cc = OpenCC("s2twp")
    initial_prompt = "以下是台灣繁體中文的電腦軟體操作教學與講解，包含基本設定、客戶資料、廠商資料、產品資料、專案資料、應收帳款、應付帳款、應收沖帳、零用金管理與各式操作步驟。"

    last_err = ""
    for mpath, dev, ctype in candidates:
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("使用者已中止分析流程。")
        dev_zh = "顯示卡極速模式" if dev == "cuda" else "處理器相容模式"
        log_cb(f"正在載入語音模型「{os.path.basename(mpath)}」（{dev_zh}）...")
        try:
            model = WhisperModel(mpath, device=dev, compute_type=ctype)
            segments_gen, info = model.transcribe(
                wav_path,
                language="zh",
                initial_prompt=initial_prompt,
                beam_size=5,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 450},
                condition_on_previous_text=False,
                repetition_penalty=1.15,
                no_repeat_ngram_size=4,
            )
            total_dur = max(1.0, float(info.duration or 1.0))
            segments = []
            for idx, seg in enumerate(segments_gen, start=1):
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("使用者已中止分析流程。")
                raw_txt = cc.convert(seg.text.strip())
                if not raw_txt:
                    continue
                fixed_txt = apply_terms(raw_txt, terms)
                segments.append({
                    "序號": len(segments) + 1,
                    "開始秒數": round(float(seg.start), 2),
                    "結束秒數": round(float(seg.end), 2),
                    "開始時間": fmt_mmss(seg.start),
                    "結束時間": fmt_mmss(seg.end),
                    "文字": raw_txt,
                    "校對文字": fixed_txt,
                })
                pct = 15 + min(45, int((float(seg.end) / total_dur) * 45))
                progress_cb(pct, f"語音轉文字中（{fmt_mmss(seg.end)} / {fmt_mmss(total_dur)}，已辨識 {len(segments)} 段）...")
            used_desc = f"{os.path.basename(mpath)}（{dev_zh}）"
            return segments, float(info.duration or 0.0), used_desc
        except InterruptedError:
            raise
        except Exception as e:
            last_err = str(e)
            log_cb(f"此組加速設定無法啟動，自動嘗試下一組備援模式...")

    raise RuntimeError(f"所有本機語音模型皆無法啟動：{last_err}")


def read_frame_at(cap, sec):
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, sec) * 1000.0)
    ok, frame = cap.read()
    return frame if ok else None


def frame_diff_score(frame_a, frame_b):
    if frame_a is None or frame_b is None:
        return 100.0
    small_a = cv2.resize(frame_a, (180, 320))
    small_b = cv2.resize(frame_b, (180, 320))
    diff = cv2.absdiff(small_a, small_b)
    return float(np.mean(diff))


def merge_nearby_points(clicks, dist_thresh=30):
    merged = []
    for c in clicks:
        x, y = c["螢幕內相對座標"]
        found = None
        for m in merged:
            if math.hypot(m["x"] - x, m["y"] - y) <= dist_thresh:
                found = m
                break
        if found:
            found["count"] += 1
            found["times"].append(c["相對秒數"])
        else:
            merged.append({
                "x": int(x),
                "y": int(y),
                "kind": c.get("事件類型", "滑鼠左鍵點擊"),
                "count": 1,
                "times": [c["相對秒數"]],
            })
    return merged


def draw_annotated_image(bgr_frame, step_idx, timecode, clicks):
    rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
    base = Image.fromarray(rgb).convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    w, h = base.size
    points = merge_nearby_points(clicks)
    badge_font = load_font(20)
    tag_font = load_font(24)

    for idx, pt in enumerate(points, start=1):
        cx, cy = pt["x"], pt["y"]
        if not (0 <= cx <= w and 0 <= cy <= h):
            continue
        r_outer = 34
        r_inner = 24
        draw.ellipse(
            [cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer],
            fill=(239, 68, 68, 52),
            outline=(220, 38, 38, 170),
            width=3,
        )
        draw.ellipse(
            [cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner],
            outline=(239, 68, 68, 245),
            width=5,
        )
        draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(255, 255, 255, 240), outline=(220, 38, 38, 255), width=2)

        tag_txt = f"{idx}" if len(points) > 1 else ("×2" if pt["count"] >= 2 else "點")
        if len(points) > 1 and pt["count"] >= 2:
            tag_txt = f"{idx}×{pt['count']}"
        bx = min(w - 46, cx + 18)
        by = max(48, cy - 38)
        bw = 34 if len(tag_txt) <= 2 else 48
        draw.rounded_rectangle([bx, by, bx + bw, by + 28], radius=12, fill=(220, 38, 38, 235), outline=(255, 255, 255, 240), width=2)
        draw.text((bx + 7, by + 2), tag_txt, fill=(255, 255, 255, 255), font=badge_font)

    label = f" 步驟 {step_idx:02d} ｜ {timecode} "
    bbox = draw.textbbox((0, 0), label, font=tag_font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.rounded_rectangle([14, 14, 14 + tw + 18, 14 + th + 16], radius=10, fill=(15, 23, 42, 210), outline=(239, 68, 68, 230), width=2)
    draw.text((23, 20), label, fill=(255, 255, 255, 255), font=tag_font)

    return Image.alpha_composite(base, overlay).convert("RGB")


def describe_click_zone(x, y, w, h):
    """根據滑鼠落點比例推測畫面區域，讓全自動動作解說更自然易懂"""
    xr = x / max(1, w)
    yr = y / max(1, h)
    if yr < 0.08:
        return "視窗最上方功能選單列"
    if yr > 0.93:
        return "螢幕底部工作列"
    v_pos = "上方" if yr < 0.38 else ("中間" if yr < 0.68 else "下方")
    h_pos = "左側" if xr < 0.33 else ("中央" if xr < 0.67 else "右側")
    return f"畫面{v_pos}{h_pos}區域"


def clean_window_name(raw_title):
    if not raw_title:
        return "主操作畫面"
    # 簡化過長的視窗副標題，保留前段主名稱
    short = raw_title.split("  ")[0].strip()
    return short[:26] if short else raw_title[:26]


def auto_summarize_step(idx, step_type, win_title, clicks, speech_text, frame_w, frame_h):
    """全自動生成通順易讀的步驟標題與操作動作解說"""
    win_short = clean_window_name(win_title)

    # 標題優先擷取當下語音前 18 字作為重點摘要
    clean_sp = re.sub(r"^[，。、！？\s]+", "", speech_text or "")
    first_clause = re.split(r"[，。！？\n]", clean_sp)[0].strip() if clean_sp else ""

    if clicks:
        pts = merge_nearby_points(clicks)
        first_pt = pts[0]
        zone = describe_click_zone(first_pt["x"], first_pt["y"], frame_w, frame_h)
        has_marker = any(c.get("事件類型") == "手動重點標記" for c in clicks)
        if has_marker:
            title = f"手動重點標記：{first_clause[:16]}" if first_clause else f"手動重點標記（{win_short}）"
            action = f"於「{win_short}」手動插旗標記重要操作畫面，游標位於{zone}（座標 {first_pt['x']}, {first_pt['y']}）。"
        elif len(pts) == 1:
            act_verb = "連續雙擊" if first_pt["count"] >= 2 else first_pt["kind"]
            title = first_clause[:20] if len(first_clause) >= 4 else f"於「{win_short}」操作{zone}"
            action = f"在「{win_short}」的{zone}執行「{act_verb}」（座標 {first_pt['x']}, {first_pt['y']}），請搭配左側紅圈位置對照點擊目標。"
        else:
            title = first_clause[:20] if len(first_clause) >= 4 else f"於「{win_short}」連續操作 {len(pts)} 處"
            zones = "、".join(dict.fromkeys(describe_click_zone(p["x"], p["y"], frame_w, frame_h) for p in pts))
            action = f"在「{win_short}」依序進行 {len(pts)} 處連續點擊操作（涵蓋{zones}），截圖上已依順序標註紅圈編號 1 至 {len(pts)}。"
    else:
        if step_type == "畫面切換偵測":
            title = first_clause[:20] if len(first_clause) >= 4 else f"畫面切換與操作展示（第 {idx:02d} 幕）"
            action = f"偵測到操作畫面出現明顯變化或切換，擷取此瞬間作為關鍵步驟畫面。"
        elif step_type == "收尾畫面":
            title = first_clause[:20] if len(first_clause) >= 4 else "操作流程收尾畫面"
            action = f"保留影片結束前之最終操作結果畫面，供完整核對。"
        else:
            title = first_clause[:20] if len(first_clause) >= 4 else f"口頭講解重點畫面（{win_short}）"
            action = f"停留於「{win_short}」進行口頭重點說明與畫面展示。"

    return title, action


def extract_key_steps(video_path, action_path, speech_segs, duration, draw_red_circle, make_sheets, out_dir, log_cb, progress_cb, cancel_event):
    """結合滑鼠點擊紀錄或畫面變化偵測，擷取雙套截圖並對齊語音"""
    raw_dir = os.path.join(out_dir, "截圖_乾淨原圖")
    ann_dir = os.path.join(out_dir, "截圖_紅圈標註版")
    os.makedirs(raw_dir, exist_ok=True)
    if draw_red_circle:
        os.makedirs(ann_dir, exist_ok=True)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"無法開啟影片進行截圖：{video_path}")

    vid_fps = cap.get(cv2.CAP_PROP_FPS) or 20.0
    frame_cnt = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    if duration <= 0 and frame_cnt > 0 and vid_fps > 0:
        duration = frame_cnt / vid_fps
    frame_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1080)
    frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1920)

    raw_events = []
    if action_path and os.path.isfile(action_path):
        try:
            with open(action_path, "r", encoding="utf-8") as f:
                act_data = json.load(f)
            raw_events = [
                e for e in act_data.get("事件清單", [])
                if e.get("位於錄影螢幕內", True) and float(e.get("相對秒數", 0)) < max(0.5, duration - 0.3)
            ]
        except Exception:
            raw_events = []

    steps = []
    last_frame = None

    if raw_events:
        log_cb(f"偵測到滑鼠點擊紀錄共 {len(raw_events)} 筆，正在進行智慧合併與畫面比對...")
        for i, ev in enumerate(raw_events):
            if cancel_event and cancel_event.is_set():
                cap.release()
                raise InterruptedError("使用者已中止分析流程。")
            t = float(ev["相對秒數"])
            frame = read_frame_at(cap, max(0.0, t - 0.03))
            if frame is None:
                continue
            if not steps:
                steps.append({
                    "主要秒數": t,
                    "結束點擊秒數": t,
                    "所在視窗": ev.get("所在視窗", ""),
                    "點擊清單": [ev],
                    "畫面": frame,
                    "類型": "操作點擊",
                })
                last_frame = frame
            else:
                prev = steps[-1]
                dt = t - prev["結束點擊秒數"]
                dt_from_start = t - prev["主要秒數"]
                same_win = (ev.get("所在視窗", "") == prev["所在視窗"])
                diff = frame_diff_score(last_frame, frame)
                if same_win and dt <= 1.8 and dt_from_start <= 4.5 and diff < 3.2 and len(prev["點擊清單"]) < 4:
                    prev["點擊清單"].append(ev)
                    prev["結束點擊秒數"] = t
                else:
                    steps.append({
                        "主要秒數": t,
                        "結束點擊秒數": t,
                        "所在視窗": ev.get("所在視窗", ""),
                        "點擊清單": [ev],
                        "畫面": frame,
                        "類型": "操作點擊",
                    })
                    last_frame = frame
            if i % 10 == 0:
                progress_cb(62 + int((i / max(1, len(raw_events))) * 15), f"比對點擊畫面進度（{i + 1} / {len(raw_events)}）...")
    else:
        # 無滑鼠點擊紀錄模式（支援任意外部影片）：以每秒掃描畫面變化＋語音分段擷取
        log_cb("此影片無滑鼠點擊紀錄檔，自動改採「畫面變化偵測＋語音段落」智慧截圖模式...")
        sample_interval = 1.0 if duration <= 600 else 2.0
        t = 0.2
        while t < duration:
            if cancel_event and cancel_event.is_set():
                cap.release()
                raise InterruptedError("使用者已中止分析流程。")
            frame = read_frame_at(cap, t)
            if frame is not None:
                diff = frame_diff_score(last_frame, frame)
                if last_frame is None or diff >= 4.2 or (steps and t - steps[-1]["主要秒數"] >= 15.0):
                    steps.append({
                        "主要秒數": round(t, 2),
                        "結束點擊秒數": round(t, 2),
                        "所在視窗": "影片操作畫面",
                        "點擊清單": [],
                        "畫面": frame,
                        "類型": "畫面切換偵測",
                    })
                    last_frame = frame
            t += sample_interval
            progress_cb(62 + min(15, int((t / max(1.0, duration)) * 15)), f"掃描影片畫面變化（{fmt_mmss(t)} / {fmt_mmss(duration)}）...")

    # 若完全無事件（例如極短影片且沒點滑鼠），至少擷取中間一幀
    if not steps:
        mid_t = max(0.0, duration / 2.0)
        fr = read_frame_at(cap, mid_t)
        if fr is not None:
            steps.append({
                "主要秒數": round(mid_t, 2),
                "結束點擊秒數": round(mid_t, 2),
                "所在視窗": "影片畫面",
                "點擊清單": [],
                "畫面": fr,
                "類型": "口頭講解補充畫面",
            })

    # 補充超過 14 秒無點擊但有口語講解之長區間畫面
    extra_steps = []
    anchors = [0.0] + [s["主要秒數"] for s in steps] + [duration]
    for i in range(len(anchors) - 1):
        t_start, t_end = anchors[i], anchors[i + 1]
        if t_end - t_start >= 14.0:
            mid = (t_start + t_end) / 2.0
            has_talk = any((seg["結束秒數"] >= t_start + 1.0 and seg["開始秒數"] <= t_end - 1.0) for seg in speech_segs)
            if has_talk:
                fr = read_frame_at(cap, mid)
                if fr is not None:
                    extra_steps.append({
                        "主要秒數": round(mid, 2),
                        "結束點擊秒數": round(mid, 2),
                        "所在視窗": steps[i - 1]["所在視窗"] if i > 0 and i - 1 < len(steps) else "操作畫面",
                        "點擊清單": [],
                        "畫面": fr,
                        "類型": "口頭講解補充畫面",
                    })

    if steps and duration - steps[-1]["主要秒數"] >= 3.0:
        end_t = max(0.0, duration - 1.5)
        fr = read_frame_at(cap, end_t)
        if fr is not None and frame_diff_score(steps[-1]["畫面"], fr) >= 2.5:
            extra_steps.append({
                "主要秒數": round(end_t, 2),
                "結束點擊秒數": round(end_t, 2),
                "所在視窗": steps[-1]["所在視窗"],
                "點擊清單": [],
                "畫面": fr,
                "類型": "收尾畫面",
            })

    all_steps = sorted(steps + extra_steps, key=lambda x: x["主要秒數"])
    cap.release()

    log_cb(f"共精選出 {len(all_steps)} 個關鍵步驟，正在儲存高清原圖與紅圈標註截圖...")
    final_records = []
    annotated_paths = []

    for idx, st in enumerate(all_steps, start=1):
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("使用者已中止分析流程。")
        t0 = st["主要秒數"]
        t_next = all_steps[idx]["主要秒數"] if idx < len(all_steps) else duration
        win_start = 0.0 if idx == 1 else max(0.0, t0 - 0.4)
        win_end = duration + 1.0 if idx == len(all_steps) else max(win_start, t_next - 0.4)

        matched_speech = []
        for seg in speech_segs:
            mid_seg = (seg["開始秒數"] + seg["結束秒數"]) / 2.0
            if win_start <= mid_seg < win_end:
                matched_speech.append(seg)

        tc = fmt_mmss(t0)
        ts_tag = fmt_file_ts(t0)
        raw_name = f"步驟_{idx:03d}_{ts_tag}_原圖.jpg"
        ann_name = f"步驟_{idx:03d}_{ts_tag}_紅圈標註.jpg" if draw_red_circle else raw_name

        raw_path = os.path.join(raw_dir, raw_name)
        raw_pil = Image.fromarray(cv2.cvtColor(st["畫面"], cv2.COLOR_BGR2RGB))
        raw_pil.save(raw_path, format="JPEG", quality=88, optimize=True)

        if draw_red_circle:
            ann_path = os.path.join(ann_dir, ann_name)
            ann_pil = draw_annotated_image(st["畫面"], idx, tc, st["點擊清單"])
            ann_pil.save(ann_path, format="JPEG", quality=88, optimize=True)
            annotated_paths.append(ann_path)
        else:
            annotated_paths.append(raw_path)

        raw_sp = " ".join(s["文字"] for s in matched_speech).strip()
        fixed_sp = " ".join(s.get("校對文字") or s["文字"] for s in matched_speech).strip()
        disp_start = fmt_mmss(matched_speech[0]["開始秒數"]) if matched_speech else tc
        disp_end = fmt_mmss(matched_speech[-1]["結束秒數"]) if matched_speech else fmt_mmss(min(duration, t_next))

        st_title, st_action = auto_summarize_step(
            idx, st["類型"], st["所在視窗"], st["點擊清單"], fixed_sp, frame_w, frame_h
        )

        final_records.append({
            "步驟編號": idx,
            "步驟標題": st_title,
            "類型": st["類型"],
            "截圖秒數": round(t0, 2),
            "截圖時間點": tc,
            "區間開始": disp_start,
            "區間結束": disp_end,
            "所在視窗": st["所在視窗"],
            "點擊次數": len(st["點擊清單"]),
            "點擊座標清單": [
                {
                    "時間點": c["時間點"],
                    "事件類型": c["事件類型"],
                    "座標": c["螢幕內相對座標"],
                }
                for c in st["點擊清單"]
            ],
            "原圖檔名": raw_name,
            "標註圖檔名": ann_name,
            "語音逐字稿": raw_sp,
            "校對語音": fixed_sp,
            "語音細段": matched_speech,
            "動作說明": st_action,
        })
        progress_cb(78 + int((idx / max(1, len(all_steps))) * 14), f"正在產出截圖（{idx} / {len(all_steps)}）...")

    if make_sheets and annotated_paths:
        sheet_dir = os.path.join(out_dir, "審閱用拼圖")
        os.makedirs(sheet_dir, exist_ok=True)
        cols, rows = 3, 2
        per_sheet = cols * rows
        aspect = frame_h / max(1, frame_w)
        cell_w = 450
        cell_h = max(250, min(800, int(cell_w * aspect)))
        pad = 12
        for start in range(0, len(annotated_paths), per_sheet):
            batch = annotated_paths[start:start + per_sheet]
            canvas = Image.new("RGB", (cols * cell_w + (cols + 1) * pad, rows * cell_h + (rows + 1) * pad), (30, 41, 59))
            for i, p in enumerate(batch):
                r = i // cols
                c = i % cols
                img = Image.open(p).resize((cell_w, cell_h), Image.Resampling.LANCZOS)
                canvas.paste(img, (pad + c * (cell_w + pad), pad + r * (cell_h + pad)))
            sp = os.path.join(sheet_dir, f"審閱拼圖_{start // per_sheet + 1:02d}.jpg")
            canvas.save(sp, format="JPEG", quality=84, optimize=True)

    return final_records, len(raw_events), duration


# ---------- 四份正式成品輸出函式 ----------

def write_txt_output(data, out_path, has_red_circle):
    steps = data["步驟清單"]
    lines = [
        "========================================================================",
        f"  {data['手冊標題']}",
        "========================================================================",
        f"來源影片：{data['來源影片']}",
        f"影片總長：約 {int(data['總長度秒數']//60)} 分 {int(data['總長度秒數']%60)} 秒（{data['總長度秒數']} 秒）",
        f"精選步驟：共 {len(steps)} 個關鍵畫面步驟（原始點擊紀錄 {data['原始總點擊數']} 筆）",
        f"辨識模型：{data.get('使用模型', '無語音模式')}",
        "========================================================================\n",
    ]
    for st in steps:
        idx = st["步驟編號"]
        lines.append(f"【步驟 {idx:02d}｜{st['截圖時間點']}（語音區間 {st['區間開始']} ～ {st['區間結束']}）】{st['步驟標題']}")
        lines.append(f"  所在視窗：{st.get('所在視窗') or '主操作畫面'}")
        if has_red_circle:
            lines.append(f"  紅圈截圖：截圖_紅圈標註版\\{st['標註圖檔名']}")
        lines.append(f"  乾淨原圖：截圖_乾淨原圖\\{st['原圖檔名']}")
        lines.append(f"  操作動作：{st['動作說明']}")
        speech = st.get("校對語音") or st.get("語音逐字稿") or "（此瞬間為純操作切換畫面，無額外口語）"
        lines.append(f"  口說語音：{speech}")
        if st.get("點擊座標清單"):
            pts = "、".join(
                f"{c['時間點']} {c['事件類型']}({c['座標'][0]},{c['座標'][1]})"
                for c in st["點擊座標清單"]
            )
            lines.append(f"  點擊紀錄：{pts}")
        lines.append("-" * 72)
    with open(out_path, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(lines) + "\n")


def write_srt_output(speech_segs, out_path):
    with open(out_path, "w", encoding="utf-8-sig") as f:
        for i, seg in enumerate(speech_segs, start=1):
            txt = (seg.get("校對文字") or seg.get("文字") or "").strip()
            if not txt:
                continue
            f.write(f"{i}\n")
            f.write(f"{fmt_srt_time(seg['開始秒數'])} --> {fmt_srt_time(seg['結束秒數'])}\n")
            f.write(f"{txt}\n\n")


def write_markdown_output(data, out_path, has_red_circle):
    steps = data["步驟清單"]
    img_folder = "截圖_紅圈標註版" if has_red_circle else "截圖_乾淨原圖"
    lines = [
        f"# {data['手冊標題']}\n",
        f"- **來源影片**：`{data['來源影片']}`",
        f"- **影片總長**：約 {int(data['總長度秒數']//60)} 分 {int(data['總長度秒數']%60)} 秒",
        f"- **關鍵步驟數**：共 {len(steps)} 步（整理自 {data['原始總點擊數']} 筆滑鼠點擊與語音時間軸）\n",
        "---\n",
    ]
    for st in steps:
        idx = st["步驟編號"]
        speech = st.get("校對語音") or st.get("語音逐字稿") or "（此瞬間為純操作切換畫面，無額外口語）"
        img_file = st["標註圖檔名"] if has_red_circle else st["原圖檔名"]
        lines.append(f"## 步驟 {idx:02d}｜{st['步驟標題']}")
        lines.append(f"- **時間點**：`{st['截圖時間點']}`（區間 `{st['區間開始']}` ～ `{st['區間結束']}`）")
        lines.append(f"- **所在視窗**：{st.get('所在視窗') or '主操作畫面'}")
        lines.append(f"- **操作動作**：{st['動作說明']}")
        lines.append(f"- **你說的話**：> {speech}\n")
        lines.append(f"![步驟 {idx:02d}]({img_folder}/{img_file})\n")
        if has_red_circle:
            lines.append(f"<sub>乾淨原圖備份：`截圖_乾淨原圖/{st['原圖檔名']}`</sub>\n")
        lines.append("---\n")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def write_html_output(data, out_path, has_red_circle):
    steps = data["步驟清單"]
    title_text = html.escape(data["手冊標題"])
    dur_min = int(data["總長度秒數"] // 60)
    dur_sec = int(data["總長度秒數"] % 60)

    cards_html = []
    toc_html = []

    for st in steps:
        idx = st["步驟編號"]
        st_title = html.escape(st["步驟標題"])
        tc = html.escape(st["截圖時間點"])
        rng = html.escape(f"{st['區間開始']} ～ {st['區間結束']}")
        win = html.escape(st.get("所在視窗") or "主操作畫面")
        action = html.escape(st["動作說明"])
        speech = html.escape(st.get("校對語音") or st.get("語音逐字稿") or "（此瞬間為純操作切換畫面，無額外口語）")
        raw_rel = f"截圖_乾淨原圖/{st['原圖檔名']}"
        ann_rel = f"截圖_紅圈標註版/{st['標註圖檔名']}" if has_red_circle else raw_rel

        sub_lines = [
            f'<li><span class="seg-time">{html.escape(seg["開始時間"])} - {html.escape(seg["結束時間"])}</span> {html.escape(seg.get("校對文字") or seg.get("文字", ""))}</li>'
            for seg in st.get("語音細段", [])
        ]
        sub_html = f'<ul class="seg-list">{"".join(sub_lines)}</ul>' if sub_lines else ""

        clicks_html = ""
        if st.get("點擊座標清單"):
            c_items = [
                f'<span class="click-chip">{html.escape(c["時間點"])} {html.escape(c["事件類型"])} ({c["座標"][0]}, {c["座標"][1]})</span>'
                for c in st["點擊座標清單"]
            ]
            clicks_html = f'<div class="clicks-row"><span class="lbl">滑鼠點擊紀錄：</span>{"".join(c_items)}</div>'

        toggle_btn = '<button class="mini-toggle" type="button" onclick="toggleSingleImg(this)">切換原圖</button>' if has_red_circle else ""
        search_blob = html.escape(f"步驟 {idx:02d} {st['步驟標題']} {st.get('所在視窗','')} {st['動作說明']} {st.get('校對語音') or st.get('語音逐字稿','')} {tc}")

        toc_html.append(f'<a class="toc-item" href="#step-{idx:03d}"><span class="toc-no">{idx:02d}</span><span class="toc-time">{tc}</span><span class="toc-txt">{st_title}</span></a>')
        cards_html.append(f'''
        <article class="step-card" id="step-{idx:03d}" data-search="{search_blob}">
          <div class="step-media">
            <div class="media-bar">
              <span class="step-badge">步驟 {idx:02d}</span>
              <span class="time-pill">{tc}</span>
              {toggle_btn}
            </div>
            <img class="step-img" src="{html.escape(ann_rel)}" data-ann="{html.escape(ann_rel)}" data-raw="{html.escape(raw_rel)}" data-mode="ann" alt="步驟 {idx:02d}" loading="lazy" onclick="openModal(this.src, '步驟 {idx:02d}｜{st_title}（{tc}）')" />
            <div class="img-hint">點一下圖片可放大檢視細節</div>
          </div>
          <div class="step-body">
            <h2 class="step-title">{st_title}</h2>
            <div class="meta-line">
              <span><strong>時間區間：</strong>{rng}</span>
              <span><strong>所在視窗：</strong>{win}</span>
            </div>
            <div class="box action-box">
              <div class="box-title">操作動作解說</div>
              <div class="box-content">{action}</div>
            </div>
            <div class="box speech-box">
              <div class="box-title">你當下說的話（字幕逐字稿）</div>
              <div class="box-content speech-main">{speech}</div>
              {sub_html}
            </div>
            {clicks_html}
          </div>
        </article>
        ''')

    global_btn_html = '<button id="globalModeBtn" class="btn btn-red" type="button" onclick="toggleAllMode()">全頁切換：改看乾淨原圖</button>' if has_red_circle else ""

    doc = f'''<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_text}</title>
<style>
  :root {{ --bg:#f1f5f9; --card:#ffffff; --ink:#0f172a; --muted:#475569; --line:#e2e8f0; --red:#dc2626; --blue:#1d4ed8; --green:#047857; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family:"Microsoft JhengHei UI","Microsoft JhengHei",sans-serif; background:var(--bg); color:var(--ink); line-height:1.65; }}
  header {{ position:sticky; top:0; z-index:30; background:#0f172a; color:#fff; padding:14px 22px; box-shadow:0 2px 10px rgba(15,23,42,.2); }}
  .head-wrap {{ max-width:1360px; margin:0 auto; display:flex; flex-wrap:wrap; align-items:center; gap:12px; justify-content:space-between; }}
  h1 {{ margin:0; font-size:20px; }}
  .head-sub {{ font-size:13px; color:#cbd5e1; margin-top:2px; }}
  .toolbar {{ display:flex; flex-wrap:wrap; gap:8px; align-items:center; }}
  .search-input {{ padding:7px 12px; border-radius:8px; border:1px solid #334155; background:#1e293b; color:#fff; min-width:240px; font-size:14px; }}
  .btn {{ padding:7px 13px; border-radius:8px; border:none; cursor:pointer; font-weight:700; font-size:13px; font-family:inherit; }}
  .btn-red {{ background:#ef4444; color:#fff; }}
  .btn-slate {{ background:#334155; color:#f8fafc; }}
  .layout {{ max-width:1360px; margin:18px auto 48px; padding:0 16px; display:grid; grid-template-columns:280px 1fr; gap:18px; align-items:start; }}
  aside {{ position:sticky; top:86px; max-height:calc(100vh - 104px); overflow-y:auto; background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px; }}
  .toc-title {{ font-weight:700; font-size:14px; color:var(--blue); margin-bottom:8px; padding-bottom:6px; border-bottom:1px solid var(--line); }}
  .toc-item {{ display:flex; align-items:baseline; gap:6px; padding:5px 6px; border-radius:6px; text-decoration:none; color:var(--ink); font-size:13px; }}
  .toc-item:hover {{ background:#eff6ff; color:var(--blue); }}
  .toc-no {{ background:#e2e8f0; color:#1e293b; border-radius:4px; padding:0 5px; font-weight:700; font-size:11px; flex-shrink:0; }}
  .toc-time {{ color:#64748b; font-size:11px; flex-shrink:0; }}
  .toc-txt {{ overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
  main {{ display:flex; flex-direction:column; gap:18px; }}
  .step-card {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:16px; display:grid; grid-template-columns:320px 1fr; gap:18px; box-shadow:0 1px 4px rgba(15,23,42,.05); }}
  .step-media {{ display:flex; flex-direction:column; gap:8px; }}
  .media-bar {{ display:flex; align-items:center; gap:6px; }}
  .step-badge {{ background:var(--red); color:#fff; font-weight:700; font-size:12px; padding:3px 9px; border-radius:999px; }}
  .time-pill {{ background:#e2e8f0; color:#0f172a; font-weight:700; font-size:12px; padding:3px 9px; border-radius:999px; }}
  .mini-toggle {{ margin-left:auto; border:1px solid #cbd5e1; background:#f8fafc; color:#334155; border-radius:6px; padding:2px 8px; font-size:12px; cursor:pointer; font-family:inherit; }}
  .step-img {{ width:100%; border-radius:10px; border:1px solid #cbd5e1; cursor:zoom-in; display:block; background:#0f172a; }}
  .img-hint {{ text-align:center; font-size:12px; color:#64748b; }}
  .step-title {{ margin:0 0 8px; font-size:19px; color:#0f172a; }}
  .meta-line {{ display:flex; flex-wrap:wrap; gap:14px; font-size:13px; color:var(--muted); margin-bottom:12px; }}
  .box {{ border-radius:10px; padding:12px 14px; margin-bottom:12px; }}
  .action-box {{ background:#eff6ff; border-left:4px solid var(--blue); }}
  .speech-box {{ background:#ecfdf5; border-left:4px solid var(--green); }}
  .box-title {{ font-size:12px; font-weight:700; margin-bottom:4px; color:#334155; }}
  .box-content {{ font-size:15px; }}
  .speech-main {{ font-size:15px; color:#064e3b; }}
  .seg-list {{ margin:8px 0 0; padding-left:18px; font-size:13px; color:#334155; }}
  .seg-time {{ color:#047857; font-weight:700; margin-right:4px; }}
  .clicks-row {{ display:flex; flex-wrap:wrap; gap:6px; align-items:center; font-size:12px; color:#64748b; }}
  .click-chip {{ background:#fef2f2; color:#b91c1c; border:1px solid #fecaca; border-radius:6px; padding:2px 7px; }}
  .modal {{ display:none; position:fixed; inset:0; z-index:100; background:rgba(15,23,42,.88); padding:20px; align-items:center; justify-content:center; flex-direction:column; gap:10px; }}
  .modal.open {{ display:flex; }}
  .modal img {{ max-height:88vh; max-width:94vw; border-radius:8px; box-shadow:0 8px 30px rgba(0,0,0,.5); }}
  .modal-cap {{ color:#fff; font-size:15px; font-weight:700; }}
  @media (max-width:980px) {{ .layout {{ grid-template-columns:1fr; }} aside {{ position:static; max-height:260px; }} .step-card {{ grid-template-columns:1fr; }} }}
  @media print {{ header,aside,.mini-toggle,.img-hint {{ display:none !important; }} .layout {{ grid-template-columns:1fr; margin:0; }} .step-card {{ break-inside:avoid; box-shadow:none; }} }}
</style>
</head>
<body>
<header>
  <div class="head-wrap">
    <div>
      <h1>{title_text}</h1>
      <div class="head-sub">來源影片：{html.escape(data['來源影片'])} ｜ 全長 {dur_min} 分 {dur_sec} 秒 ｜ 共 {len(steps)} 個關鍵步驟（原始點擊 {data['原始總點擊數']} 筆）</div>
    </div>
    <div class="toolbar">
      <input id="searchBox" class="search-input" type="text" placeholder="輸入關鍵字篩選步驟或語音..." oninput="filterSteps()" />
      {global_btn_html}
      <button class="btn btn-slate" type="button" onclick="window.print()">列印／另存文件</button>
    </div>
  </div>
</header>
<div class="layout">
  <aside>
    <div class="toc-title">步驟快速目錄（共 {len(steps)} 步）</div>
    {"".join(toc_html)}
  </aside>
  <main id="stepList">{"".join(cards_html)}</main>
</div>
<div class="modal" id="imgModal" onclick="closeModal()">
  <div class="modal-cap" id="modalCap"></div>
  <img id="modalImg" src="" alt="放大預覽" />
</div>
<script>
let globalMode = 'ann';
function toggleAllMode() {{
  globalMode = (globalMode === 'ann') ? 'raw' : 'ann';
  document.querySelectorAll('.step-img').forEach(img => {{
    img.dataset.mode = globalMode;
    img.src = (globalMode === 'ann') ? img.dataset.ann : img.dataset.raw;
    const btn = img.closest('.step-media').querySelector('.mini-toggle');
    if (btn) btn.textContent = (globalMode === 'ann') ? '切換原圖' : '切換紅圈';
  }});
  const g = document.getElementById('globalModeBtn');
  if (g) g.textContent = (globalMode === 'ann') ? '全頁切換：改看乾淨原圖' : '全頁切換：改看紅圈標註';
}}
function toggleSingleImg(btn) {{
  const img = btn.closest('.step-media').querySelector('.step-img');
  const next = (img.dataset.mode === 'ann') ? 'raw' : 'ann';
  img.dataset.mode = next;
  img.src = (next === 'ann') ? img.dataset.ann : img.dataset.raw;
  btn.textContent = (next === 'ann') ? '切換原圖' : '切換紅圈';
}}
function filterSteps() {{
  const q = document.getElementById('searchBox').value.trim().toLowerCase();
  document.querySelectorAll('.step-card').forEach(card => {{
    const txt = (card.dataset.search || '').toLowerCase();
    card.style.display = (!q || txt.includes(q)) ? '' : 'none';
  }});
}}
function openModal(src, cap) {{
  document.getElementById('modalImg').src = src;
  document.getElementById('modalCap').textContent = cap;
  document.getElementById('imgModal').classList.add('open');
}}
function closeModal() {{ document.getElementById('imgModal').classList.remove('open'); }}
document.addEventListener('keydown', e => {{ if (e.key === 'Escape') closeModal(); }});
</script>
</body>
</html>
'''
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(doc)


def run_full_analysis(
    ffmpeg_path,
    target_path,
    manual_title="",
    model_key="large-v3",
    enable_speech=True,
    draw_red_circle=True,
    make_sheets=True,
    terms_path=DEFAULT_TERMS_PATH,
    log_cb=None,
    progress_cb=None,
    cancel_event=None,
):
    """一鍵執行完整影片分析流水線並回傳所有產出檔案路徑"""
    log_cb = log_cb or (lambda msg: None)
    progress_cb = progress_cb or (lambda pct, msg: None)

    t_start = time.time()
    progress_cb(3, "正在檢查影片與動作紀錄檔案...")
    info = resolve_input_target(target_path)
    video_path = info["video_path"]
    action_path = info["action_path"]
    out_dir = info["out_dir"]
    title = manual_title.strip() or f"{info['default_title']} — 操作動作與語音圖文手冊"

    os.makedirs(out_dir, exist_ok=True)
    log_cb(f"來源影片：{video_path}")
    log_cb(f"動作紀錄：{'已找到滑鼠點擊紀錄檔（將精準標註紅圈）' if action_path else '無點擊紀錄檔（自動切換畫面變化偵測模式）'}")
    log_cb(f"輸出資料夾：{out_dir}")

    terms = load_custom_terms(terms_path)
    log_cb(f"已載入台灣商用名詞自動校對詞庫（共 {len(terms)} 組詞彙）。")

    speech_segs = []
    duration = 0.0
    used_model = "未啟用語音辨識"

    if enable_speech:
        progress_cb(8, "正在從影片抽取純淨音軌...")
        wav_path = os.path.join(out_dir, "抽取音軌_16k.wav")
        has_audio = extract_audio_wav(ffmpeg_path, video_path, wav_path)
        if has_audio:
            log_cb("音軌抽取完成，準備啟動本機語音辨識...")
            progress_cb(14, "正在載入語音模型...")
            speech_segs, duration, used_model = run_speech_transcription(
                wav_path, model_key, terms, log_cb, progress_cb, cancel_event
            )
            log_cb(f"語音辨識完成！使用「{used_model}」，共辨識出 {len(speech_segs)} 段繁體中文語音。")
            with open(os.path.join(out_dir, "語音逐字稿_時間軸.json"), "w", encoding="utf-8") as f:
                json.dump({
                    "來源影片": os.path.basename(video_path),
                    "使用模型": used_model,
                    "總長度秒數": round(duration, 2),
                    "語音段數": len(speech_segs),
                    "段落清單": speech_segs,
                }, f, ensure_ascii=False, indent=2)
        else:
            log_cb("此影片無聲音軌或為純畫面錄影，自動略過語音轉文字步驟。")

    if cancel_event and cancel_event.is_set():
        raise InterruptedError("使用者已中止分析流程。")

    progress_cb(60, "正在進行關鍵截圖、紅圈標註與語音對齊...")
    steps, raw_click_cnt, duration = extract_key_steps(
        video_path=video_path,
        action_path=action_path,
        speech_segs=speech_segs,
        duration=duration,
        draw_red_circle=draw_red_circle,
        make_sheets=make_sheets,
        out_dir=out_dir,
        log_cb=log_cb,
        progress_cb=progress_cb,
        cancel_event=cancel_event,
    )

    progress_cb(94, "正在組裝純文字字幕、標準字幕與互動式圖文操作手冊...")
    payload = {
        "手冊標題": title,
        "建立時間": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "來源影片": os.path.basename(video_path),
        "使用模型": used_model,
        "總長度秒數": round(duration, 2),
        "原始總點擊數": raw_click_cnt,
        "精選步驟總數": len(steps),
        "含紅圈標註": draw_red_circle,
        "步驟清單": steps,
    }

    json_out = os.path.join(out_dir, "步驟與語音_自動分析結果.json")
    txt_out = os.path.join(out_dir, "操作與語音完整紀錄_純文字版.txt")
    srt_out = os.path.join(out_dir, "標準語音字幕_校對版.srt")
    md_out = os.path.join(out_dir, "圖文對照操作手冊.md")
    html_out = os.path.join(out_dir, "圖文對照操作手冊_網頁閱讀版.html")

    with open(json_out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    write_txt_output(payload, txt_out, draw_red_circle)
    write_srt_output(speech_segs, srt_out)
    write_markdown_output(payload, md_out, draw_red_circle)
    write_html_output(payload, html_out, draw_red_circle)

    elapsed = time.time() - t_start
    log_cb(f"全部分析產出已完成！共耗時 {elapsed:.1f} 秒，整理出 {len(steps)} 個關鍵步驟。")
    progress_cb(100, f"全部完成！共產出 {len(steps)} 個關鍵步驟與全套圖文字幕文件。")

    return {
        "out_dir": out_dir,
        "html_path": html_out,
        "md_path": md_out,
        "txt_path": txt_out,
        "srt_path": srt_out,
        "json_path": json_out,
        "steps_count": len(steps),
        "speech_count": len(speech_segs),
        "elapsed": round(elapsed, 1),
    }
