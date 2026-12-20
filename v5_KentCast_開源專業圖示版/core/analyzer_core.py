# -*- coding: utf-8 -*-
"""
KentCast 一鍵分析與官網品牌視覺圖文字幕核心引擎
色彩系統完全對齊品牌官網：
- 深海藍漸層：#0b2540 -> #0e4a5c -> #0f6e6a
- 亮藍綠強調色：#2bc4b0（配深墨綠字 #04342c）
- 柔白紙底：#f6f7f5 / 淡藍綠區塊：#e3f1ee / 卡片白：#ffffff / 格線：#d3dee1
- 墨色文字：#1e2b33 / 次要字：#52636b / 印章朱紅點擊紅圈：#c0392b
"""

import datetime
import html
import json
import math
import os
import re
import subprocess
import sys
import time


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

from . import vision_refiner

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msjhbd.ttc",
    r"C:\Windows\Fonts\msjh.ttc",
    r"C:\Windows\Fonts\mingliu.ttc",
]


def list_local_models(models_dir, lang="zh-TW"):
    ordered = [
        ("large-v3", "大型三代 (large-v3)｜獨顯推薦・最準" if lang != "en" else "large-v3 · GPU Recommended"),
        ("medium", "中型 (medium)｜長片均衡・快速" if lang != "en" else "medium · Balanced & Fast"),
        ("small", "小型 (small)｜筆電無獨顯推薦" if lang != "en" else "small · CPU Laptop Friendly"),
        ("large-v2", "大型二代 (large-v2)｜高精度備援" if lang != "en" else "large-v2 · High-Accuracy Fallback"),
        ("base", "基礎 (base)｜極速輕量測試" if lang != "en" else "base · Ultra-Fast Test"),
    ]
    found = []
    if models_dir and os.path.isdir(models_dir):
        for folder, label in ordered:
            full = os.path.join(models_dir, folder)
            if os.path.isdir(full):
                found.append({"key": folder, "path": full, "label": label})
    return found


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
    return f"{int(s // 60):02d}:{s % 60:05.2f}"


def fmt_file_ts(sec):
    s = max(0.0, float(sec))
    return f"{int(s // 60):02d}m{int(s % 60):02d}s"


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
        base_out_dir = os.path.join(target_path, "KentCast_產出")
    elif os.path.isfile(target_path):
        video_path = target_path
        stem = os.path.splitext(os.path.basename(target_path))[0]
        default_title = stem
        parent = os.path.dirname(target_path)
        act_cand = os.path.join(parent, "動作與點擊時間點紀錄.json")
        if os.path.isfile(act_cand):
            action_path = act_cand
        base_out_dir = os.path.join(parent, f"{stem}_KentCast產出")
    else:
        raise FileNotFoundError(f"找不到指定路徑：{target_path}")

    if not video_path:
        raise FileNotFoundError("資料夾內找不到有效的影片檔。")

    out_dir = base_out_dir
    if os.path.isdir(out_dir) and os.listdir(out_dir):
        out_dir = f"{base_out_dir}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"

    return {
        "video_path": video_path,
        "action_path": action_path,
        "out_dir": out_dir,
        "default_title": default_title,
    }


def extract_audio_wav(ffmpeg_path, video_path, wav_path):
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    r = subprocess.run(
        [ffmpeg_path, "-y", "-hide_banner", "-loglevel", "error", "-i", video_path, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav_path],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=creationflags, timeout=300,
    )
    return r.returncode == 0 and os.path.isfile(wav_path) and os.path.getsize(wav_path) > 100


