# -*- coding: utf-8 -*-
"""
步驟二：整合滑鼠點擊紀錄、畫面變化與語音時間軸
功能：
1. 智慧合併連點與同畫面微調，避免重複廢圖，同時保留所有畫面切換與關鍵動作
2. 同步輸出「截圖_乾淨原圖」與「截圖_紅圈標註版」兩套獨立截圖資料夾
3. 針對每一張標註截圖，依精準點擊座標繪製半透明醒目紅圈、編號徽章與左上角步驟標籤
4. 自動對齊每一個步驟區間對應的繁體中文語音逐字稿
5. 產出步驟對照草稿 JSON 與高清審閱拼圖（供老師逐張人工檢視撰寫操作說明）
"""

import json
import math
import os
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msjhbd.ttc",
    r"C:\Windows\Fonts\msjh.ttc",
    r"C:\Windows\Fonts\mingliu.ttc",
]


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
    """把非常靠近的連點／雙擊合併為同一個標記點並計次"""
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
                "kind": c["事件類型"],
                "count": 1,
                "times": [c["相對秒數"]],
            })
    return merged


def draw_annotated_image(bgr_frame, step_idx, timecode, clicks):
    """在原圖副本上畫出高質感紅圈點擊標記、步驟編號與頂部時間條"""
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

        # 外層柔和半透明紅暈，醒目但不遮擋按鈕文字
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
        # 中心精準小紅點
        draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(255, 255, 255, 240), outline=(220, 38, 38, 255), width=2)

        # 右上角標示點位序號或雙擊次數
        tag_txt = f"{idx}" if len(points) > 1 else ("×2" if pt["count"] >= 2 else "點")
        if len(points) > 1 and pt["count"] >= 2:
            tag_txt = f"{idx}×{pt['count']}"
        bx = min(w - 42, cx + 18)
        by = max(48, cy - 38)
        bw = 34 if len(tag_txt) <= 2 else 48
        draw.rounded_rectangle([bx, by, bx + bw, by + 28], radius=12, fill=(220, 38, 38, 235), outline=(255, 255, 255, 240), width=2)
        draw.text((bx + 7, by + 2), tag_txt, fill=(255, 255, 255, 255), font=badge_font)

    # 左上角半透明膠囊標籤（步驟號＋時間點）
    label = f" 步驟 {step_idx:02d} ｜ {timecode} "
    bbox = draw.textbbox((0, 0), label, font=tag_font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.rounded_rectangle([14, 14, 14 + tw + 18, 14 + th + 16], radius=10, fill=(15, 23, 42, 210), outline=(239, 68, 68, 230), width=2)
    draw.text((23, 20), label, fill=(255, 255, 255, 255), font=tag_font)

    merged_img = Image.alpha_composite(base, overlay).convert("RGB")
    return merged_img


def save_jpeg_unicode(pil_img, path, quality=88):
    pil_img.save(path, format="JPEG", quality=quality, optimize=True)


def build_contact_sheets(annotated_paths, out_dir, cols=3, rows=2):
    """將標註截圖每 6 張拼成一張高清審閱拼圖，方便老師逐張精準審閱"""
    sheet_dir = os.path.join(out_dir, "老師審閱用拼圖")
    os.makedirs(sheet_dir, exist_ok=True)
    per_sheet = cols * rows
    cell_w, cell_h = 450, 800
    pad = 12
    sheet_paths = []

    for start in range(0, len(annotated_paths), per_sheet):
        batch = annotated_paths[start:start + per_sheet]
        canvas = Image.new("RGB", (cols * cell_w + (cols + 1) * pad, rows * cell_h + (rows + 1) * pad), (30, 41, 59))
        for i, p in enumerate(batch):
            r = i // cols
            c = i % cols
            img = Image.open(p).resize((cell_w, cell_h), Image.Resampling.LANCZOS)
            x = pad + c * (cell_w + pad)
            y = pad + r * (cell_h + pad)
            canvas.paste(img, (x, y))
        sheet_idx = start // per_sheet + 1
        sp = os.path.join(sheet_dir, f"審閱拼圖_{sheet_idx:02d}.jpg")
        save_jpeg_unicode(canvas, sp, quality=85)
        sheet_paths.append(sp)
    return sheet_paths


def main():
    if len(sys.argv) < 2:
        print("請傳入錄影任務資料夾路徑")
        sys.exit(1)

    session_dir = sys.argv[1]
    mp4_path = os.path.join(session_dir, "錄影檔_通用播放版.mp4")
    if not os.path.isfile(mp4_path):
        mp4_path = os.path.join(session_dir, "錄影檔_原始安全版.mkv")

    action_path = os.path.join(session_dir, "動作與點擊時間點紀錄.json")
    out_dir = os.path.join(session_dir, "分析產出")
    transcript_path = os.path.join(out_dir, "語音逐字稿_時間軸.json")

    raw_dir = os.path.join(out_dir, "截圖_乾淨原圖")
    ann_dir = os.path.join(out_dir, "截圖_紅圈標註版")
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(ann_dir, exist_ok=True)

    with open(action_path, "r", encoding="utf-8") as f:
        action_data = json.load(f)
    with open(transcript_path, "r", encoding="utf-8") as f:
        trans_data = json.load(f)

    duration = float(trans_data.get("總長度秒數", 420.0))
    speech_segs = trans_data.get("段落清單", [])

    # 過濾掉非錄影螢幕內的最後按停止鍵點擊
    raw_events = [
        e for e in action_data.get("事件清單", [])
        if e.get("位於錄影螢幕內", True) and float(e.get("相對秒數", 0)) < duration - 0.5
    ]

    cap = cv2.VideoCapture(mp4_path)
    if not cap.isOpened():
        print("無法開啟影片檔:", mp4_path)
        sys.exit(2)

    # 步驟分組邏輯：依時間間隔、視窗標題與畫面差異決定獨立截圖或合併標註
    steps = []
    last_frame = None

    for ev in raw_events:
        t = float(ev["相對秒數"])
        # 稍微抓點擊當下畫面（-0.03s 讓按鈕點擊前原貌清楚）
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
            continue

        prev = steps[-1]
        dt = t - prev["結束點擊秒數"]
        dt_from_start = t - prev["主要秒數"]
        same_win = (ev.get("所在視窗", "") == prev["所在視窗"])
        diff = frame_diff_score(last_frame, frame)

        # 如果短時間連點且同一視窗、畫面變化不大，合併到同一步驟（截圖上會一併畫多個紅圈）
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

    # 檢查是否有超過 14 秒沒有滑鼠點擊但正在講話的長區間，補抓一張純講解畫面
    extra_steps = []
    anchors = [0.0] + [s["主要秒數"] for s in steps] + [duration]
    for i in range(len(anchors) - 1):
        t_start, t_end = anchors[i], anchors[i + 1]
        if t_end - t_start >= 14.0:
            mid = (t_start + t_end) / 2.0
            # 檢查這段期間內是否有語音
            has_talk = any((seg["結束秒數"] >= t_start + 1.0 and seg["開始秒數"] <= t_end - 1.0) for seg in speech_segs)
            if has_talk:
                fr = read_frame_at(cap, mid)
                if fr is not None:
                    extra_steps.append({
                        "主要秒數": round(mid, 2),
                        "結束點擊秒數": round(mid, 2),
                        "所在視窗": steps[i - 1]["所在視窗"] if i > 0 and i - 1 < len(steps) else "",
                        "點擊清單": [],
                        "畫面": fr,
                        "類型": "口頭講解補充畫面",
                    })

    # 若最後一次點擊後畫面又有重要呈現，補抓收尾畫面
    if steps and duration - steps[-1]["主要秒數"] >= 3.0:
        end_t = max(0.0, duration - 2.0)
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

    # 輸出雙套截圖與對齊語音
    final_records = []
    annotated_paths = []

    for idx, st in enumerate(all_steps, start=1):
        t0 = st["主要秒數"]
        t_next = all_steps[idx]["主要秒數"] if idx < len(all_steps) else duration
        # 把語音依中點時間歸屬到對應步驟（確保每句話只會出現一次、不重複也不漏掉！）
        seg_start_bound = 0.0 if idx == 1 else (all_steps[idx - 2]["主要秒數"] + t0) / 2.0 if False else t0
        # 更直覺的做法：第 1 步承接從 0 秒開始到第 2 步前 0.3 秒；之後第 i 步承接 [t_i - 0.3, t_{i+1} - 0.3)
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
        ann_name = f"步驟_{idx:03d}_{ts_tag}_紅圈標註.jpg"
        raw_path = os.path.join(raw_dir, raw_name)
        ann_path = os.path.join(ann_dir, ann_name)

        raw_pil = Image.fromarray(cv2.cvtColor(st["畫面"], cv2.COLOR_BGR2RGB))
        save_jpeg_unicode(raw_pil, raw_path, quality=88)

        ann_pil = draw_annotated_image(st["畫面"], idx, tc, st["點擊清單"])
        save_jpeg_unicode(ann_pil, ann_path, quality=88)
        annotated_paths.append(ann_path)

        speech_text = " ".join(s["文字"] for s in matched_speech).strip()
        disp_start = fmt_mmss(matched_speech[0]["開始秒數"]) if matched_speech else tc
        disp_end = fmt_mmss(matched_speech[-1]["結束秒數"]) if matched_speech else fmt_mmss(min(duration, t_next))

        final_records.append({
            "步驟編號": idx,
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
            "語音逐字稿": speech_text,
            "語音細段": matched_speech,
            "動作說明": "",
        })

    sheets = build_contact_sheets(annotated_paths, out_dir)

    draft_path = os.path.join(out_dir, "步驟與語音對齊草稿.json")
    with open(draft_path, "w", encoding="utf-8") as f:
        json.dump({
            "來源影片": os.path.basename(mp4_path),
            "總長度秒數": round(duration, 2),
            "原始總點擊數": len(raw_events),
            "精選步驟總數": len(final_records),
            "審閱拼圖數": len(sheets),
            "步驟清單": final_records,
        }, f, ensure_ascii=False, indent=2)

    print(f"截圖與語音對齊完成！原始點擊 {len(raw_events)} 筆 -> 精選 {len(final_records)} 個關鍵步驟")
    print(f"已產生 {len(sheets)} 張高清審閱拼圖於: {os.path.join(out_dir, '老師審閱用拼圖')}")
    print(f"草稿檔案: {draft_path}")


if __name__ == "__main__":
    main()
