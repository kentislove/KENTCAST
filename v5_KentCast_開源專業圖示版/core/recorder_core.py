# -*- coding: utf-8 -*-
"""
KentCast 桌面錄影核心模組
功能：多螢幕實體像素與旋轉角偵測、直立螢幕自動轉正、麥克風系統識別碼綁定、
防斷電即時寫入、無損封裝與低耗能滑鼠點擊追蹤。
"""

import ctypes
from ctypes import wintypes
import json
import os
import re
import shutil
import subprocess
import threading
import time


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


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
    ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(RECT), wintypes.LPARAM
)
user32.EnumDisplayMonitors.argtypes = [
    wintypes.HDC, ctypes.POINTER(RECT), MONITORENUMPROC, wintypes.LPARAM
]
user32.EnumDisplayMonitors.restype = wintypes.BOOL


def make_even(n):
    return n if n % 2 == 0 else max(2, n - 1)


def find_ffprobe(ffmpeg_path):
    if ffmpeg_path:
        sibling = os.path.join(os.path.dirname(ffmpeg_path), "ffprobe.exe")
        if os.path.isfile(sibling):
            return sibling
    return shutil.which("ffprobe") or ""


def get_display_orientation(device_name):
    try:
        dm = DEVMODEW()
        dm.dmSize = ctypes.sizeof(DEVMODEW)
        if user32.EnumDisplaySettingsW(device_name, 0xFFFFFFFF, ctypes.byref(dm)):
            return int(dm.dmDisplayOrientation)
    except Exception:
        pass
    return 0


def detect_monitors(lang="zh-TW"):
    raw_list = []

    def callback(h_monitor, hdc, lprc, dw_data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if user32.GetMonitorInfoW(h_monitor, ctypes.byref(info)):
            r = info.rcMonitor
            raw_list.append({
                "device": info.szDevice,
                "primary": bool(info.dwFlags & 1),
                "x": int(r.left),
                "y": int(r.top),
                "w": make_even(int(r.right - r.left)),
                "h": make_even(int(r.bottom - r.top)),
                "orientation": get_display_orientation(info.szDevice),
                "enum_idx": len(raw_list),
            })
        return 1

    user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(callback), 0)
    if not raw_list:
        raw_list.append({
            "device": "PRIMARY",
            "primary": True,
            "x": 0,
            "y": 0,
            "w": make_even(user32.GetSystemMetrics(0)),
            "h": make_even(user32.GetSystemMetrics(1)),
            "orientation": 0,
            "enum_idx": 0,
        })

    raw_list.sort(key=lambda m: (m["x"], m["y"]))
    results = []
    for idx, m in enumerate(raw_list, start=1):
        is_en = (lang == "en")
        if is_en:
            orient = "Landscape" if m["w"] >= m["h"] else "Portrait"
            tag = "Primary" if m["primary"] else ("Left" if m["x"] < 0 else ("Right" if m["x"] > 0 else f"Display {idx}"))
            rot = " · Auto-Rotate" if m["orientation"] in (1, 2, 3) else ""
            label = f"Display {idx} ({tag} · {orient} {m['w']}×{m['h']}{rot})"
        else:
            orient = "橫式" if m["w"] >= m["h"] else "直式"
            tag = "主螢幕" if m["primary"] else ("左側" if m["x"] < 0 else ("右側" if m["x"] > 0 else f"副螢幕 {idx}"))
            rot = "｜自動轉正" if m["orientation"] in (1, 2, 3) else ""
            label = f"螢幕 {idx}（{tag}｜{orient} {m['w']}×{m['h']}{rot}）"
        mc = dict(m)
        mc["label"] = label
        results.append(mc)

    if len(raw_list) > 1:
        min_x = min(m["x"] for m in raw_list)
        min_y = min(m["y"] for m in raw_list)
        max_x = max(m["x"] + m["w"] for m in raw_list)
        max_y = max(m["y"] + m["h"] for m in raw_list)
        all_w = make_even(max_x - min_x)
        all_h = make_even(max_y - min_y)
        lbl = f"All Displays ({all_w}×{all_h})" if lang == "en" else f"全部螢幕全景（{all_w}×{all_h}）"
        results.append({
            "device": "ALL",
            "primary": False,
            "x": min_x,
            "y": min_y,
            "w": all_w,
            "h": all_h,
            "orientation": 0,
            "enum_idx": 0,
            "label": lbl,
        })
    return results


