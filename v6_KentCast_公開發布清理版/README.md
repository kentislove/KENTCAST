# KentCast

**Offline-first screen recorder, click-ring annotator, local speech transcriber & interactive guide generator.**  
**離線優先的長時間螢幕錄影、紅圈點擊標註、本機語音字幕與互動圖文操作手冊產生器。**

---

## Highlights / 核心特色

- **Crash-Safe Long Recording**：直接串流寫入硬碟（MKV），停止後無損快速封裝為標準 MP4，錄製數小時也不耗記憶體。
- **Portrait & Multi-Display Native**：自動偵測多螢幕實體解析度與系統旋轉角度（270° / 90° / 180° 直立螢幕自動轉正），附紅框閃爍預覽與 3 秒快測。
- **Click-Track & Seal-Red Ring Annotation**：背景低耗能記錄滑鼠點擊時間與座標，分析時同時保留乾淨原圖並自動繪製醒目朱紅標記與步驟編號。
- **Offline Local STT + Custom Glossary**：手動指定本機 Faster-Whisper 離線模型，支援 GPU 加速與個人專有名詞自動校對詞庫，公司機密絕不外流。
- **Local ⇄ Cloud Vision AI Switch**：預設純本地免費免金鑰；亦支援一鍵切換本地視覺服務（Ollama）或個人 **Gemini / Claude API Key** 自動看圖撰寫按鈕級操作腳本。
- **Interactive HTML Guide + Plain-Text Log + SRT**：一次產出可搜尋、可切換原圖／紅圈、可列印的互動式網頁手冊、Markdown 文件、純文字劇本紀錄檔與標準 SRT 字幕檔。
- **Bilingual Minimal Icon UI**：繁體中文 ⇄ English 一鍵即時切換，極簡向量圖示化介面。

---

## Quick Start / 快速啟動

```bash
pip install -r requirements.txt
python kentcast_app.py
```

Windows 使用者亦可直接雙擊 `啟動_KentCast.bat`。  
中文圖文安裝教學 / Step-by-step guide (zh-TW)：https://kentware.com/kentcast/  
首次使用離線語音模型與 FFmpeg，請參考手動設定指南：[docs/MODELS_SETUP.md](docs/MODELS_SETUP.md)。

---

## Local Model Recommendations / 本地模型選用建議

- **GPU PC（獨立顯示卡）**：優先選 `large-v3`，中文口語與專業詞彙最精準。
- **Long Sessions（超長錄影求快）**：選 `medium`，速度與精準度最平衡。
- **CPU Laptop（無獨顯筆電）**：選 `small`，輕量流暢不卡頓。

---

## Privacy & Security / 隱私與金鑰安全

- 個人路徑設定、API 金鑰與公司專屬詞庫皆儲存在 `config/*.local.json`，已全面加入 `.gitignore`。
- 未切換至雲端視覺模式時，**零網路請求、百分之百離線執行**。

## License

MIT License — see [LICENSE](LICENSE).
