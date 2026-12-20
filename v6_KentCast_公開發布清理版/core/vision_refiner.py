# -*- coding: utf-8 -*-
"""
KentCast 視覺大腦精修引擎（零額外 SDK 依賴，純標準 HTTP 請求）
支援四種模式：
- local  : 純本地免費（不發任何網路請求）
- ollama : 本機視覺模型服務（離線看圖認字）
- gemini : 雲端雙子星視覺模型（使用使用者個人 API 金鑰）
- claude : 雲端克勞德視覺模型（使用使用者個人 API 金鑰）
"""

import base64
import json
import os
import re
import urllib.error
import urllib.request


def _b64_image(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def _http_post_json(url, payload, headers=None, timeout=60):
    data = json.dumps(payload).encode("utf-8")
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _http_get_json(url, headers=None, timeout=15):
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def test_connection(cfg, lang="zh-TW"):
    provider = cfg.get("vision_provider", "local")
    if provider == "local":
        return True, ("Local Free mode active — no API key needed." if lang == "en" else "目前為純本地免費模式，無須任何金鑰即可離線使用。")

    if provider == "ollama":
        url = (cfg.get("ollama_url") or "http://127.0.0.1:11434").rstrip("/")
        try:
            data = _http_get_json(f"{url}/api/tags", timeout=8)
            cnt = len(data.get("models", []))
            return True, (f"Connected! Found {cnt} local models." if lang == "en" else f"連線成功！偵測到 {cnt} 個本機視覺模型。")
        except Exception as e:
            return False, (f"Cannot reach local service: {e}" if lang == "en" else f"無法連上本機視覺服務，請確認服務是否已啟動。（{type(e).__name__}）")

    if provider == "gemini":
        key = (cfg.get("gemini_api_key") or "").strip()
        model = (cfg.get("gemini_model") or "gemini-2.5-flash").strip()
        if not key:
            return False, ("Please enter your Gemini API key first." if lang == "en" else "請先填入雙子星雲端金鑰再測試。")
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            res = _http_post_json(url, {"contents": [{"parts": [{"text": "Reply OK only."}]}]}, timeout=20)
            if res.get("candidates"):
                return True, ("Gemini API key verified!" if lang == "en" else "雙子星雲端金鑰驗證成功！可隨時啟用看圖精修。")
            return False, ("Empty response from Gemini." if lang == "en" else "雲端未回傳有效內容，請檢查模型名稱。")
        except urllib.error.HTTPError as e:
            return False, (f"Gemini HTTP {e.code} — check key or quota." if lang == "en" else f"金鑰驗證失敗（狀態碼 {e.code}），請確認金鑰是否正確或額度足夠。")
        except Exception as e:
            return False, (f"Connection failed: {e}" if lang == "en" else f"連線失敗，請檢查網路狀態。（{type(e).__name__}）")

    if provider == "claude":
        key = (cfg.get("claude_api_key") or "").strip()
        model = (cfg.get("claude_model") or "claude-sonnet-4-20250514").strip()
        if not key:
            return False, ("Please enter your Claude API key first." if lang == "en" else "請先填入克勞德雲端金鑰再測試。")
        try:
            res = _http_post_json(
                "https://api.anthropic.com/v1/messages",
                {"model": model, "max_tokens": 16, "messages": [{"role": "user", "content": "Reply OK only."}]},
                headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                timeout=20,
            )
            if res.get("content"):
                return True, ("Claude API key verified!" if lang == "en" else "克勞德雲端金鑰驗證成功！可隨時啟用看圖精修。")
            return False, ("Empty response from Claude." if lang == "en" else "雲端未回傳有效內容，請檢查模型名稱。")
        except urllib.error.HTTPError as e:
            return False, (f"Claude HTTP {e.code} — check key or quota." if lang == "en" else f"金鑰驗證失敗（狀態碼 {e.code}），請確認金鑰或模型名稱。")
        except Exception as e:
            return False, (f"Connection failed: {e}" if lang == "en" else f"連線失敗，請檢查網路狀態。（{type(e).__name__}）")

    return False, "未知的大腦模式"


def _extract_json_array(text):
    m = re.search(r"\[[\s\S]*\]", text or "")
    if not m:
        return []
    try:
        return json.loads(m.group(0))
    except Exception:
        return []


def _call_vision_model(cfg, sheet_path, prompt_text):
    provider = cfg.get("vision_provider", "local")
    b64 = _b64_image(sheet_path)

    if provider == "gemini":
        key = (cfg.get("gemini_api_key") or "").strip()
        model = (cfg.get("gemini_model") or "gemini-2.5-flash").strip()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt_text},
                    {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
                ]
            }],
            "generationConfig": {"temperature": 0.2},
        }
        res = _http_post_json(url, payload, timeout=90)
        parts = res.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in parts)

    if provider == "claude":
        key = (cfg.get("claude_api_key") or "").strip()
        model = (cfg.get("claude_model") or "claude-sonnet-4-20250514").strip()
        payload = {
            "model": model,
            "max_tokens": 2048,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64}},
                    {"type": "text", "text": prompt_text},
                ],
            }],
        }
        res = _http_post_json(
            "https://api.anthropic.com/v1/messages",
            payload,
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            timeout=90,
        )
        return "".join(b.get("text", "") for b in res.get("content", []) if b.get("type") == "text")

    if provider == "ollama":
        url = (cfg.get("ollama_url") or "http://127.0.0.1:11434").rstrip("/") + "/api/chat"
        model = (cfg.get("ollama_model") or "qwen2.5vl:7b").strip()
        payload = {
            "model": model,
            "stream": False,
            "messages": [{"role": "user", "content": prompt_text, "images": [b64]}],
        }
        res = _http_post_json(url, payload, timeout=180)
        return res.get("message", {}).get("content", "")

    return ""