def detect_microphones(ffmpeg_path, lang="zh-TW"):
    mute_lbl = "Mute (Video Only)" if lang == "en" else "不錄音（僅錄畫面）"
    devices = [{"label": mute_lbl, "id": "", "display": ""}]
    if not ffmpeg_path or not os.path.isfile(ffmpeg_path):
        return devices
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        proc = subprocess.run(
            [ffmpeg_path, "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=creationflags, timeout=10,
        )
        text = proc.stderr.decode("utf-8", errors="replace")
    except Exception:
        return devices

    last_idx = None
    for line in text.splitlines():
        m_dev = re.search(r'"([^"]+)"\s*\(audio\)', line)
        if m_dev:
            name = m_dev.group(1).strip()
            devices.append({"label": name, "id": name, "display": name})
            last_idx = len(devices) - 1
            continue
        if last_idx is not None:
            m_alt = re.search(r'Alternative name\s+"([^"]+)"', line)
            if m_alt:
                devices[last_idx]["id"] = m_alt.group(1).strip()
                last_idx = None
    return devices


def resolve_rotation_filter(mon, engine_mode, rotation_mode):
    if rotation_mode == "none":
        return ""
    if rotation_mode == "ccw90":
        return "transpose=2"
    if rotation_mode == "cw90":
        return "transpose=1"
    if rotation_mode == "rot180":
        return "hflip,vflip"
    if engine_mode == "dda":
        orient = int(mon.get("orientation", 0))
        if orient == 3:
            return "transpose=2"
        if orient == 1:
            return "transpose=1"
        if orient == 2:
            return "hflip,vflip"
    return ""


def build_record_cmd(ffmpeg_path, mon, mic, fps, crf, engine_mode, rotation_mode, out_mkv_path):
    has_mic = bool(mic.get("id"))
    use_dda = (engine_mode == "dda") and (mon["device"] != "ALL")
    rot_filter = resolve_rotation_filter(mon, "dda" if use_dda else "gdi", rotation_mode)
    cmd = [ffmpeg_path, "-y", "-hide_banner"]

    if use_dda:
        dda_idx = mon.get("enum_idx", 0)
        if has_mic:
            cmd.extend(["-thread_queue_size", "1024", "-f", "dshow", "-rtbufsize", "128M", "-i", f"audio={mic['id']}"])
        chain = f"ddagrab=output_idx={dda_idx}:framerate={fps}:draw_mouse=1,hwdownload,format=bgra"
        if rot_filter:
            chain += f",{rot_filter}"
        chain += ",format=yuv420p[vout]"
        cmd.extend(["-filter_complex", chain, "-map", "[vout]"])
        if has_mic:
            cmd.extend(["-map", "0:a:0"])
    else:
        cmd.extend([
            "-thread_queue_size", "1024", "-f", "gdigrab",
            "-framerate", str(fps), "-draw_mouse", "1",
            "-offset_x", str(mon["x"]), "-offset_y", str(mon["y"]),
            "-video_size", f"{mon['w']}x{mon['h']}", "-i", "desktop",
        ])
        if has_mic:
            cmd.extend(["-thread_queue_size", "1024", "-f", "dshow", "-rtbufsize", "128M", "-i", f"audio={mic['id']}"])
        cmd.extend(["-map", "0:v:0"])
        if has_mic:
            cmd.extend(["-map", "1:a:0"])
        if rot_filter:
            cmd.extend(["-vf", rot_filter])

    cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p", "-g", str(fps * 2)])
    if has_mic:
        cmd.extend(["-c:a", "aac", "-b:a", "128k", "-ac", "1", "-ar", "44100", "-af", "aresample=async=1"])
    cmd.append(out_mkv_path)
    return cmd


def probe_media_streams(ffprobe_path, file_path):
    if not ffprobe_path or not os.path.isfile(ffprobe_path) or not os.path.isfile(file_path):
        return {"has_video": False, "has_audio": False, "width": 0, "height": 0, "duration": 0.0}
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        res = subprocess.run(
            [ffprobe_path, "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "json", file_path],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=creationflags, timeout=15,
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
        pass
    return info


def translate_ffmpeg_error(log_text, lang="zh-TW"):
    lower = log_text.lower()
    if "failed to capture image (error 5)" in lower or "desktop duplication access denied" in lower or "operation not permitted" in lower:
        if lang == "en":
            return "Screen capture access denied. Disable remote privacy screen / anti-capture protection, or switch capture engine."
        return "系統拒絕存取螢幕畫面！請關閉遠端隱私黑屏、檢查防毒防截圖，或切換另一種擷取引擎再試。"
    if "could not find audio only device" in lower or ("i/o error" in lower and "dshow" in lower):
        return "Microphone device unavailable or in exclusive use." if lang == "en" else "找不到指定的麥克風，或正被其他軟體獨佔中。"
    if "no space left on device" in lower:
        return "Insufficient disk space." if lang == "en" else "硬碟剩餘空間不足，請先清理或更換存檔目錄。"
    return "Recording error — check session log for details." if lang == "en" else "錄影過程發生異常，完整細節已存於執行紀錄檔。"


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
    return f"{total // 3600:02d}:{(total % 3600) // 60:02d}:{total % 60:02d}"


def format_timecode(seconds):
    s = max(0.0, float(seconds))
    hrs = int(s // 3600)
    mins = int((s % 3600) // 60)
    secs = s % 60
    return f"{hrs:02d}:{mins:02d}:{secs:05.2f}" if hrs > 0 else f"{mins:02d}:{secs:05.2f}"


def format_size_short(size_bytes, lang="zh-TW"):
    mb = max(0.0, size_bytes) / (1024.0 * 1024.0)
    if lang == "en":
        return f"{mb / 1024.0:.2f} GB" if mb >= 1024.0 else f"{mb:.1f} MB"
    return f"{mb / 1024.0:.2f} 吉位元組" if mb >= 1024.0 else f"{mb:.1f} 百萬位元組"


def sanitize_name(name):
    return re.sub(r'[\\/:*?"<>|]+', "_", name.strip())[:40]


class ActionTracker:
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
        self._append_event("手動重點標記", elapsed, x, y, get_active_window_title(), note)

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
                self._append_event("滑鼠左鍵點擊", elapsed, x, y, get_active_window_title())
            if right_now and not prev_right:
                x, y = get_cursor_pos()
                self._append_event("滑鼠右鍵點擊", elapsed, x, y, get_active_window_title())
            prev_left = left_now
            prev_right = right_now
            time.sleep(0.03)
