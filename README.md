# KentCast

**Offline-first long-session screen recorder that turns your recording into an illustrated step-by-step guide, transcript and SRT subtitles.**
**離線優先的 Windows 長時間螢幕錄影工具：錄完一鍵產出紅圈標註截圖、互動圖文操作手冊、逐字稿與 SRT 字幕。**

- 中文圖文安裝教學 / Guide (zh-TW)：https://kentware.com/kentcast/
- 開發：太盛昌資訊服務有限公司（KentWare）https://kentware.com/

![KentCast 錄影頁](v6_KentCast_公開發布清理版/_ui_preview/01_錄影工作台_繁中.png)

---

## 最新版本 / Latest

**請使用 `v6_KentCast_公開發布清理版`（6.0.0）。** 詳細說明見 [該資料夾的 README](v6_KentCast_公開發布清理版/README.md)。

```bash
cd v6_KentCast_公開發布清理版
pip install -r requirements.txt
python kentcast_app.py
```

Windows 使用者裝好套件後，也可以直接雙擊最上層的 `啟動錄影小工具.bat`。
FFmpeg 與離線語音模型請依 [docs/MODELS_SETUP.md](v6_KentCast_公開發布清理版/docs/MODELS_SETUP.md) 手動放入。

需求：Windows 10／11 64 位元、Python 3.12。

---

## 資料夾說明 / Repository layout

| 資料夾 | 說明 |
|---|---|
| `v6_KentCast_公開發布清理版` | **現行版本**：PySide6 介面、錄影／產出／詞庫／設定四頁、繁中⇄英文切換 |
| `v5_KentCast_開源專業圖示版` | 第五版（KentCast 品牌與圖示化介面） |
| `v4_錄影與一鍵圖文字幕分析整合版` | 第四版：錄影與一鍵分析整合（Tkinter） |
| `v3_直立螢幕自動轉正與預設硬體引擎版` | 第三版：直立螢幕自動轉正 |
| `v2_強制影像軌防護與雙引擎擷取版` | 第二版：強制影像軌、gdigrab／ddagrab 雙引擎、3 秒快測 |
| `v1_單機長時間錄影初版` | 第一版：多螢幕偵測、邊錄邊寫硬碟、點擊追蹤 |
| `影片分析與圖文字幕工具_v1`、`_v2` | 早期獨立的影片分析腳本 |

舊版本保留作為開發歷程參考；部分含示範資料的檔案沒有公開，因此 v4 與早期分析腳本無法直接執行，請使用 v6。

## 隱私 / Privacy

- 預設純本地模式，不連網；只有自行切換雲端 Gemini／Claude 並填入自己的 API 金鑰時，才會把截圖送到該服務。
- 個人設定、API 金鑰與專有名詞詞庫存在 `config/*.local.json`，已列入 `.gitignore`。

## License

MIT License — see [LICENSE](LICENSE).
