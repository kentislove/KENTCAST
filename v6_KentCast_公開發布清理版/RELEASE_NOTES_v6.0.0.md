## KentCast v6.0.0 (Windows x64 Standalone EXE)

**離線優先的長時間螢幕錄影、紅圈點擊標註、本機語音字幕與互動圖文操作手冊產生器。**  
**Offline-first screen recorder, click-ring annotator, local speech transcriber & interactive guide generator.**

---

### Download / 下載安裝

- **`KentCast_v6.0.0_Windows_x64.exe`**（免安裝單一執行檔，雙擊即可開啟；內含完整圖形介面與離線語音／影像處理套件）
- **`SHA256SUMS.txt`**（檔案完整性驗證碼）

> **Windows SmartScreen 提示說明**：因開源專案尚未購買商業程式碼簽章憑證，首次雙擊若出現 Windows 保護提示，請點選「其他資訊 → 仍要執行」，或透過 `SHA256SUMS.txt` 核對雜湊值。

---

### Quick Setup / 首次使用設定

1. 下載 `KentCast_v6.0.0_Windows_x64.exe` 放到任意獨立資料夾中並雙擊啟動。
2. 首次開啟後前往左側「設定（Setup）」頁，手動指定本機 `ffmpeg.exe` 與離線 Faster-Whisper 模型資料夾（詳細步驟請見 [`docs/MODELS_SETUP.md`](https://github.com/kentislove/KENTCAST/blob/main/v6_KentCast_%E5%85%AC%E9%96%8B%E7%99%BC%E5%B8%83%E6%B8%85%E7%90%86%E7%89%88/docs/MODELS_SETUP.md)）。
3. 個人設定與選配雲端金鑰僅儲存於執行檔旁的 `config/settings.local.json`，100% 留存於您的本機硬碟。

---

### Highlights / 核心特色

- **防斷電長時間錄影**：即時寫入硬碟（MKV），停止後無損快速封裝為標準 MP4。
- **多螢幕與直立螢幕自動轉正**：支援多螢幕實體像素偵測、紅框閃爍預覽、270°/90°/180° 直立螢幕自動轉正與錄前 3 秒快測。
- **滑鼠點擊軌跡＋朱紅圓圈標註**：同時保留乾淨原圖與自動繪製點擊紅圈標註圖。
- **本地離線語音＋自訂詞庫**：支援本機 Faster-Whisper（具獨立顯示卡推薦 `large-v3`；一般筆電推薦 `small`）與專有名詞自動校對詞庫。
- **本地 ⇄ 雲端視覺大腦切換**：預設純本地免費免金鑰；亦支援本地視覺服務（Ollama）或個人 Gemini / Claude API Key 看圖精修。
- **繁體中文 ⇄ English 即時切換**：頂部一鍵切換雙語極簡向量圖示介面。

---

### Checksum / 驗證碼

```text
e575f3d1062eb9a243e9bb588d7a9de6d3c78f457a4caf60c4a97e7dc4fdac27  KentCast_v6.0.0_Windows_x64.exe
```

中文介紹頁：https://kentware.com/kentcast/