def refine_steps_with_vision(cfg, steps, sheet_paths, log_cb, progress_cb, cancel_event):
    """將每張 6 格高清紅圈拼圖送給視覺大腦，批次寫出精準按鈕名稱與步驟說明"""
    provider = cfg.get("vision_provider", "local")
    if provider == "local" or not sheet_paths:
        return steps

    per_sheet = 6
    total_sheets = len(sheet_paths)
    log_cb(f"已啟用視覺大腦（{provider}），準備批次精修 {total_sheets} 張高清拼圖（共 {len(steps)} 步）...")

    step_by_id = {st["步驟編號"]: st for st in steps}

    for s_idx, spath in enumerate(sheet_paths, start=1):
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("使用者已中止分析流程。")
        batch = steps[(s_idx - 1) * per_sheet: s_idx * per_sheet]
        brief_lines = [
            f"步驟 {st['步驟編號']} ({st['截圖時間點']}) 語音：{st.get('校對語音') or st.get('語音逐字稿') or '無'}"
            for st in batch
        ]
        prompt = (
            "你是一位專業的軟體操作手冊編輯。這張拼圖包含最多 6 張帶有紅色圓圈標記的軟體操作截圖，每張左上角都有「步驟 XX」編號。\n"
            "請仔細閱讀每一張圖中紅圈標記所點選的實際按鈕、頁籤、選單或欄位文字，結合以下語音內容，\n"
            "只回傳一個純 JSON 陣列（不要多餘前言），每個物件包含：\n"
            '{"step": 步驟數字, "title": "精煉繁體中文標題(16字內)", "action": "一句清楚描述點擊了哪個按鈕/欄位與目的的繁體中文操作說明", "speech": "順修過同音專有名詞的繁體中文語音(若原無語音則回傳空字串)"}\n\n'
            "本張拼圖對應步驟資訊：\n" + "\n".join(brief_lines)
        )
        try:
            raw_reply = _call_vision_model(cfg, spath, prompt)
            items = _extract_json_array(raw_reply)
            updated = 0
            for item in items:
                sid = int(item.get("step", 0))
                if sid in step_by_id:
                    if item.get("title"):
                        step_by_id[sid]["步驟標題"] = str(item["title"]).strip()
                    if item.get("action"):
                        step_by_id[sid]["動作說明"] = str(item["action"]).strip()
                    if item.get("speech") and step_by_id[sid].get("校對語音"):
                        step_by_id[sid]["校對語音"] = str(item["speech"]).strip()
                    updated += 1
            log_cb(f"視覺大腦完成第 {s_idx}/{total_sheets} 張拼圖精修（更新 {updated} 步）。")
        except Exception as e:
            log_cb(f"第 {s_idx} 張拼圖視覺精修略過（保留本地自動解說）：{type(e).__name__}")

        progress_cb(86 + int((s_idx / max(1, total_sheets)) * 8), f"視覺大腦看圖精修中（{s_idx} / {total_sheets}）...")

    return steps
