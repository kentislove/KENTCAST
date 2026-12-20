# Offline Models & FFmpeg Manual Setup / 離線語音模型與影音核心手動設定指南

KentCast 採 **100% 離線自主管理設計**：不會在背景偷下載大型檔案，由您手動放入模型與影音核心，確保企業內網與硬碟空間完全自主。

---

## 1. FFmpeg（影音處理核心）

1. 前往官方建置站下載 Windows 精簡版（`ffmpeg-release-essentials.zip`）：  
   https://www.gyan.dev/ffmpeg/builds/
2. 解壓縮後，將 `bin` 內的 `ffmpeg.exe` 與 `ffprobe.exe` 放至任意資料夾（例如 `ffmpeg_bin/`）。
3. 開啟 **KentCast → 設定（Setup）**，手動指定 `ffmpeg.exe` 路徑並儲存。

---

## 2. Offline Faster-Whisper Models（離線語音辨識模型）

請依您的電腦硬體挑選適合的 CTranslate2 格式模型（來源：Hugging Face `Systran/faster-whisper-*`）：

| 模型資料夾名稱 | 硬碟大小 | 適用硬體建議 | 特色說明 |
| :--- | :---: | :--- | :--- |
| `large-v3` | ~2.9 GB | **具獨立顯示卡（建議 6GB VRAM 以上）** | 中文與專業術語準確度最高（首選） |
| `medium` | ~1.4 GB | 獨顯或中高階處理器 | 體積減半、長片處理速度加倍 |
| `small` | ~460 MB | **一般文書筆電（無獨顯）** | 輕量流暢、省電不卡頓 |
| `base` | ~140 MB | 測試與極輕量環境 | 速度最快，適合功能試跑 |

### 放置結構範例

```text
your_models_folder/
├─ large-v3/
│  ├─ config.json
│  ├─ model.bin
│  ├─ tokenizer.json
│  └─ vocabulary.json
└─ small/
   └─ ...
```

放入後，打開 **KentCast → 設定（Setup）**，於「語音模型資料夾」指定 `your_models_folder` 並儲存即可立即使用。

---

## 3. Optional Vision AI Refinement / 選配視覺大腦精修

預設為 **純本地免費模式（Local Free）**，無須任何 API 金鑰即可完整運作。  
若希望自動辨識截圖中的細小按鈕文字，可於 **設定（Setup）** 切換：

- **Local Vision (Ollama)**：安裝本地視覺模型（例如 `qwen2.5vl:7b`），完全離線看圖精修。
- **Gemini API Key**：貼入您個人的 Google Gemini API 金鑰（推薦 `gemini-2.5-flash`）。
- **Claude API Key**：貼入您個人的 Anthropic Claude API 金鑰（推薦 `claude-sonnet-4-20250514`）。

> 所有金鑰僅儲存於本機 `config/settings.local.json`，已列入 `.gitignore` 永不上傳。
