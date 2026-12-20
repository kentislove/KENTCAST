# -*- coding: utf-8 -*-
"""
專屬單機長時間錄影小工具（第三版：直立螢幕自動轉正與預設硬體引擎版）
功能：
1. 多螢幕實體像素與系統旋轉角度自動偵測（直立螢幕自動轉正為正直畫面）
2. 麥克風裝置自動列舉與系統識別碼防亂碼綁定
3. 雙螢幕擷取引擎（預設高速硬體複製引擎／相容繪圖引擎）與強制影像軌防呆檢查
4. 內建「錄前 3 秒快測」按鈕，正式開錄前先自動驗證畫面尺寸與聲音雙軌正常
5. 邊錄邊直存硬碟防斷電，停止後自動無損轉封裝通用影片檔，並保留原始安全備份
6. 背景低耗能記錄滑鼠點擊時間點、座標與視窗名稱，支援手動插旗重點標記
"""

import ctypes
from ctypes import wintypes
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


def enable_dpi_awareness():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


enable_dpi_awareness()

APP_TITLE = "專屬單機長時間錄影小工具（第三版・直立螢幕自動轉正）"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
DEFAULT_OUTPUT_ROOT = os.path.join(PROJECT_ROOT, "recordings")

CANDIDATE_FFMPEG_PATHS = [
    r"F:\STUDIO0808\ffmpeg_bin\ffmpeg.exe",
    os.path.join(BASE_DIR, "ffmpeg.exe"),
    os.path.join(PROJECT_ROOT, "ffmpeg.exe"),
]


def find_ffmpeg():
    system_ff = shutil.which("ffmpeg")
    if system_ff and os.path.isfile(system_ff):
        return system_ff
    for path in CANDIDATE_FFMPEG_PATHS:
        if os.path.isfile(path):
            return path
    return ""


def find_ffprobe(ffmpeg_path):
    if ffmpeg_path:
        sibling = os.path.join(os.path.dirname(ffmpeg_path), "ffprobe.exe")
        if os.path.isfile(sibling):
            return sibling
    system_fp = shutil.which("ffprobe")
    if system_fp and os.path.isfile(system_fp):
        return system_fp
    return ""


# ---------- Windows 系統視窗、多螢幕與旋轉角度偵測 ----------

class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class POINT(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_long),
        ("y", ctypes.c_long),
    ]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", RECT),
        ("rcWork", RECT),
        ("dwFlags", wintypes.DWORD),
        ("szDevice", wintypes.WCHAR * 32),
    ]


class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * 32),
        ("dmSpecVersion", wintypes.WORD),
        ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD),
        ("dmDriverExtra", wintypes.WORD),
        ("dmFields", wintypes.DWORD),
        ("dmPositionX", ctypes.c_long),
        ("dmPositionY", ctypes.c_long),
        ("dmDisplayOrientation", wintypes.DWORD),
        ("dmDisplayFixedOutput", wintypes.DWORD),
        ("dmColor", ctypes.c_short),
        ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short),
        ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short),
        ("dmFormName", wintypes.WCHAR * 32),
        ("dmLogPixels", wintypes.WORD),
        ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD),
        ("dmPelsHeight", wintypes.DWORD),
        ("dmDisplayFlags", wintypes.DWORD),
        ("dmDisplayFrequency", wintypes.DWORD),
        ("dmICMMethod", wintypes.DWORD),
        ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD),
        ("dmDitherType", wintypes.DWORD),
        ("dmReserved1", wintypes.DWORD),
        ("dmReserved2", wintypes.DWORD),
        ("dmPanningWidth", wintypes.DWORD),
        ("dmPanningHeight", wintypes.DWORD),
    ]


user32 = ctypes.windll.user32
user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFOEXW)]
user32.GetMonitorInfoW.restype = wintypes.BOOL
user32.EnumDisplaySettingsW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DEVMODEW)]
user32.EnumDisplaySettingsW.restype = wintypes.BOOL
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short

MONITORENUMPROC = ctypes.WINFUNCTYPE(
    ctypes.c_int,
    wintypes.HMONITOR,
    wintypes.HDC,
    ctypes.POINTER(RECT),
    wintypes.LPARAM,
)
user32.EnumDisplayMonitors.argtypes = [
    wintypes.HDC,
    ctypes.POINTER(RECT),
    MONITORENUMPROC,
    wintypes.LPARAM,
]
user32.EnumDisplayMonitors.restype = wintypes.BOOL


def make_even(n):
    return n if n % 2 == 0 else max(2, n - 1)


def get_display_orientation(device_name):
    """查詢螢幕的系統顯示旋轉設定：0=正常, 1=90度, 2=180度, 3=270度"""
    try:
        dm = DEVMODEW()
        dm.dmSize = ctypes.sizeof(DEVMODEW)
        # ENUM_CURRENT_SETTINGS = 0xFFFFFFFF (-1)
        if user32.EnumDisplaySettingsW(device_name, 0xFFFFFFFF, ctypes.byref(dm)):
            return int(dm.dmDisplayOrientation)
    except Exception:
        pass
    return 0


def detect_monitors():
    raw_list = []

    def callback(h_monitor, hdc, lprc, dw_data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if user32.GetMonitorInfoW(h_monitor, ctypes.byref(info)):
            r = info.rcMonitor
            orient = get_display_orientation(info.szDevice)
            raw_list.append({
                "device": info.szDevice,
                "primary": bool(info.dwFlags & 1),
                "x": int(r.left),
                "y": int(r.top),
                "w": make_even(int(r.right - r.left)),
                "h": make_even(int(r.bottom - r.top)),
                "orientation": orient,
                "enum_idx": len(raw_list),
            })
        return 1

    user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(callback), 0)

    if not raw_list:
        w = make_even(user32.GetSystemMetrics(0))
        h = make_even(user32.GetSystemMetrics(1))
        raw_list.append({
            "device": "主螢幕",
            "primary": True,
            "x": 0,
            "y": 0,
            "w": w,
            "h": h,
            "orientation": 0,
            "enum_idx": 0,
        })

    # 依由左到右排序方便人眼辨識，但保留各自原本的 enum_idx
    raw_list.sort(key=lambda m: (m["x"], m["y"]))

    results = []
    for idx, m in enumerate(raw_list, start=1):
        orient_text = "橫式" if m["w"] >= m["h"] else "直式"
        rot_hint = "｜自動轉正" if m["orientation"] in (1, 2, 3) else ""
        if m["primary"]:
            pos_tag = "主螢幕"
        elif m["x"] < 0:
            pos_tag = "左側螢幕"
        elif m["x"] > 0:
            pos_tag = "右側螢幕"
        else:
            pos_tag = f"副螢幕 {idx}"

        label = f"螢幕 {idx}（{pos_tag}｜{orient_text} {m['w']}x{m['h']}{rot_hint}）"
        m_copy = dict(m)
        m_copy["label"] = label
        results.append(m_copy)

    if len(raw_list) > 1:
        min_x = min(m["x"] for m in raw_list)
        min_y = min(m["y"] for m in raw_list)
        max_x = max(m["x"] + m["w"] for m in raw_list)
        max_y = max(m["y"] + m["h"] for m in raw_list)
        all_w = make_even(max_x - min_x)
        all_h = make_even(max_y - min_y)
        results.append({
            "device": "ALL",
            "primary": False,
            "x": min_x,
            "y": min_y,
            "w": all_w,
            "h": all_h,
            "orientation": 0,
            "enum_idx": 0,
            "label": f"全部螢幕全景（共 {len(raw_list)} 顆合併｜{all_w}x{all_h}）",
        })

    return results


