# -*- coding: utf-8 -*-
"""
KentCast 本機設定與個人詞庫管理器
設計原則：
- 公開版僅包含 config/settings.example.json 與 custom_terms.example.json
- 使用者的個人路徑、API 金鑰與公司詞庫全部存入 settings.local.json / custom_terms.local.json
- 所有 *.local.json 均已列入 .gitignore，確保絕不會外流至公開開源平台
"""

import json
import os
import shutil

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_ROOT = os.path.dirname(CORE_DIR)
CONFIG_DIR = os.path.join(APP_ROOT, "config")
EXAMPLE_SETTINGS_PATH = os.path.join(CONFIG_DIR, "settings.example.json")
LOCAL_SETTINGS_PATH = os.path.join(CONFIG_DIR, "settings.local.json")
EXAMPLE_TERMS_PATH = os.path.join(CONFIG_DIR, "custom_terms.example.json")
LOCAL_TERMS_PATH = os.path.join(CONFIG_DIR, "custom_terms.local.json")


def _default_recordings_dir():
    parent = os.path.dirname(APP_ROOT)
    shared = os.path.join(parent, "recordings")
    if os.path.isdir(shared):
        return shared
    return os.path.join(APP_ROOT, "recordings")


def _auto_detect_ffmpeg():
    sys_ff = shutil.which("ffmpeg")
    if sys_ff and os.path.isfile(sys_ff):
        return sys_ff
    for cand in [
        os.path.join(APP_ROOT, "ffmpeg_bin", "ffmpeg.exe"),
        os.path.join(APP_ROOT, "ffmpeg.exe"),
        r"F:\STUDIO0808\ffmpeg_bin\ffmpeg.exe",
    ]:
        if os.path.isfile(cand):
            return cand
    return ""


def _auto_detect_models_dir():
    for cand in [
        os.path.join(APP_ROOT, "models"),
        r"F:\STUDIO0808\models",
    ]:
        if os.path.isdir(cand):
            return cand
    return os.path.join(APP_ROOT, "models")


def load_settings():
    base = {
        "language": "zh-TW",
        "ffmpeg_path": "",
        "models_dir": "",
        "recordings_dir": "",
        "vision_provider": "local",
        "gemini_api_key": "",
        "gemini_model": "gemini-2.5-flash",
        "claude_api_key": "",
        "claude_model": "claude-sonnet-4-20250514",
        "ollama_url": "http://127.0.0.1:11434",
        "ollama_model": "qwen2.5vl:7b",
    }
    if os.path.isfile(EXAMPLE_SETTINGS_PATH):
        try:
            with open(EXAMPLE_SETTINGS_PATH, "r", encoding="utf-8") as f:
                base.update(json.load(f))
        except Exception:
            pass
    if os.path.isfile(LOCAL_SETTINGS_PATH):
        try:
            with open(LOCAL_SETTINGS_PATH, "r", encoding="utf-8") as f:
                base.update(json.load(f))
        except Exception:
            pass

    if not base.get("ffmpeg_path") or not os.path.isfile(base["ffmpeg_path"]):
        base["ffmpeg_path"] = _auto_detect_ffmpeg()
    if not base.get("models_dir") or not os.path.isdir(base["models_dir"]):
        base["models_dir"] = _auto_detect_models_dir()
    if not base.get("recordings_dir"):
        base["recordings_dir"] = _default_recordings_dir()
    return base


def save_settings(cfg):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(LOCAL_SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def load_custom_terms():
    path = LOCAL_TERMS_PATH if os.path.isfile(LOCAL_TERMS_PATH) else EXAMPLE_TERMS_PATH
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [(str(a), str(b)) for a, b in data.get("詞庫", []) if isinstance(a, str) and a.strip()]
    except Exception:
        return []


def save_custom_terms(pairs):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    payload = {
        "說明": "個人本機詞庫（已排除上傳開源平台）",
        "詞庫": [[a, b] for a, b in pairs if a.strip()],
    }
    with open(LOCAL_TERMS_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