def run_speech_transcription(wav_path, models_dir, model_key, terms, log_cb, progress_cb, cancel_event):
    import ctranslate2
    from faster_whisper import WhisperModel
    from opencc import OpenCC

    if not models_dir or not os.path.isdir(models_dir):
        raise RuntimeError("找不到本機語音模型資料夾！請至「設定」頁手動指定您的離線模型資料夾（詳見 docs/MODELS_SETUP.md）。")

    cuda_cnt = 0
    try:
        cuda_cnt = ctranslate2.get_cuda_device_count()
    except Exception:
        cuda_cnt = 0

    candidates = []
    preferred = os.path.join(models_dir, model_key)
    if cuda_cnt > 0:
        if os.path.isdir(preferred):
            candidates.append((preferred, "cuda", "float16"))
            candidates.append((preferred, "cuda", "int8_float16"))
        for fb in ["large-v3", "medium", "small"]:
            p = os.path.join(models_dir, fb)
            if os.path.isdir(p) and fb != model_key:
                candidates.append((p, "cuda", "float16"))
    if os.path.isdir(preferred):
        candidates.append((preferred, "cpu", "int8"))
    for fb in ["medium", "small", "base"]:
        p = os.path.join(models_dir, fb)
        if os.path.isdir(p) and fb != model_key:
            candidates.append((p, "cpu", "int8"))

    if not candidates:
        raise RuntimeError("指定的模型資料夾內找不到任何模型子目錄，請先放入離線語音模型。")

    cc = OpenCC("s2twp")
    prompt = "以下是台灣繁體中文的電腦軟體操作教學與講解，包含系統設定、基本資料、報表查詢與步驟操作。"

    last_err = ""
    for mpath, dev, ctype in candidates:
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("使用者已中止分析流程。")
        dev_zh = "顯示卡加速" if dev == "cuda" else "處理器模式"
        log_cb(f"載入本機語音模型「{os.path.basename(mpath)}」（{dev_zh}）...")
        try:
            model = WhisperModel(mpath, device=dev, compute_type=ctype)
            segs_gen, info = model.transcribe(
                wav_path,
                language="zh",
                initial_prompt=prompt,
                beam_size=5,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 450},
                condition_on_previous_text=False,
                repetition_penalty=1.15,
                no_repeat_ngram_size=4,
            )
            total_dur = max(1.0, float(info.duration or 1.0))
            segments = []
            for seg in segs_gen:
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("使用者已中止分析流程。")
                raw_txt = cc.convert(seg.text.strip())
                if not raw_txt:
                    continue
                segments.append({
                    "序號": len(segments) + 1,
                    "開始秒數": round(float(seg.start), 2),
                    "結束秒數": round(float(seg.end), 2),
                    "開始時間": fmt_mmss(seg.start),
                    "結束時間": fmt_mmss(seg.end),
                    "文字": raw_txt,
                    "校對文字": apply_terms(raw_txt, terms),
                })
                pct = 14 + min(42, int((float(seg.end) / total_dur) * 42))
                progress_cb(pct, f"語音轉文字中（{fmt_mmss(seg.end)} / {fmt_mmss(total_dur)}）...")
            return segments, float(info.duration or 0.0), f"{os.path.basename(mpath)}（{dev_zh}）"
        except InterruptedError:
            raise
        except Exception as e:
            last_err = str(e)
            log_cb("此加速模式無法啟動，切換備援模式...")

    raise RuntimeError(f"無法啟動本機語音模型：{last_err}")


def read_frame_at(cap, sec):
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, sec) * 1000.0)
    ok, frame = cap.read()
    return frame if ok else None


def frame_diff_score(frame_a, frame_b):
    if frame_a is None or frame_b is None:
        return 100.0
    return float(np.mean(cv2.absdiff(cv2.resize(frame_a, (180, 320)), cv2.resize(frame_b, (180, 320)))))


def merge_nearby_points(clicks, dist_thresh=30):
    merged = []
    for c in clicks:
        x, y = c["螢幕內相對座標"]
        found = next((m for m in merged if math.hypot(m["x"] - x, m["y"] - y) <= dist_thresh), None)
        if found:
            found["count"] += 1
        else:
            merged.append({"x": int(x), "y": int(y), "kind": c.get("事件類型", "滑鼠左鍵點擊"), "count": 1})
    return merged