def resolve_rotation_filter(mon, engine_mode, rotation_mode):
    """計算實際需要套用的旋轉校正濾鏡字串"""
    if rotation_mode == "none":
        return ""
    if rotation_mode == "ccw90":
        return "transpose=2"
    if rotation_mode == "cw90":
        return "transpose=1"
    if rotation_mode == "rot180":
        return "hflip,vflip"

    # 自動模式：高速硬體複製引擎讀取的是旋轉前的顯示卡畫布，必須依系統旋轉角轉正
    if engine_mode == "dda":
        orient = int(mon.get("orientation", 0))
        if orient == 3:
            return "transpose=2"   # 系統 270 度直立螢幕 -> 逆時針轉 90 度回正
        if orient == 1:
            return "transpose=1"   # 系統 90 度直立螢幕 -> 順時針轉 90 度回正
        if orient == 2:
            return "hflip,vflip"   # 系統 180 度倒置 -> 旋轉 180 度回正
    return ""


def detect_microphones(ffmpeg_path):
    devices = [{"label": "不錄音（僅錄製螢幕畫面）", "id": "", "display": ""}]
    if not ffmpeg_path or not os.path.isfile(ffmpeg_path):
        return devices

    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        proc = subprocess.run(
            [ffmpeg_path, "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=creationflags,
            timeout=10,
        )
        text = proc.stderr.decode("utf-8", errors="replace")
    except Exception:
        return devices

    lines = text.splitlines()
    last_audio_idx = None
    for line in lines:
        m_dev = re.search(r'"([^"]+)"\s*\(audio\)', line)
        if m_dev:
            name = m_dev.group(1).strip()
            devices.append({
                "label": f"麥克風：{name}",
                "id": name,
                "display": name,
            })
            last_audio_idx = len(devices) - 1
            continue

        if last_audio_idx is not None:
            m_alt = re.search(r'Alternative name\s+"([^"]+)"', line)
            if m_alt:
                devices[last_audio_idx]["id"] = m_alt.group(1).strip()
                last_audio_idx = None

    return devices


def get_active_window_title():
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value.strip()
    except Exception:
        return ""


def get_cursor_pos():
    pt = POINT()
    if user32.GetCursorPos(ctypes.byref(pt)):
        return int(pt.x), int(pt.y)
    return 0, 0


def format_duration(seconds):
    total = max(0, int(seconds))
    hrs = total // 3600
    mins = (total % 3600) // 60
    secs = total % 60
    return f"{hrs:02d}:{mins:02d}:{secs:02d}"


def format_timecode(seconds):
    s = max(0.0, float(seconds))
    hrs = int(s // 3600)
    mins = int((s % 3600) // 60)
    secs = s % 60
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:05.2f}"
    return f"{mins:02d}:{secs:05.2f}"


def format_size_short(size_bytes):
    mb = max(0.0, size_bytes) / (1024.0 * 1024.0)
    if mb >= 1024.0:
        return f"{mb / 1024.0:.2f} 吉位元組"
    return f"{mb:.1f} 百萬位元組"


def sanitize_name(name):
    cleaned = re.sub(r'[\\/:*?"<>|]+', "_", name.strip())
    return cleaned[:40]


def translate_ffmpeg_error(log_text):
    """將影音核心錯誤訊息翻譯成清楚的繁體中文說明與排解步驟"""
    lower = log_text.lower()
    if "failed to capture image (error 5)" in lower or "desktop duplication access denied" in lower or "operation not permitted" in lower:
        return (
            "系統拒絕存取螢幕畫面（拒絕存取錯誤）！常見原因有三個：\n"
            "1. 遠端連線軟體目前開了「隱私黑屏／防窺模式」，請先關閉隱私黑屏。\n"
            "2. 防毒軟體的「螢幕保護／防截圖」攔截了錄影，請把本工具加入允許清單。\n"
            "3. 目前畫面正停在系統鎖定畫面或權限確認視窗，請回到一般桌面後再開始錄影。\n"
            "（你也可以試著在上方切換另一種「畫面擷取引擎」再點錄前 3 秒快測！）"
        )
    if "could not find audio only device" in lower or ("i/o error" in lower and "dshow" in lower):
        return "找不到指定的麥克風裝置，或麥克風正被其他通訊軟體獨佔中。請按「重新偵測裝置」後再試一次。"
    if "matches no streams" in lower or "stream map" in lower:
        return "無法順利讀取螢幕影像軌（為了避免白錄無畫面檔案，系統已自動中止）。請確認目前桌面沒有被安全防護或遠端隱私模式擋住。"
    if "capture area" in lower or "outside" in lower:
        return "擷取的螢幕座標超出目前顯示範圍。請點「重新偵測裝置」更新多螢幕座標後再試一次。"
    if "no space left on device" in lower:
        return "硬碟剩餘空間不足，請先清理硬碟或更換存檔資料夾。"
    if "permission denied" in lower:
        return "沒有權限寫入指定的存檔資料夾，請更換到其他可讀寫的位置。"
    return "錄影過程中發生異常，完整紀錄已儲存在本次存檔資料夾中的「錄影執行紀錄」檔案，請交給老師檢查。"


def build_ffmpeg_record_cmd(ffmpeg_path, mon, mic, fps, crf, engine_mode, rotation_mode, out_mkv_path):
    """組裝強制包含影像軌與自動方向校正的錄影命令"""
    has_mic = bool(mic.get("id"))
    use_dda = (engine_mode == "dda") and (mon["device"] != "ALL")
    rot_filter = resolve_rotation_filter(mon, "dda" if use_dda else "gdi", rotation_mode)

    cmd = [ffmpeg_path, "-y", "-hide_banner"]

    if use_dda:
        dda_idx = mon.get("enum_idx", 0)
        if has_mic:
            cmd.extend([
                "-thread_queue_size", "1024",
                "-f", "dshow",
                "-rtbufsize", "128M",
                "-i", f"audio={mic['id']}",
            ])
        chain = f"ddagrab=output_idx={dda_idx}:framerate={fps}:draw_mouse=1,hwdownload,format=bgra"
        if rot_filter:
            chain += f",{rot_filter}"
        chain += ",format=yuv420p[vout]"
        cmd.extend([
            "-filter_complex", chain,
            "-map", "[vout]",
        ])
        if has_mic:
            cmd.extend(["-map", "0:a:0"])
    else:
        cmd.extend([
            "-thread_queue_size", "1024",
            "-f", "gdigrab",
            "-framerate", str(fps),
            "-draw_mouse", "1",
            "-offset_x", str(mon["x"]),
            "-offset_y", str(mon["y"]),
            "-video_size", f"{mon['w']}x{mon['h']}",
            "-i", "desktop",
        ])
        if has_mic:
            cmd.extend([
                "-thread_queue_size", "1024",
                "-f", "dshow",
                "-rtbufsize", "128M",
                "-i", f"audio={mic['id']}",
            ])
        cmd.extend(["-map", "0:v:0"])
        if has_mic:
            cmd.extend(["-map", "1:a:0"])
        if rot_filter:
            cmd.extend(["-vf", rot_filter])

    cmd.extend([
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", str(crf),
        "-pix_fmt", "yuv420p",
        "-g", str(fps * 2),
    ])

    if has_mic:
        cmd.extend([
            "-c:a", "aac",
            "-b:a", "128k",
            "-ac", "1",
            "-ar", "44100",
            "-af", "aresample=async=1",
        ])

    cmd.append(out_mkv_path)
    return cmd


def probe_media_streams(ffprobe_path, file_path):
    if not ffprobe_path or not os.path.isfile(ffprobe_path) or not os.path.isfile(file_path):
        return {"has_video": False, "has_audio": False, "width": 0, "height": 0, "duration": 0.0}

    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        res = subprocess.run(
            [
                ffprobe_path,
                "-v", "error",
                "-show_entries", "stream=codec_type,codec_name,width,height,sample_rate:format=duration",
                "-of", "json",
                file_path,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=creationflags,
            timeout=15,
        )
        data = json.loads(res.stdout.decode("utf-8", errors="replace") or "{}")
    except Exception:
        return {"has_video": False, "has_audio": False, "width": 0, "height": 0, "duration": 0.0}

    info = {"has_video": False, "has_audio": False, "width": 0, "height": 0, "duration": 0.0}
    for st in data.get("streams", []):
        if st.get("codec_type") == "video":
            info["has_video"] = True
            info["width"] = int(st.get("width") or 0)
            info["height"] = int(st.get("height") or 0)
        elif st.get("codec_type") == "audio":
            info["has_audio"] = True
    try:
        info["duration"] = float(data.get("format", {}).get("duration") or 0.0)
    except Exception:
        info["duration"] = 0.0
    return info


# ---------- 動作與滑鼠點擊監聽器 ----------

class ActionTracker:
    """背景低耗能記錄滑鼠點擊與重點標記（不記錄鍵盤文字，保護隱私）"""

    def __init__(self, monitor_info, start_monotonic):
        self.monitor = monitor_info
        self.start_time = start_monotonic
        self.events = []
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread = None

    def start(self):
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)

    def add_manual_marker(self, note=""):
        elapsed = time.monotonic() - self.start_time
        x, y = get_cursor_pos()
        title = get_active_window_title()
        self._append_event("手動重點標記", elapsed, x, y, title, note)

    def count(self):
        with self._lock:
            return len(self.events)

    def snapshot(self):
        with self._lock:
            return list(self.events)

    def _append_event(self, kind, elapsed, x, y, title, note=""):
        rel_x = x - self.monitor["x"]
        rel_y = y - self.monitor["y"]
        in_area = (0 <= rel_x <= self.monitor["w"]) and (0 <= rel_y <= self.monitor["h"])
        item = {
            "序號": 0,
            "相對秒數": round(elapsed, 2),
            "時間點": format_timecode(elapsed),
            "事件類型": kind,
            "所在視窗": title,
            "螢幕內相對座標": [rel_x, rel_y],
            "全桌面座標": [x, y],
            "位於錄影螢幕內": in_area,
        }
        if note:
            item["備註"] = note
        with self._lock:
            item["序號"] = len(self.events) + 1
            self.events.append(item)

    def _run(self):
        prev_left = False
        prev_right = False
        while not self._stop_event.is_set():
            left_now = bool(user32.GetAsyncKeyState(0x01) & 0x8000)
            right_now = bool(user32.GetAsyncKeyState(0x02) & 0x8000)
            elapsed = time.monotonic() - self.start_time

            if left_now and not prev_left:
                x, y = get_cursor_pos()
                title = get_active_window_title()
                self._append_event("滑鼠左鍵點擊", elapsed, x, y, title)

            if right_now and not prev_right:
                x, y = get_cursor_pos()
                title = get_active_window_title()
                self._append_event("滑鼠右鍵點擊", elapsed, x, y, title)

            prev_left = left_now
            prev_right = right_now
            time.sleep(0.03)


# ---------- 主介面視窗 ----------

class ScreenRecorderApp:
    QUALITY_PRESETS = {
        "教學清晰推薦（每秒 20 格｜文字銳利、省空間）": {"fps": 20, "crf": 23},
        "超長錄影省空間（每秒 15 格｜連續錄多小時最穩）": {"fps": 15, "crf": 25},
        "高流暢動態模式（每秒 30 格｜畫面滑順、檔案較大）": {"fps": 30, "crf": 21},
    }

    ENGINE_PRESETS = {
        "高速硬體複製引擎（推薦，單顆螢幕最穩最清晰）": "dda",
        "相容繪圖引擎（支援全部多螢幕合併全景）": "gdi",
    }

    ROTATION_PRESETS = {
        "自動偵測螢幕旋轉並轉正（推薦，直立螢幕自動正直）": "auto",
        "不旋轉（維持原始方向）": "none",
        "逆時針旋轉 90 度（手動轉正）": "ccw90",
        "順時針旋轉 90 度（手動轉正）": "cw90",
        "旋轉 180 度（上下翻轉）": "rot180",
    }

    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("790x825")
        self.root.minsize(730, 760)
        self.root.configure(bg="#F5F7FA")

        self.ffmpeg_path = find_ffmpeg()
        self.ffprobe_path = find_ffprobe(self.ffmpeg_path)
        self.monitors = detect_monitors()
        self.microphones = detect_microphones(self.ffmpeg_path)

        self.is_recording = False
        self.is_finalizing = False
        self.is_testing = False
        self.record_process = None
        self.log_file_handle = None
        self.action_tracker = None
        self.record_start_monotonic = None
        self.current_session_dir = ""
        self.current_mkv_path = ""
        self.current_mp4_path = ""
        self.current_action_path = ""
        self.current_log_path = ""
        self.current_selected_monitor = None
        self.current_selected_mic = None
        self.blink_state = False

        self._setup_styles()
        self._build_ui()
        self._populate_defaults()
        self._update_disk_space()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _setup_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TFrame", background="#F5F7FA")
        style.configure("Card.TFrame", background="#FFFFFF")
        style.configure("TLabel", background="#F5F7FA", foreground="#1F2937", font=("Microsoft JhengHei UI", 10))
        style.configure("Card.TLabel", background="#FFFFFF", foreground="#1F2937", font=("Microsoft JhengHei UI", 10))
        style.configure("Title.TLabel", background="#F5F7FA", foreground="#111827", font=("Microsoft JhengHei UI", 14, "bold"))
        style.configure("SubTitle.TLabel", background="#F5F7FA", foreground="#4B5563", font=("Microsoft JhengHei UI", 9))
        style.configure("Section.TLabel", background="#FFFFFF", foreground="#1D4ED8", font=("Microsoft JhengHei UI", 10, "bold"))
        style.configure("StatNum.TLabel", background="#FFFFFF", foreground="#111827", font=("Microsoft JhengHei UI", 14, "bold"))
        style.configure("StatCap.TLabel", background="#FFFFFF", foreground="#6B7280", font=("Microsoft JhengHei UI", 9))
        style.configure("TCheckbutton", background="#FFFFFF", foreground="#1F2937", font=("Microsoft JhengHei UI", 10))
        style.configure("TCombobox", font=("Microsoft JhengHei UI", 10))
        style.configure("TEntry", font=("Microsoft JhengHei UI", 10))

    def _build_ui(self):
        container = ttk.Frame(self.root, padding=16)
        container.pack(fill="both", expand=True)

        header = ttk.Frame(container)
        header.pack(fill="x", pady=(0, 10))

        title_box = ttk.Frame(header)
        title_box.pack(side="left", fill="x", expand=True)
        ttk.Label(title_box, text=APP_TITLE, style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            title_box,
            text="直立螢幕自動轉正・邊錄邊直存硬碟不限時長・附錄前 3 秒快測與滑鼠動作紀錄",
            style="SubTitle.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        self.status_badge = tk.Label(
            header,
            text="● 待機準備中",
            bg="#E5E7EB",
            fg="#374151",
            font=("Microsoft JhengHei UI", 10, "bold"),
            padx=12,
            pady=6,
        )
        self.status_badge.pack(side="right", anchor="center")

        # 卡片一：錄影設定區
        settings_card = tk.Frame(container, bg="#FFFFFF", bd=1, relief="solid", highlightbackground="#E5E7EB", highlightthickness=1)
        settings_card.pack(fill="x", pady=(0, 10))
        settings_inner = ttk.Frame(settings_card, style="Card.TFrame", padding=14)
        settings_inner.pack(fill="x")

        ttk.Label(settings_inner, text="一、錄影來源與畫面方向設定", style="Section.TLabel").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))

        ttk.Label(settings_inner, text="本次錄影名稱：", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        self.task_name_var = tk.StringVar(value="")
        self.task_name_entry = ttk.Entry(settings_inner, textvariable=self.task_name_var, width=42)
        self.task_name_entry.grid(row=1, column=1, sticky="ew", padx=(8, 8), pady=4)
        ttk.Label(settings_inner, text="（留空自動用日期時間）", style="StatCap.TLabel").grid(row=1, column=2, sticky="w", pady=4)

        ttk.Label(settings_inner, text="選擇錄製螢幕：", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=4)
        self.monitor_var = tk.StringVar()
        self.monitor_combo = ttk.Combobox(settings_inner, textvariable=self.monitor_var, state="readonly", width=44)
        self.monitor_combo.grid(row=2, column=1, sticky="ew", padx=(8, 8), pady=4)
        self.preview_btn = tk.Button(
            settings_inner,
            text="紅框標示螢幕",
            command=self.preview_selected_monitor,
            bg="#EFF6FF",
            fg="#1D4ED8",
            relief="groove",
            font=("Microsoft JhengHei UI", 9, "bold"),
            padx=8,
            pady=3,
            cursor="hand2",
        )
        self.preview_btn.grid(row=2, column=2, sticky="ew", pady=4)

        ttk.Label(settings_inner, text="選擇收音麥克風：", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=4)
        self.mic_var = tk.StringVar()
        self.mic_combo = ttk.Combobox(settings_inner, textvariable=self.mic_var, state="readonly", width=44)
        self.mic_combo.grid(row=3, column=1, sticky="ew", padx=(8, 8), pady=4)
        self.refresh_mic_btn = tk.Button(
            settings_inner,
            text="重新偵測裝置",
            command=self.refresh_devices,
            bg="#F3F4F6",
            fg="#374151",
            relief="groove",
            font=("Microsoft JhengHei UI", 9),
            padx=8,
            pady=3,
            cursor="hand2",
        )
        self.refresh_mic_btn.grid(row=3, column=2, sticky="ew", pady=4)

        ttk.Label(settings_inner, text="畫面擷取引擎：", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=4)
        self.engine_var = tk.StringVar()
        self.engine_combo = ttk.Combobox(
            settings_inner,
            textvariable=self.engine_var,
            values=list(self.ENGINE_PRESETS.keys()),
            state="readonly",
            width=44,
        )
        self.engine_combo.grid(row=4, column=1, columnspan=2, sticky="ew", padx=(8, 0), pady=4)

        ttk.Label(settings_inner, text="畫面方向校正：", style="Card.TLabel").grid(row=5, column=0, sticky="w", pady=4)
        self.rotation_var = tk.StringVar()
        self.rotation_combo = ttk.Combobox(
            settings_inner,
            textvariable=self.rotation_var,
            values=list(self.ROTATION_PRESETS.keys()),
            state="readonly",
            width=44,
        )
        self.rotation_combo.grid(row=5, column=1, columnspan=2, sticky="ew", padx=(8, 0), pady=4)

        ttk.Label(settings_inner, text="清晰度與流暢度：", style="Card.TLabel").grid(row=6, column=0, sticky="w", pady=4)
        self.quality_var = tk.StringVar()
        self.quality_combo = ttk.Combobox(
            settings_inner,
            textvariable=self.quality_var,
            values=list(self.QUALITY_PRESETS.keys()),
            state="readonly",
            width=44,
        )
        self.quality_combo.grid(row=6, column=1, columnspan=2, sticky="ew", padx=(8, 0), pady=4)

        ttk.Label(settings_inner, text="影片存檔總目錄：", style="Card.TLabel").grid(row=7, column=0, sticky="w", pady=4)
        self.output_dir_var = tk.StringVar(value=DEFAULT_OUTPUT_ROOT)
        self.output_dir_entry = ttk.Entry(settings_inner, textvariable=self.output_dir_var)
        self.output_dir_entry.grid(row=7, column=1, sticky="ew", padx=(8, 8), pady=4)
        self.browse_btn = tk.Button(
            settings_inner,
            text="變更資料夾",
            command=self.choose_output_dir,
            bg="#F3F4F6",
            fg="#374151",
            relief="groove",
            font=("Microsoft JhengHei UI", 9),
            padx=8,
            pady=3,
            cursor="hand2",
        )
        self.browse_btn.grid(row=7, column=2, sticky="ew", pady=4)

        opts_frame = ttk.Frame(settings_inner, style="Card.TFrame")
        opts_frame.grid(row=8, column=0, columnspan=3, sticky="w", pady=(6, 0))

        self.track_actions_var = tk.BooleanVar(value=True)
        self.track_chk = ttk.Checkbutton(
            opts_frame,
            text="同步記錄滑鼠點擊時間點與視窗名稱（讓老師製作動作截圖更精準）",
            variable=self.track_actions_var,
        )
        self.track_chk.pack(anchor="w", pady=2)

        self.auto_mp4_var = tk.BooleanVar(value=True)
        self.mp4_chk = ttk.Checkbutton(
            opts_frame,
            text="停止錄影後自動無損轉出通用標準影片檔（同時保留原始安全備份檔）",
            variable=self.auto_mp4_var,
        )
        self.mp4_chk.pack(anchor="w", pady=2)

        self.minimize_on_start_var = tk.BooleanVar(value=False)
        self.min_chk = ttk.Checkbutton(
            opts_frame,
            text="開始錄影時自動把本視窗縮小到工作列（若在同顆螢幕操作建議勾選）",
            variable=self.minimize_on_start_var,
        )
        self.min_chk.pack(anchor="w", pady=2)

        settings_inner.columnconfigure(1, weight=1)

        # 卡片二：主控制面板
        control_card = tk.Frame(container, bg="#FFFFFF", bd=1, relief="solid", highlightbackground="#E5E7EB", highlightthickness=1)
        control_card.pack(fill="x", pady=(0, 10))
        control_inner = ttk.Frame(control_card, style="Card.TFrame", padding=14)
        control_inner.pack(fill="x")

        ttk.Label(control_inner, text="二、錄影控制面板", style="Section.TLabel").pack(anchor="w", pady=(0, 8))

        btn_row = ttk.Frame(control_inner, style="Card.TFrame")
        btn_row.pack(fill="x")

        self.quick_test_btn = tk.Button(
            btn_row,
            text="錄前 3 秒快測",
            command=self.run_quick_self_test,
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            font=("Microsoft JhengHei UI", 10, "bold"),
            relief="flat",
            padx=12,
            pady=10,
            cursor="hand2",
        )
        self.quick_test_btn.pack(side="left", padx=(0, 8))

        self.start_btn = tk.Button(
            btn_row,
            text="● 開始長時間錄影",
            command=self.start_recording,
            bg="#DC2626",
            fg="#FFFFFF",
            activebackground="#B91C1C",
            activeforeground="#FFFFFF",
            font=("Microsoft JhengHei UI", 12, "bold"),
            relief="flat",
            padx=16,
            pady=10,
            cursor="hand2",
        )
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.stop_btn = tk.Button(
            btn_row,
            text="■ 停止並存檔",
            command=self.stop_recording,
            bg="#9CA3AF",
            fg="#FFFFFF",
            font=("Microsoft JhengHei UI", 12, "bold"),
            relief="flat",
            padx=16,
            pady=10,
            state="disabled",
            cursor="hand2",
        )
        self.stop_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.marker_btn = tk.Button(
            btn_row,
            text="標記重點",
            command=self.add_manual_marker,
            bg="#D97706",
            fg="#FFFFFF",
            activebackground="#B45309",
            activeforeground="#FFFFFF",
            font=("Microsoft JhengHei UI", 10, "bold"),
            relief="flat",
            padx=12,
            pady=10,
            state="disabled",
            cursor="hand2",
        )
        self.marker_btn.pack(side="left")

        # 卡片三：即時數據監控列
        stats_card = tk.Frame(container, bg="#FFFFFF", bd=1, relief="solid", highlightbackground="#E5E7EB", highlightthickness=1)
        stats_card.pack(fill="x", pady=(0, 10))
        stats_inner = ttk.Frame(stats_card, style="Card.TFrame", padding=12)
        stats_inner.pack(fill="x")

        self.elapsed_var = tk.StringVar(value="00:00:00")
        self.filesize_var = tk.StringVar(value="0.0 百萬位元組")
        self.action_count_var = tk.StringVar(value="0 筆")
        self.disk_free_var = tk.StringVar(value="計算中...")

        stat_items = [
            ("已錄製時間", self.elapsed_var),
            ("目前影片大小", self.filesize_var),
            ("已記錄點擊與標記", self.action_count_var),
            ("硬碟剩餘空間", self.disk_free_var),
        ]
        for idx, (cap, var) in enumerate(stat_items):
            cell = ttk.Frame(stats_inner, style="Card.TFrame")
            cell.grid(row=0, column=idx, sticky="nsew", padx=6)
            ttk.Label(cell, text=cap, style="StatCap.TLabel").pack(anchor="center")
            ttk.Label(cell, textvariable=var, style="StatNum.TLabel").pack(anchor="center", pady=(3, 0))
            stats_inner.columnconfigure(idx, weight=1)

        # 卡片四：狀態訊息與存檔交接區
        footer_card = tk.Frame(container, bg="#FFFFFF", bd=1, relief="solid", highlightbackground="#E5E7EB", highlightthickness=1)
        footer_card.pack(fill="both", expand=True)
        footer_inner = ttk.Frame(footer_card, style="Card.TFrame", padding=14)
        footer_inner.pack(fill="both", expand=True)

        ttk.Label(footer_inner, text="三、錄影進度訊息與交給老師的存檔路徑", style="Section.TLabel").pack(anchor="w", pady=(0, 6))

        self.message_var = tk.StringVar(
            value="第三版已啟用「直立螢幕自動轉正」！現在按藍色「錄前 3 秒快測」即可確認錄出來是正直的直立畫面喔！"
        )
        self.message_label = tk.Label(
            footer_inner,
            textvariable=self.message_var,
            bg="#F8FAFC",
            fg="#1E293B",
            font=("Microsoft JhengHei UI", 10),
            justify="left",
            anchor="w",
            wraplength=720,
            padx=10,
            pady=8,
            relief="groove",
        )
        self.message_label.pack(fill="x", pady=(0, 10))

        path_row = ttk.Frame(footer_inner, style="Card.TFrame")
        path_row.pack(fill="x")
        ttk.Label(path_row, text="最近存檔資料夾：", style="Card.TLabel").pack(side="left")
        self.last_path_var = tk.StringVar(value="尚未進行錄影")
        self.last_path_entry = ttk.Entry(path_row, textvariable=self.last_path_var, state="readonly")
        self.last_path_entry.pack(side="left", fill="x", expand=True, padx=(8, 8))

        self.open_folder_btn = tk.Button(
            path_row,
            text="開啟資料夾",
            command=self.open_last_folder,
            bg="#EFF6FF",
            fg="#1D4ED8",
            relief="groove",
            font=("Microsoft JhengHei UI", 9, "bold"),
            padx=8,
            pady=3,
            cursor="hand2",
        )
        self.open_folder_btn.pack(side="left", padx=(0, 6))

        self.copy_path_btn = tk.Button(
            path_row,
            text="複製路徑交給老師",
            command=self.copy_last_path,
            bg="#ECFDF5",
            fg="#047857",
            relief="groove",
            font=("Microsoft JhengHei UI", 9, "bold"),
            padx=8,
            pady=3,
            cursor="hand2",
        )
        self.copy_path_btn.pack(side="left")

    def _populate_defaults(self):
        mon_labels = [m["label"] for m in self.monitors]
        self.monitor_combo["values"] = mon_labels
        # 預設優先選中主螢幕
        default_mon_idx = 0
        for i, m in enumerate(self.monitors):
            if m["primary"]:
                default_mon_idx = i
                break
        if mon_labels:
            self.monitor_combo.current(default_mon_idx)

        mic_labels = [d["label"] for d in self.microphones]
        self.mic_combo["values"] = mic_labels
        if len(mic_labels) > 1:
            self.mic_combo.current(1)
        elif mic_labels:
            self.mic_combo.current(0)

        self.engine_combo.current(0)
        self.rotation_combo.current(0)
        self.quality_combo.current(0)

        if not self.ffmpeg_path:
            self.message_var.set("警告：找不到本機影音處理核心程式，請先確認影音元件位置後再重新開啟。")
            self.start_btn.config(state="disabled", bg="#9CA3AF")
            self.quick_test_btn.config(state="disabled", bg="#9CA3AF")

    def refresh_devices(self):
        if self.is_recording or self.is_finalizing or self.is_testing:
            return
        self.monitors = detect_monitors()
        self.microphones = detect_microphones(self.ffmpeg_path)
        self._populate_defaults()
        self.message_var.set(f"已重新偵測完成！共找到 {len(self.monitors)} 組螢幕選項、{max(0, len(self.microphones) - 1)} 支麥克風。")

    def choose_output_dir(self):
        if self.is_recording or self.is_finalizing or self.is_testing:
            return
        chosen = filedialog.askdirectory(initialdir=self.output_dir_var.get() or PROJECT_ROOT, title="選擇影片存檔總目錄")
        if chosen:
            self.output_dir_var.set(chosen)
            self._update_disk_space()

    def _get_selected_monitor(self):
        idx = self.monitor_combo.current()
        if 0 <= idx < len(self.monitors):
            return self.monitors[idx]
        return self.monitors[0]

    def _get_selected_mic(self):
        idx = self.mic_combo.current()
        if 0 <= idx < len(self.microphones):
            return self.microphones[idx]
        return self.microphones[0]

    def _get_selected_engine(self):
        return self.ENGINE_PRESETS.get(self.engine_var.get(), "dda")

    def _get_selected_rotation(self):
        return self.ROTATION_PRESETS.get(self.rotation_var.get(), "auto")

    def preview_selected_monitor(self):
        mon = self._get_selected_monitor()
        overlay = tk.Toplevel(self.root)
        overlay.overrideredirect(True)
        overlay.attributes("-topmost", True)
        try:
            overlay.attributes("-alpha", 0.35)
        except Exception:
            pass
        overlay.geometry(f"{mon['w']}x{mon['h']}+{mon['x']}+{mon['y']}")
        overlay.configure(bg="#EF4444")

        frame = tk.Frame(overlay, bg="#111827")
        frame.place(x=14, y=14, width=max(100, mon["w"] - 28), height=max(100, mon["h"] - 28))

        lbl = tk.Label(
            frame,
            text=f"目前準備錄製這顆螢幕\n{mon['label']}",
            bg="#111827",
            fg="#FDE047",
            font=("Microsoft JhengHei UI", 24, "bold"),
        )
        lbl.place(relx=0.5, rely=0.5, anchor="center")

        overlay.after(1800, overlay.destroy)

    def _set_controls_locked(self, locked):
        state = "disabled" if locked else "readonly"
        entry_state = "disabled" if locked else "normal"
        btn_state = "disabled" if locked else "normal"
        self.monitor_combo.config(state=state)
        self.mic_combo.config(state=state)
        self.engine_combo.config(state=state)
        self.rotation_combo.config(state=state)
        self.quality_combo.config(state=state)
        self.task_name_entry.config(state=entry_state)
        self.output_dir_entry.config(state=entry_state)
        self.preview_btn.config(state=btn_state)
        self.refresh_mic_btn.config(state=btn_state)
        self.browse_btn.config(state=btn_state)
        self.track_chk.config(state=btn_state)
        self.mp4_chk.config(state=btn_state)
        self.min_chk.config(state=btn_state)

    def _update_disk_space(self):
        target = self.output_dir_var.get().strip() or DEFAULT_OUTPUT_ROOT
        check_path = target
        while check_path and not os.path.exists(check_path):
            parent = os.path.dirname(check_path)
            if parent == check_path:
                break
            check_path = parent
        try:
            usage = shutil.disk_usage(check_path or PROJECT_ROOT)
            free_gb = usage.free / (1024.0 ** 3)
            self.disk_free_var.set(f"{free_gb:.1f} 吉位元組")
        except Exception:
            self.disk_free_var.set("無法讀取")

    # ---------- 錄前 3 秒快速驗收 ----------

    def run_quick_self_test(self):
        if self.is_recording or self.is_finalizing or self.is_testing:
            return
        mon = self._get_selected_monitor()
        mic = self._get_selected_mic()
        engine = self._get_selected_engine()
        rotation = self._get_selected_rotation()
        if engine == "dda" and mon["device"] == "ALL":
            messagebox.showinfo("提示", "高速硬體複製引擎僅支援單顆螢幕，若要錄全部螢幕全景請改選「相容繪圖引擎」。")
            return

        self.is_testing = True
        self._set_controls_locked(True)
        self.quick_test_btn.config(state="disabled", bg="#9CA3AF")
        self.start_btn.config(state="disabled", bg="#9CA3AF")
        self.status_badge.config(text="● 正在進行 3 秒快測...", bg="#DBEAFE", fg="#1D4ED8")
        self.message_var.set("正在幫你自動實測 3 秒畫面（含方向校正）與麥克風收音，請稍候...")

        threading.Thread(target=self._quick_test_worker, args=(mon, mic, engine, rotation), daemon=True).start()

    def _quick_test_worker(self, mon, mic, engine, rotation):
        output_root = self.output_dir_var.get().strip() or DEFAULT_OUTPUT_ROOT
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        test_dir = os.path.join(output_root, f"{ts}_錄前3秒快測")
        os.makedirs(test_dir, exist_ok=True)
        test_mkv = os.path.join(test_dir, "快測影片.mkv")
        test_log = os.path.join(test_dir, "快測紀錄.log")

        cmd = build_ffmpeg_record_cmd(self.ffmpeg_path, mon, mic, 15, 25, engine, rotation, test_mkv)
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

        with open(test_log, "wb") as lf:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=lf,
                stderr=subprocess.STDOUT,
                creationflags=creationflags,
            )
            time.sleep(3.2)
            if proc.poll() is None:
                try:
                    proc.stdin.write(b"q\n")
                    proc.stdin.flush()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.terminate()

        probe = probe_media_streams(self.ffprobe_path, test_mkv)
        log_text = ""
        try:
            with open(test_log, "r", encoding="utf-8", errors="replace") as f:
                log_text = f.read()
        except Exception:
            pass

        self.root.after(0, lambda: self._on_quick_test_done(test_dir, mic, probe, log_text))

    def _on_quick_test_done(self, test_dir, mic, probe, log_text):
        self.is_testing = False
        self._reset_buttons_to_idle()
        self.last_path_var.set(test_dir)

        need_audio = bool(mic.get("id"))
        video_ok = probe["has_video"] and probe["width"] > 0
        audio_ok = (not need_audio) or probe["has_audio"]

        if video_ok and audio_ok:
            audio_desc = "麥克風收音正常" if need_audio else "純畫面模式"
            shape_desc = "直立畫面" if probe["height"] > probe["width"] else "橫向畫面"
            self.status_badge.config(text="● 快測通過可開錄", bg="#D1FAE5", fg="#047857")
            self.message_var.set(
                f"太棒了！錄前快測全部通過！偵測到清晰「{shape_desc}」（{probe['width']}x{probe['height']}）與「{audio_desc}」，"
                f"快測影片長約 {probe['duration']:.1f} 秒。點右下角「開啟資料夾」就能直接試播確認，沒問題就可按下紅色按鈕開錄囉！"
            )
        else:
            cn_err = translate_ffmpeg_error(log_text)
            self.status_badge.config(text="● 快測未通過", bg="#FEF3C7", fg="#B45309")
            self.message_var.set(f"快測發現異常，先不要正式開錄喔！原因：\n{cn_err}")
            messagebox.showwarning("錄前快測發現問題", cn_err)

    # ---------- 正式長時間錄影 ----------

    def start_recording(self):
        if self.is_recording or self.is_finalizing or self.is_testing:
            return
        if not self.ffmpeg_path or not os.path.isfile(self.ffmpeg_path):
            messagebox.showerror("找不到影音核心", "找不到本機影音處理核心程式，無法啟動錄影。")
            return

        mon = self._get_selected_monitor()
        mic = self._get_selected_mic()
        engine = self._get_selected_engine()
        rotation = self._get_selected_rotation()
        if engine == "dda" and mon["device"] == "ALL":
            messagebox.showinfo("提示", "高速硬體複製引擎僅支援單顆螢幕，若要錄全部螢幕全景請改選「相容繪圖引擎」。")
            return

        output_root = self.output_dir_var.get().strip() or DEFAULT_OUTPUT_ROOT
        try:
            os.makedirs(output_root, exist_ok=True)
        except Exception as e:
            messagebox.showerror("建立資料夾失敗", f"無法建立存檔總目錄：\n{e}")
            return

        preset_key = self.quality_var.get()
        preset = self.QUALITY_PRESETS.get(preset_key, {"fps": 20, "crf": 23})

        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        custom_name = sanitize_name(self.task_name_var.get())
        folder_name = f"{ts}_{custom_name}" if custom_name else f"{ts}_桌面錄影"

        session_dir = os.path.join(output_root, folder_name)
        os.makedirs(session_dir, exist_ok=True)

        self.current_session_dir = session_dir
        self.current_mkv_path = os.path.join(session_dir, "錄影檔_原始安全版.mkv")
        self.current_mp4_path = os.path.join(session_dir, "錄影檔_通用播放版.mp4")
        self.current_action_path = os.path.join(session_dir, "動作與點擊時間點紀錄.json")
        self.current_log_path = os.path.join(session_dir, "錄影執行紀錄.log")
        self.current_selected_monitor = mon
        self.current_selected_mic = mic

        cmd = build_ffmpeg_record_cmd(
            self.ffmpeg_path,
            mon,
            mic,
            preset["fps"],
            preset["crf"],
            engine,
            rotation,
            self.current_mkv_path,
        )

        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            self.log_file_handle = open(self.current_log_path, "wb")
            self.record_process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=self.log_file_handle,
                stderr=subprocess.STDOUT,
                creationflags=creationflags,
            )
        except Exception as e:
            if self.log_file_handle:
                self.log_file_handle.close()
                self.log_file_handle = None
            messagebox.showerror("啟動錄影失敗", f"無法啟動本機影音核心：\n{e}")
            return

        self.record_start_monotonic = time.monotonic()
        self.action_tracker = None
        if self.track_actions_var.get():
            self.action_tracker = ActionTracker(mon, self.record_start_monotonic)
            self.action_tracker.start()

        self.is_recording = True
        self._set_controls_locked(True)
        self.quick_test_btn.config(state="disabled", bg="#9CA3AF")
        self.start_btn.config(state="disabled", bg="#9CA3AF")
        self.stop_btn.config(state="normal", bg="#111827")
        self.marker_btn.config(state="normal" if self.action_tracker else "disabled")
        self.last_path_var.set(self.current_session_dir)
        self.elapsed_var.set("00:00:00")
        self.filesize_var.set("0.0 百萬位元組")
        self.action_count_var.set("0 筆")

        mic_text = mic["display"] if mic.get("id") else "不錄音"
        self.message_var.set(
            f"錄影進行中！正在錄製「{mon['label']}」｜收音來源：「{mic_text}」。資料即時寫入硬碟，錄再久都不會卡住喔！"
        )

        if self.minimize_on_start_var.get():
            self.root.after(600, self.root.iconify)

        self._poll_recording_status()

    def _poll_recording_status(self):
        if not self.is_recording:
            return

        if self.record_process and self.record_process.poll() is not None:
            self._handle_unexpected_exit()
            return

        elapsed = time.monotonic() - self.record_start_monotonic
        self.elapsed_var.set(format_duration(elapsed))

        if os.path.isfile(self.current_mkv_path):
            try:
                sz = os.path.getsize(self.current_mkv_path)
                self.filesize_var.set(format_size_short(sz))
            except Exception:
                pass

        if self.action_tracker:
            self.action_count_var.set(f"{self.action_tracker.count()} 筆")

        self.blink_state = not self.blink_state
        if self.blink_state:
            self.status_badge.config(text="● 正在錄影中", bg="#FEE2E2", fg="#DC2626")
        else:
            self.status_badge.config(text="○ 正在錄影中", bg="#FEF2F2", fg="#B91C1C")

        if int(elapsed) % 10 == 0:
            self._update_disk_space()

        self.root.after(500, self._poll_recording_status)

    def _handle_unexpected_exit(self):
        self.is_recording = False
        if self.action_tracker:
            self.action_tracker.stop()
            self._save_action_log()
        if self.log_file_handle:
            try:
                self.log_file_handle.close()
            except Exception:
                pass
            self.log_file_handle = None

        log_text = ""
        try:
            with open(self.current_log_path, "r", encoding="utf-8", errors="replace") as f:
                log_text = f.read()
        except Exception:
            pass

        cn_err = translate_ffmpeg_error(log_text)
        self.status_badge.config(text="● 錄影異常中止", bg="#FEF3C7", fg="#B45309")
        self.message_var.set(f"錄影已自動保護中止：{cn_err}")
        self._reset_buttons_to_idle()
        messagebox.showwarning("錄影異常中止（已防止白錄）", cn_err)

    def add_manual_marker(self):
        if not self.is_recording or not self.action_tracker:
            return
        self.action_tracker.add_manual_marker("使用者手動標記的重要畫面")
        cnt = self.action_tracker.count()
        self.action_count_var.set(f"{cnt} 筆")
        elapsed = time.monotonic() - self.record_start_monotonic
        self.message_var.set(f"已在 {format_timecode(elapsed)} 插入第 {cnt} 筆重點標記！繼續錄影沒問題。")

    def _save_action_log(self):
        if not self.action_tracker:
            return
        payload = {
            "建立時間": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "錄製螢幕": self.current_selected_monitor,
            "收音麥克風": self.current_selected_mic.get("display", "不錄音") if self.current_selected_mic else "",
            "原始安全影片檔": os.path.basename(self.current_mkv_path),
            "通用標準影片檔": os.path.basename(self.current_mp4_path) if self.auto_mp4_var.get() else "",
            "事件總數": self.action_tracker.count(),
            "事件清單": self.action_tracker.snapshot(),
        }
        try:
            with open(self.current_action_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def stop_recording(self):
        if not self.is_recording or self.is_finalizing:
            return

        self.is_recording = False
        self.is_finalizing = True
        self.stop_btn.config(state="disabled", bg="#9CA3AF")
        self.marker_btn.config(state="disabled")
        self.status_badge.config(text="● 正在安全存檔與封裝...", bg="#DBEAFE", fg="#1D4ED8")
        self.message_var.set("正在把最後幾秒畫面安全寫入硬碟並封裝檔案，請稍等幾秒鐘，不要直接關閉視窗喔...")

        if self.action_tracker:
            self.action_tracker.stop()
            self._save_action_log()

        threading.Thread(target=self._finalize_recording_worker, daemon=True).start()

    def _finalize_recording_worker(self):
        proc = self.record_process
        self.record_process = None

        if proc and proc.poll() is None:
            try:
                if proc.stdin:
                    proc.stdin.write(b"q\n")
                    proc.stdin.flush()
            except Exception:
                pass
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try:
                    proc.terminate()
                    proc.wait(timeout=4)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass

        if self.log_file_handle:
            try:
                self.log_file_handle.close()
            except Exception:
                pass
            self.log_file_handle = None

        mp4_ok = False
        mp4_msg = ""
        if self.auto_mp4_var.get() and os.path.isfile(self.current_mkv_path) and os.path.getsize(self.current_mkv_path) > 0:
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            remux_cmd = [
                self.ffmpeg_path,
                "-y",
                "-hide_banner",
                "-i", self.current_mkv_path,
                "-c", "copy",
                "-movflags", "+faststart",
                self.current_mp4_path,
            ]
            try:
                r = subprocess.run(
                    remux_cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=creationflags,
                    timeout=180,
                )
                if r.returncode == 0 and os.path.isfile(self.current_mp4_path):
                    mp4_ok = True
                else:
                    mp4_msg = "（標準影片封裝未成功，但原始安全影片檔已完整保存！）"
            except Exception:
                mp4_msg = "（標準影片封裝逾時，但原始安全影片檔已完整保存！）"

        check_target = self.current_mp4_path if mp4_ok else self.current_mkv_path
        probe = probe_media_streams(self.ffprobe_path, check_target)
        self.root.after(0, lambda: self._on_finalize_complete(mp4_ok, mp4_msg, probe))

    def _on_finalize_complete(self, mp4_ok, mp4_msg, probe):
        self.is_finalizing = False
        self._reset_buttons_to_idle()
        self._update_disk_space()

        if os.path.isfile(self.current_mkv_path):
            final_size = os.path.getsize(self.current_mp4_path if mp4_ok else self.current_mkv_path)
            self.filesize_var.set(format_size_short(final_size))
            if probe["has_video"]:
                audio_tag = "含麥克風收音" if probe["has_audio"] else "純畫面"
                shape_desc = "直立畫面" if probe["height"] > probe["width"] else "橫向畫面"
                self.status_badge.config(text="● 錄影存檔完成", bg="#D1FAE5", fg="#047857")
                self.message_var.set(
                    f"太棒了！錄影已安全存檔完成（{shape_desc} {probe['width']}x{probe['height']}、{audio_tag}、全長 {probe['duration']:.1f} 秒）。"
                    f"{mp4_msg} 點右下角「複製路徑交給老師」，就可以請老師開始做截圖與文字字幕囉！"
                )
            else:
                self.status_badge.config(text="● 警告：無畫面軌", bg="#FEF3C7", fg="#B45309")
                self.message_var.set("注意：檢查結果顯示這段檔案沒有影像軌，請確認系統沒有開啟防截圖或隱私黑屏後再重錄。")
        else:
            self.status_badge.config(text="● 未產生檔案", bg="#FEF3C7", fg="#B45309")
            self.message_var.set("本次沒有產生有效錄影檔，請檢查存檔資料夾內的執行紀錄。")

    def _reset_buttons_to_idle(self):
        self._set_controls_locked(False)
        self.quick_test_btn.config(state="normal", bg="#2563EB")
        self.start_btn.config(state="normal", bg="#DC2626")
        self.stop_btn.config(state="disabled", bg="#9CA3AF")
        self.marker_btn.config(state="disabled")

    def open_last_folder(self):
        target = self.current_session_dir if os.path.isdir(self.current_session_dir) else self.output_dir_var.get()
        if target and os.path.isdir(target):
            os.startfile(target)
        else:
            messagebox.showinfo("提示", "目前還沒有建立存檔資料夾，請先開始錄影一次喔！")

    def copy_last_path(self):
        target = self.current_session_dir if os.path.isdir(self.current_session_dir) else ""
        if not target:
            messagebox.showinfo("提示", "請先錄製完成一段影片，再複製存檔路徑喔！")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(target)
        self.root.update()
        self.message_var.set(f"已複製本次錄影資料夾路徑！直接貼到對話框給老師即可：\n{target}")

    def on_close(self):
        if self.is_recording:
            ans = messagebox.askyesno("正在錄影中", "目前還在錄影喔！確定要先安全停止錄影並存檔後再關閉視窗嗎？")
            if not ans:
                return
            self.is_recording = False
            if self.action_tracker:
                self.action_tracker.stop()
                self._save_action_log()
            if self.record_process and self.record_process.poll() is None:
                try:
                    if self.record_process.stdin:
                        self.record_process.stdin.write(b"q\n")
                        self.record_process.stdin.flush()
                    self.record_process.wait(timeout=6)
                except Exception:
                    try:
                        self.record_process.terminate()
                    except Exception:
                        pass
            if self.log_file_handle:
                try:
                    self.log_file_handle.close()
                except Exception:
                    pass
        elif self.is_finalizing or self.is_testing:
            messagebox.showinfo("請稍候", "正在進行檔案封裝或 3 秒快測，請等幾秒完成再關閉喔！")
            return

        self.root.destroy()


def main():
    os.makedirs(DEFAULT_OUTPUT_ROOT, exist_ok=True)
    root = tk.Tk()
    app = ScreenRecorderApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