def draw_annotated_image(bgr_frame, step_idx, timecode, clicks):
    """採用官網印章朱紅 #c0392b 畫紅圈、深海藍 #0b2540 與亮藍綠 #2bc4b0 畫步驟膠囊"""
    rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
    base = Image.fromarray(rgb).convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    w, h = base.size
    points = merge_nearby_points(clicks)
    badge_font = load_font(20)
    tag_font = load_font(23)

    for idx, pt in enumerate(points, start=1):
        cx, cy = pt["x"], pt["y"]
        if not (0 <= cx <= w and 0 <= cy <= h):
            continue
        # 官網印章朱紅 (#c0392b = 192, 57, 43)
        draw.ellipse([cx - 34, cy - 34, cx + 34, cy + 34], fill=(192, 57, 43, 52), outline=(192, 57, 43, 180), width=3)
        draw.ellipse([cx - 24, cy - 24, cx + 24, cy + 24], outline=(192, 57, 43, 248), width=5)
        draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(255, 255, 255, 245), outline=(192, 57, 43, 255), width=2)

        tag_txt = f"{idx}" if len(points) > 1 else ("×2" if pt["count"] >= 2 else "點")
        if len(points) > 1 and pt["count"] >= 2:
            tag_txt = f"{idx}×{pt['count']}"
        bx = min(w - 48, cx + 18)
        by = max(50, cy - 38)
        bw = 34 if len(tag_txt) <= 2 else 48
        draw.rounded_rectangle([bx, by, bx + bw, by + 28], radius=12, fill=(192, 57, 43, 240), outline=(255, 255, 255, 240), width=2)
        draw.text((bx + 7, by + 2), tag_txt, fill=(255, 255, 255, 255), font=badge_font)

    label = f" 步驟 {step_idx:02d} ｜ {timecode} "
    bbox = draw.textbbox((0, 0), label, font=tag_font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.rounded_rectangle([14, 14, 14 + tw + 18, 14 + th + 16], radius=10, fill=(11, 37, 64, 224), outline=(43, 196, 176, 240), width=2)
    draw.text((23, 20), label, fill=(255, 255, 255, 255), font=tag_font)

    return Image.alpha_composite(base, overlay).convert("RGB")


def describe_click_zone(x, y, w, h):
    xr, yr = x / max(1, w), y / max(1, h)
    if yr < 0.08:
        return "視窗上方功能選單列"
    if yr > 0.93:
        return "螢幕底部工作列"
    v_pos = "上方" if yr < 0.38 else ("中間" if yr < 0.68 else "下方")
    h_pos = "左側" if xr < 0.33 else ("中央" if xr < 0.67 else "右側")
    return f"畫面{v_pos}{h_pos}區域"


def clean_window_name(raw_title):
    if not raw_title:
        return "主操作畫面"
    return (raw_title.split("  ")[0].strip() or raw_title)[:26]


def auto_summarize_step(idx, step_type, win_title, clicks, speech_text, frame_w, frame_h):
    win_short = clean_window_name(win_title)
    clean_sp = re.sub(r"^[，。、！？\s]+", "", speech_text or "")
    first_clause = re.split(r"[，。！？\n]", clean_sp)[0].strip() if clean_sp else ""

    if clicks:
        pts = merge_nearby_points(clicks)
        fp = pts[0]
        zone = describe_click_zone(fp["x"], fp["y"], frame_w, frame_h)
        if any(c.get("事件類型") == "手動重點標記" for c in clicks):
            return (f"重點標記：{first_clause[:16]}" if first_clause else f"手動重點標記（{win_short}）",
                    f"於「{win_short}」手動插旗標記重要操作畫面（{zone}，座標 {fp['x']}, {fp['y']}）。")
        if len(pts) == 1:
            verb = "連續雙擊" if fp["count"] >= 2 else fp["kind"]
            return (first_clause[:20] if len(first_clause) >= 4 else f"於「{win_short}」操作{zone}",
                    f"在「{win_short}」的{zone}執行「{verb}」（座標 {fp['x']}, {fp['y']}），可對照左側朱紅圓圈位置。")
        zones = "、".join(dict.fromkeys(describe_click_zone(p["x"], p["y"], frame_w, frame_h) for p in pts))
        return (first_clause[:20] if len(first_clause) >= 4 else f"於「{win_short}」連續操作 {len(pts)} 處",
                f"在「{win_short}」依序點擊 {len(pts)} 處（涵蓋{zones}），截圖上已依序標註紅圈 1 至 {len(pts)}。")

    if step_type == "畫面切換偵測":
        return (first_clause[:20] if len(first_clause) >= 4 else f"畫面切換展示（第 {idx:02d} 幕）",
                "偵測到操作畫面明顯切換，自動擷取此瞬間作為關鍵步驟畫面。")
    if step_type == "收尾畫面":
        return (first_clause[:20] if len(first_clause) >= 4 else "操作流程收尾畫面",
                "保留影片結束前的最終操作畫面供完整核對。")
    return (first_clause[:20] if len(first_clause) >= 4 else f"重點口說說明（{win_short}）",
            f"停留於「{win_short}」進行口語講解與畫面展示。")


def extract_key_steps(video_path, action_path, speech_segs, duration, draw_red, make_sheets, out_dir, log_cb, progress_cb, cancel_event):
    raw_dir = os.path.join(out_dir, "截圖_乾淨原圖")
    ann_dir = os.path.join(out_dir, "截圖_紅圈標註版")
    os.makedirs(raw_dir, exist_ok=True)
    if draw_red:
        os.makedirs(ann_dir, exist_ok=True)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"無法開啟影片檔：{video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 20.0
    fcnt = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    if duration <= 0 and fcnt > 0 and fps > 0:
        duration = fcnt / fps
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1080)
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1920)

    raw_events = []
    if action_path and os.path.isfile(action_path):
        try:
            with open(action_path, "r", encoding="utf-8") as f:
                raw_events = [
                    e for e in json.load(f).get("事件清單", [])
                    if e.get("位於錄影螢幕內", True) and float(e.get("相對秒數", 0)) < max(0.5, duration - 0.3)
                ]
        except Exception:
            raw_events = []

    steps = []
    last_frame = None
    if raw_events:
        log_cb(f"偵測到 {len(raw_events)} 筆滑鼠點擊軌跡，正在智慧合併關鍵步驟...")
        for i, ev in enumerate(raw_events):
            if cancel_event and cancel_event.is_set():
                cap.release()
                raise InterruptedError("使用者已中止。")
            t = float(ev["相對秒數"])
            frame = read_frame_at(cap, max(0.0, t - 0.03))
            if frame is None:
                continue
            if not steps:
                steps.append({"主要秒數": t, "結束點擊秒數": t, "所在視窗": ev.get("所在視窗", ""), "點擊清單": [ev], "畫面": frame, "類型": "操作點擊"})
                last_frame = frame
            else:
                prev = steps[-1]
                if (ev.get("所在視窗", "") == prev["所在視窗"]
                        and (t - prev["結束點擊秒數"]) <= 1.8
                        and (t - prev["主要秒數"]) <= 4.5
                        and frame_diff_score(last_frame, frame) < 3.2
                        and len(prev["點擊清單"]) < 4):
                    prev["點擊清單"].append(ev)
                    prev["結束點擊秒數"] = t
                else:
                    steps.append({"主要秒數": t, "結束點擊秒數": t, "所在視窗": ev.get("所在視窗", ""), "點擊清單": [ev], "畫面": frame, "類型": "操作點擊"})
                    last_frame = frame
            if i % 10 == 0:
                progress_cb(58 + int((i / max(1, len(raw_events))) * 14), f"比對點擊畫面（{i + 1}/{len(raw_events)}）...")
    else:
        log_cb("改採「畫面變化偵測＋語音段落」自動截圖模式...")
        step_sec = 1.0 if duration <= 600 else 2.0
        t = 0.2
        while t < duration:
            if cancel_event and cancel_event.is_set():
                cap.release()
                raise InterruptedError("使用者已中止。")
            fr = read_frame_at(cap, t)
            if fr is not None and (last_frame is None or frame_diff_score(last_frame, fr) >= 4.2 or (steps and t - steps[-1]["主要秒數"] >= 15.0)):
                steps.append({"主要秒數": round(t, 2), "結束點擊秒數": round(t, 2), "所在視窗": "操作畫面", "點擊清單": [], "畫面": fr, "類型": "畫面切換偵測"})
                last_frame = fr
            t += step_sec

    if not steps:
        fr = read_frame_at(cap, max(0.0, duration / 2.0))
        if fr is not None:
            steps.append({"主要秒數": round(duration / 2.0, 2), "結束點擊秒數": round(duration / 2.0, 2), "所在視窗": "影片畫面", "點擊清單": [], "畫面": fr, "類型": "口頭講解補充畫面"})

    extra = []
    anchors = [0.0] + [s["主要秒數"] for s in steps] + [duration]
    for i in range(len(anchors) - 1):
        a, b = anchors[i], anchors[i + 1]
        if b - a >= 14.0 and any((seg["結束秒數"] >= a + 1.0 and seg["開始秒數"] <= b - 1.0) for seg in speech_segs):
            fr = read_frame_at(cap, (a + b) / 2.0)
            if fr is not None:
                extra.append({"主要秒數": round((a + b) / 2.0, 2), "結束點擊秒數": round((a + b) / 2.0, 2), "所在視窗": steps[max(0, i - 1)]["所在視窗"], "點擊清單": [], "畫面": fr, "類型": "口頭講解補充畫面"})

    all_steps = sorted(steps + extra, key=lambda x: x["主要秒數"])
    cap.release()

    records = []
    ann_paths = []
    for idx, st in enumerate(all_steps, start=1):
        t0 = st["主要秒數"]
        t_next = all_steps[idx]["主要秒數"] if idx < len(all_steps) else duration
        win_s = 0.0 if idx == 1 else max(0.0, t0 - 0.4)
        win_e = duration + 1.0 if idx == len(all_steps) else max(win_s, t_next - 0.4)
        matched = [seg for seg in speech_segs if win_s <= (seg["開始秒數"] + seg["結束秒數"]) / 2.0 < win_e]

        tc, tag = fmt_mmss(t0), fmt_file_ts(t0)
        raw_name = f"步驟_{idx:03d}_{tag}_原圖.jpg"
        ann_name = f"步驟_{idx:03d}_{tag}_紅圈標註.jpg" if draw_red else raw_name
        raw_path = os.path.join(raw_dir, raw_name)
        Image.fromarray(cv2.cvtColor(st["畫面"], cv2.COLOR_BGR2RGB)).save(raw_path, format="JPEG", quality=88, optimize=True)

        if draw_red:
            ann_path = os.path.join(ann_dir, ann_name)
            draw_annotated_image(st["畫面"], idx, tc, st["點擊清單"]).save(ann_path, format="JPEG", quality=88, optimize=True)
            ann_paths.append(ann_path)
        else:
            ann_paths.append(raw_path)

        raw_sp = " ".join(s["文字"] for s in matched).strip()
        fix_sp = " ".join(s.get("校對文字") or s["文字"] for s in matched).strip()
        st_title, st_action = auto_summarize_step(idx, st["類型"], st["所在視窗"], st["點擊清單"], fix_sp, fw, fh)

        records.append({
            "步驟編號": idx,
            "步驟標題": st_title,
            "類型": st["類型"],
            "截圖秒數": round(t0, 2),
            "截圖時間點": tc,
            "區間開始": fmt_mmss(matched[0]["開始秒數"]) if matched else tc,
            "區間結束": fmt_mmss(matched[-1]["結束秒數"]) if matched else fmt_mmss(min(duration, t_next)),
            "所在視窗": st["所在視窗"],
            "點擊次數": len(st["點擊清單"]),
            "點擊座標清單": [{"時間點": c["時間點"], "事件類型": c["事件類型"], "座標": c["螢幕內相對座標"]} for c in st["點擊清單"]],
            "原圖檔名": raw_name,
            "標註圖檔名": ann_name,
            "語音逐字稿": raw_sp,
            "校對語音": fix_sp,
            "語音細段": matched,
            "動作說明": st_action,
        })
        progress_cb(72 + int((idx / max(1, len(all_steps))) * 12), f"正在輸出截圖（{idx}/{len(all_steps)}）...")

    sheet_paths = []
    if make_sheets and ann_paths:
        sheet_dir = os.path.join(out_dir, "審閱用拼圖")
        os.makedirs(sheet_dir, exist_ok=True)
        cols, rows = 3, 2
        cw = 450
        ch = max(250, min(800, int(cw * (fh / max(1, fw)))))
        pad = 12
        for start in range(0, len(ann_paths), cols * rows):
            batch = ann_paths[start:start + cols * rows]
            canvas = Image.new("RGB", (cols * cw + (cols + 1) * pad, rows * ch + (rows + 1) * pad), (11, 37, 64))
            for i, p in enumerate(batch):
                canvas.paste(Image.open(p).resize((cw, ch), Image.Resampling.LANCZOS), (pad + (i % cols) * (cw + pad), pad + (i // cols) * (ch + pad)))
            sp = os.path.join(sheet_dir, f"審閱拼圖_{start // (cols * rows) + 1:02d}.jpg")
            canvas.save(sp, format="JPEG", quality=84, optimize=True)
            sheet_paths.append(sp)

    return records, len(raw_events), duration, sheet_paths


# ---------- 官網品牌色系成品輸出 ----------

def write_txt_output(data, out_path, has_red):
    lines = [
        "========================================================================",
        f"  KentCast ｜ {data['手冊標題']}",
        "========================================================================",
        f"來源影片：{data['來源影片']}",
        f"影片總長：約 {int(data['總長度秒數']//60)} 分 {int(data['總長度秒數']%60)} 秒",
        f"關鍵步驟：共 {len(data['步驟清單'])} 步（點擊軌跡 {data['原始總點擊數']} 筆）",
        f"語音引擎：{data.get('使用模型', '無')} ｜ 視覺大腦：{data.get('視覺大腦', '純本地免費')}",
        "========================================================================\n",
    ]
    for st in data["步驟清單"]:
        idx = st["步驟編號"]
        lines.append(f"【步驟 {idx:02d}｜{st['截圖時間點']}（{st['區間開始']} ～ {st['區間結束']}）】{st['步驟標題']}")
        lines.append(f"  所在視窗：{st.get('所在視窗') or '主操作畫面'}")
        if has_red:
            lines.append(f"  紅圈截圖：截圖_紅圈標註版\\{st['標註圖檔名']}")
        lines.append(f"  乾淨原圖：截圖_乾淨原圖\\{st['原圖檔名']}")
        lines.append(f"  操作動作：{st['動作說明']}")
        lines.append(f"  口說語音：{st.get('校對語音') or st.get('語音逐字稿') or '（純操作切換畫面）'}")
        lines.append("-" * 72)
    with open(out_path, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(lines) + "\n")


def write_srt_output(speech_segs, out_path):
    with open(out_path, "w", encoding="utf-8-sig") as f:
        for i, seg in enumerate(speech_segs, start=1):
            txt = (seg.get("校對文字") or seg.get("文字") or "").strip()
            if not txt:
                continue
            f.write(f"{i}\n{fmt_srt_time(seg['開始秒數'])} --> {fmt_srt_time(seg['結束秒數'])}\n{txt}\n\n")


def write_markdown_output(data, out_path, has_red):
    img_dir = "截圖_紅圈標註版" if has_red else "截圖_乾淨原圖"
    lines = [
        f"# {data['手冊標題']}\n",
        f"> Generated by **KentCast** · 全長約 {int(data['總長度秒數']//60)} 分 {int(data['總長度秒數']%60)} 秒 · 共 {len(data['步驟清單'])} 步\n",
        "---\n",
    ]
    for st in data["步驟清單"]:
        idx = st["步驟編號"]
        img_f = st["標註圖檔名"] if has_red else st["原圖檔名"]
        lines.append(f"## 步驟 {idx:02d}｜{st['步驟標題']}")
        lines.append(f"- **時間點**：`{st['截圖時間點']}`（`{st['區間開始']}` ～ `{st['區間結束']}`）")
        lines.append(f"- **動作解說**：{st['動作說明']}")
        lines.append(f"- **口說語音**：> {st.get('校對語音') or st.get('語音逐字稿') or '（純操作切換畫面）'}\n")
        lines.append(f"![步驟 {idx:02d}]({img_dir}/{img_f})\n---\n")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def write_html_output(data, out_path, has_red):
    """全面移植品牌官網視覺系統：深海藍漸層 × 深藍綠 × 亮藍綠 × 淡藍綠紙底 × 印章朱紅"""
    steps = data["步驟清單"]
    title_text = html.escape(data["手冊標題"])
    dur_min, dur_sec = int(data["總長度秒數"] // 60), int(data["總長度秒數"] % 60)

    cards_html, toc_html = [], []
    for st in steps:
        idx = st["步驟編號"]
        st_title = html.escape(st["步驟標題"])
        tc = html.escape(st["截圖時間點"])
        rng = html.escape(f"{st['區間開始']} ～ {st['區間結束']}")
        win = html.escape(st.get("所在視窗") or "主操作畫面")
        action = html.escape(st["動作說明"])
        speech = html.escape(st.get("校對語音") or st.get("語音逐字稿") or "（此瞬間為純操作切換畫面）")
        raw_rel = f"截圖_乾淨原圖/{st['原圖檔名']}"
        ann_rel = f"截圖_紅圈標註版/{st['標註圖檔名']}" if has_red else raw_rel

        sub_li = [
            f'<li><span class="seg-time">{html.escape(seg["開始時間"])}–{html.escape(seg["結束時間"])}</span> {html.escape(seg.get("校對文字") or seg.get("文字", ""))}</li>'
            for seg in st.get("語音細段", [])
        ]
        sub_html = f'<ul class="seg-list">{"".join(sub_li)}</ul>' if sub_li else ""

        clicks_html = ""
        if st.get("點擊座標清單"):
            chips = "".join(f'<span class="click-chip">{html.escape(c["時間點"])} · ({c["座標"][0]}, {c["座標"][1]})</span>' for c in st["點擊座標清單"])
            clicks_html = f'<div class="clicks-row">{chips}</div>'

        toggle_btn = '<button class="mini-toggle" type="button" onclick="toggleSingleImg(this)">原圖</button>' if has_red else ""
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
          </div>
          <div class="step-body">
            <h2 class="step-title">{st_title}</h2>
            <div class="meta-line">
              <span>{rng}</span>
              <span>·</span>
              <span>{win}</span>
            </div>
            <div class="box action-box">
              <div class="box-title">操作動作</div>
              <div class="box-content">{action}</div>
            </div>
            <div class="box speech-box">
              <div class="box-title">語音字幕</div>
              <div class="box-content speech-main">{speech}</div>
              {sub_html}
            </div>
            {clicks_html}
          </div>
        </article>
        ''')

    global_btn = '<button id="globalModeBtn" class="btn btn-teal" type="button" onclick="toggleAllMode()">切換原圖</button>' if has_red else ""

    doc = f'''<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_text} — KentCast</title>
<style>
  :root {{
    --bg: #f6f7f5;
    --paper: #e3f1ee;
    --sheet: #ffffff;
    --ink: #1e2b33;
    --ink-soft: #52636b;
    --rule: #d3dee1;
    --deep: #0b2540;
    --ledger: #0f6e6a;
    --teal: #2bc4b0;
    --teal-ink: #04342c;
    --seal: #c0392b;
    --grad: linear-gradient(135deg, #0b2540 0%, #0e4a5c 55%, #0f6e6a 100%);
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family:"Noto Sans TC","Microsoft JhengHei UI","Microsoft JhengHei",system-ui,sans-serif; background:var(--bg); color:var(--ink); line-height:1.72; }}
  header {{ position:sticky; top:0; z-index:30; background:var(--grad); color:#fff; padding:16px 24px; box-shadow:0 4px 16px rgba(11,37,64,.22); }}
  .head-wrap {{ max-width:1360px; margin:0 auto; display:flex; flex-wrap:wrap; align-items:center; gap:14px; justify-content:space-between; }}
  .brand-pill {{ display:inline-block; font-size:11px; font-weight:700; letter-spacing:.08em; color:var(--teal); border:1px solid rgba(43,196,176,.45); border-radius:999px; padding:1px 10px; margin-bottom:4px; }}
  h1 {{ margin:0; font-size:21px; font-weight:700; letter-spacing:.01em; }}
  .head-sub {{ font-size:13px; color:#cfe6e8; margin-top:2px; }}
  .toolbar {{ display:flex; flex-wrap:wrap; gap:8px; align-items:center; }}
  .search-input {{ padding:8px 13px; border-radius:7px; border:1px solid rgba(255,255,255,.28); background:rgba(8,32,51,.55); color:#fff; min-width:230px; font-size:14px; font-family:inherit; }}
  .search-input::placeholder {{ color:#9fc0c4; }}
  .btn {{ padding:8px 15px; border-radius:7px; border:none; cursor:pointer; font-weight:700; font-size:13px; font-family:inherit; transition:.2s; }}
  .btn-teal {{ background:var(--teal); color:var(--teal-ink); }}
  .btn-teal:hover {{ background:#5fd8c7; }}
  .btn-ghost {{ background:transparent; color:#fff; border:1.5px solid rgba(255,255,255,.55); }}
  .btn-ghost:hover {{ background:#fff; color:var(--deep); }}
  .layout {{ max-width:1360px; margin:22px auto 52px; padding:0 18px; display:grid; grid-template-columns:276px 1fr; gap:20px; align-items:start; }}
  aside {{ position:sticky; top:98px; max-height:calc(100vh - 118px); overflow-y:auto; background:var(--sheet); border:1px solid var(--rule); border-radius:12px; padding:14px; }}
  .toc-title {{ font-weight:700; font-size:14px; color:var(--ledger); margin-bottom:10px; padding-bottom:8px; border-bottom:1.5px solid var(--paper); }}
  .toc-item {{ display:flex; align-items:baseline; gap:7px; padding:5px 7px; border-radius:6px; text-decoration:none; color:var(--ink); font-size:13px; }}
  .toc-item:hover {{ background:var(--paper); color:var(--ledger); }}
  .toc-no {{ background:var(--paper); color:var(--ledger); border-radius:4px; padding:0 6px; font-weight:700; font-size:11px; flex-shrink:0; }}
  .toc-time {{ color:var(--ink-soft); font-size:11px; flex-shrink:0; }}
  .toc-txt {{ overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
  main {{ display:flex; flex-direction:column; gap:18px; }}
  .step-card {{ background:var(--sheet); border:1px solid var(--rule); border-radius:14px; padding:18px; display:grid; grid-template-columns:320px 1fr; gap:20px; transition:border-color .2s; }}
  .step-card:hover {{ border-color:var(--ledger); }}
  .step-media {{ display:flex; flex-direction:column; gap:8px; }}
  .media-bar {{ display:flex; align-items:center; gap:7px; }}
  .step-badge {{ background:var(--seal); color:#fff; font-weight:700; font-size:12px; padding:2px 10px; border-radius:999px; }}
  .time-pill {{ background:var(--paper); color:var(--ledger); font-weight:700; font-size:12px; padding:2px 10px; border-radius:999px; }}
  .mini-toggle {{ margin-left:auto; border:1px solid var(--rule); background:var(--bg); color:var(--ink-soft); border-radius:6px; padding:2px 9px; font-size:12px; cursor:pointer; font-family:inherit; }}
  .mini-toggle:hover {{ border-color:var(--ledger); color:var(--ledger); }}
  .step-img {{ width:100%; border-radius:10px; border:1px solid var(--rule); cursor:zoom-in; display:block; background:var(--deep); }}
  .step-title {{ margin:0 0 6px; font-size:19px; color:var(--deep); }}
  .meta-line {{ display:flex; flex-wrap:wrap; gap:8px; font-size:13px; color:var(--ink-soft); margin-bottom:14px; }}
  .box {{ border-radius:10px; padding:12px 15px; margin-bottom:12px; }}
  .action-box {{ background:var(--paper); border-left:4px solid var(--ledger); }}
  .speech-box {{ background:#f6f7f5; border-left:4px solid var(--teal); }}
  .box-title {{ font-size:12px; font-weight:700; margin-bottom:4px; color:var(--ledger); letter-spacing:.03em; }}
  .box-content {{ font-size:15px; }}
  .speech-main {{ color:var(--ink); }}
  .seg-list {{ margin:8px 0 0; padding-left:18px; font-size:13px; color:var(--ink-soft); }}
  .seg-time {{ color:var(--ledger); font-weight:700; margin-right:5px; }}
  .clicks-row {{ display:flex; flex-wrap:wrap; gap:6px; }}
  .click-chip {{ background:#fdf2f0; color:var(--seal); border:1px solid #f2c6bf; border-radius:6px; padding:2px 8px; font-size:12px; }}
  footer {{ background:#082033; color:#8fb1b5; text-align:center; padding:18px; font-size:13px; }}
  .modal {{ display:none; position:fixed; inset:0; z-index:100; background:rgba(11,37,64,.9); padding:20px; align-items:center; justify-content:center; flex-direction:column; gap:10px; }}
  .modal.open {{ display:flex; }}
  .modal img {{ max-height:88vh; max-width:94vw; border-radius:8px; }}
  .modal-cap {{ color:#cfe6e8; font-size:15px; font-weight:700; }}
  @media (max-width:980px) {{ .layout {{ grid-template-columns:1fr; }} aside {{ position:static; max-height:240px; }} .step-card {{ grid-template-columns:1fr; }} }}
  @media print {{ header,aside,.mini-toggle,footer {{ display:none !important; }} .layout {{ grid-template-columns:1fr; margin:0; }} .step-card {{ break-inside:avoid; }} }}
</style>
</head>
<body>
<header>
  <div class="head-wrap">
    <div>
      <div class="brand-pill">KENTCAST INTERACTIVE GUIDE</div>
      <h1>{title_text}</h1>
      <div class="head-sub">{html.escape(data['來源影片'])} · {dur_min}m {dur_sec}s · {len(steps)} 步驟</div>
    </div>
    <div class="toolbar">
      <input id="searchBox" class="search-input" type="text" placeholder="搜尋步驟、按鈕或語音..." oninput="filterSteps()" />
      {global_btn}
      <button class="btn btn-ghost" type="button" onclick="window.print()">列印 / 存檔</button>
    </div>
  </div>
</header>
<div class="layout">
  <aside>
    <div class="toc-title">步驟目錄（{len(steps)}）</div>
    {"".join(toc_html)}
  </aside>
  <main id="stepList">{"".join(cards_html)}</main>
</div>
<footer>Built with KentCast · Offline-First Screen Recording & Guide Generator</footer>
<div class="modal" id="imgModal" onclick="closeModal()">
  <div class="modal-cap" id="modalCap"></div>
  <img id="modalImg" src="" alt="Preview" />
</div>
<script>
let globalMode = 'ann';
function toggleAllMode() {{
  globalMode = (globalMode === 'ann') ? 'raw' : 'ann';
  document.querySelectorAll('.step-img').forEach(img => {{
    img.dataset.mode = globalMode;
    img.src = (globalMode === 'ann') ? img.dataset.ann : img.dataset.raw;
    const btn = img.closest('.step-media').querySelector('.mini-toggle');
    if (btn) btn.textContent = (globalMode === 'ann') ? '原圖' : '紅圈';
  }});
  const g = document.getElementById('globalModeBtn');
  if (g) g.textContent = (globalMode === 'ann') ? '切換原圖' : '切換紅圈';
}}
function toggleSingleImg(btn) {{
  const img = btn.closest('.step-media').querySelector('.step-img');
  const next = (img.dataset.mode === 'ann') ? 'raw' : 'ann';
  img.dataset.mode = next;
  img.src = (next === 'ann') ? img.dataset.ann : img.dataset.raw;
  btn.textContent = (next === 'ann') ? '原圖' : '紅圈';
}}
function filterSteps() {{
  const q = document.getElementById('searchBox').value.trim().toLowerCase();
  document.querySelectorAll('.step-card').forEach(c => {{
    c.style.display = (!q || (c.dataset.search || '').toLowerCase().includes(q)) ? '' : 'none';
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
    cfg,
    target_path,
    manual_title="",
    model_key="large-v3",
    enable_speech=True,
    draw_red=True,
    make_sheets=True,
    terms=None,
    log_cb=None,
    progress_cb=None,
    cancel_event=None,
):
    log_cb = log_cb or (lambda m: None)
    progress_cb = progress_cb or (lambda p, m: None)
    terms = terms or []
    t_start = time.time()

    ffmpeg_path = cfg.get("ffmpeg_path", "")
    models_dir = cfg.get("models_dir", "")
    provider = cfg.get("vision_provider", "local")

    progress_cb(4, "檢查影片與動作軌跡...")
    info = resolve_input_target(target_path)
    video_path, action_path, out_dir = info["video_path"], info["action_path"], info["out_dir"]
    title = manual_title.strip() or info["default_title"]
    os.makedirs(out_dir, exist_ok=True)
    log_cb(f"目標影片：{video_path}")
    log_cb(f"輸出位置：{out_dir}")

    speech_segs, duration, used_model = [], 0.0, "未啟用"
    if enable_speech:
        if not ffmpeg_path or not os.path.isfile(ffmpeg_path):
            raise RuntimeError("找不到影音核心 (ffmpeg)，請先到「設定」頁指定路徑。")
        progress_cb(8, "抽取純淨音軌...")
        wav_path = os.path.join(out_dir, "抽取音軌_16k.wav")
        if extract_audio_wav(ffmpeg_path, video_path, wav_path):
            speech_segs, duration, used_model = run_speech_transcription(
                wav_path, models_dir, model_key, terms, log_cb, progress_cb, cancel_event
            )
            log_cb(f"語音轉文字完成：{used_model}（{len(speech_segs)} 段）")
        else:
            log_cb("此影片無音訊軌，自動跳過語音辨識。")

    need_sheets = make_sheets or (provider != "local")
    progress_cb(56, "擷取關鍵截圖與朱紅標註...")
    steps, raw_clicks, duration, sheet_paths = extract_key_steps(
        video_path, action_path, speech_segs, duration, draw_red, need_sheets, out_dir, log_cb, progress_cb, cancel_event
    )

    if provider != "local":
        progress_cb(85, f"啟動視覺大腦 ({provider}) 批次看圖精修...")
        steps = vision_refiner.refine_steps_with_vision(cfg, steps, sheet_paths, log_cb, progress_cb, cancel_event)

    progress_cb(95, "組裝官網品牌色手冊與純文字字幕...")
    brain_names = {"local": "純本地免費", "ollama": "本地視覺服務", "gemini": "雲端 Gemini", "claude": "雲端 Claude"}
    payload = {
        "手冊標題": title,
        "建立時間": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "來源影片": os.path.basename(video_path),
        "使用模型": used_model,
        "視覺大腦": brain_names.get(provider, provider),
        "總長度秒數": round(duration, 2),
        "原始總點擊數": raw_clicks,
        "精選步驟總數": len(steps),
        "步驟清單": steps,
    }

    json_out = os.path.join(out_dir, "步驟與語音_分析資料.json")
    txt_out = os.path.join(out_dir, "操作與語音完整紀錄_純文字版.txt")
    srt_out = os.path.join(out_dir, "標準語音字幕_校對版.srt")
    md_out = os.path.join(out_dir, "圖文對照操作手冊.md")
    html_out = os.path.join(out_dir, "圖文對照操作手冊_網頁閱讀版.html")

    with open(json_out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    write_txt_output(payload, txt_out, draw_red)
    write_srt_output(speech_segs, srt_out)
    write_markdown_output(payload, md_out, draw_red)
    write_html_output(payload, html_out, draw_red)

    elapsed = round(time.time() - t_start, 1)
    log_cb(f"全套產出完成！耗時 {elapsed} 秒，共 {len(steps)} 個關鍵步驟。")
    progress_cb(100, f"完成！共 {len(steps)} 步（{elapsed} 秒）")

    return {
        "out_dir": out_dir,
        "html_path": html_out,
        "md_path": md_out,
        "txt_path": txt_out,
        "srt_path": srt_out,
        "json_path": json_out,
        "steps_count": len(steps),
        "speech_count": len(speech_segs),
        "elapsed": elapsed,
    }
