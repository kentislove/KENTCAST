# -*- coding: utf-8 -*-
"""
步驟三：整合精準動作說明與校對語音，產出最終全套交付成果
包含：
1. 純文字字幕紀錄檔（操作與語音完整紀錄_純文字版.txt）
2. 校對版標準字幕檔（標準語音字幕_校對版.srt）
3. 互動式圖文對照閱讀網頁檔（圖文對照操作手冊_網頁閱讀版.html，支援一鍵切換紅圈標註／乾淨原圖、點圖放大、全文搜尋）
4. 圖文對照文件檔（圖文對照操作手冊.md）
"""

import html
import json
import os
import sys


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


def build_txt(data, out_path):
    steps = data["步驟清單"]
    lines = []
    lines.append("========================================================================")
    lines.append(f"  {data.get('手冊標題', '影片操作動作與語音完整紀錄')}")
    lines.append("========================================================================")
    lines.append(f"來源影片：{data['來源影片']}")
    lines.append(f"影片總長：{data['總長度秒數']} 秒（約 {int(data['總長度秒數']//60)} 分 {int(data['總長度秒數']%60)} 秒）")
    lines.append(f"精選步驟：共 {len(steps)} 個關鍵畫面步驟（整理自 {data['原始總點擊數']} 筆滑鼠點擊紀錄）")
    lines.append("截圖位置：截圖_紅圈標註版\\（標記點擊位置）與 截圖_乾淨原圖\\（保留原貌）")
    lines.append("========================================================================\n")

    for st in steps:
        idx = st["步驟編號"]
        title = st.get("步驟標題") or f"步驟 {idx:02d}"
        lines.append(f"【步驟 {idx:02d}｜{st['截圖時間點']}（語音區間 {st['區間開始']} ～ {st['區間結束']}）】{title}")
        lines.append(f"  所在視窗：{st.get('所在視窗') or '主操作畫面'}")
        lines.append(f"  紅圈截圖：截圖_紅圈標註版\\{st['標註圖檔名']}")
        lines.append(f"  乾淨原圖：截圖_乾淨原圖\\{st['原圖檔名']}")
        lines.append(f"  操作動作：{st.get('動作說明') or '畫面操作與說明'}")
        speech = st.get("校對語音") or st.get("語音逐字稿") or "（此瞬間無額外口語，為純操作切換畫面）"
        lines.append(f"  口說語音：{speech}")
        if st.get("點擊座標清單"):
            pts = "、".join(
                f"{c['時間點']} {c['事件類型']}({c['座標'][0]},{c['座標'][1]})"
                for c in st["點擊座標清單"]
            )
            lines.append(f"  點擊紀錄：{pts}")
        lines.append("-" * 72)

    with open(out_path, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(lines) + "\n")


def build_markdown(data, out_path):
    steps = data["步驟清單"]
    lines = []
    lines.append(f"# {data.get('手冊標題', '影片操作動作與語音圖文對照手冊')}\n")
    lines.append(f"- **來源影片**：`{data['來源影片']}`")
    lines.append(f"- **影片總長**：約 {int(data['總長度秒數']//60)} 分 {int(data['總長度秒數']%60)} 秒（{data['總長度秒數']} 秒）")
    lines.append(f"- **關鍵步驟數**：共 {len(steps)} 步（整理自 {data['原始總點擊數']} 筆滑鼠點擊與語音時間軸）")
    lines.append("- **截圖資料夾**：`截圖_紅圈標註版/`（含點擊紅圈標記）與 `截圖_乾淨原圖/`（保留純淨原圖）\n")
    lines.append("---\n")

    for st in steps:
        idx = st["步驟編號"]
        title = st.get("步驟標題") or f"步驟 {idx:02d}"
        speech = st.get("校對語音") or st.get("語音逐字稿") or "（此瞬間為純操作切換畫面，無額外口語）"
        action = st.get("動作說明") or "畫面操作與說明"
        lines.append(f"## 步驟 {idx:02d}｜{title}")
        lines.append(f"- **時間點**：`{st['截圖時間點']}`（區間 `{st['區間開始']}` ～ `{st['區間結束']}`）")
        lines.append(f"- **所在視窗**：{st.get('所在視窗') or '主操作畫面'}")
        lines.append(f"- **操作動作**：{action}")
        lines.append(f"- **你說的話**：> {speech}\n")
        lines.append(f"![步驟 {idx:02d} 紅圈標註](截圖_紅圈標註版/{st['標註圖檔名']})\n")
        lines.append(f"<sub>乾淨原圖備份：`截圖_乾淨原圖/{st['原圖檔名']}`</sub>\n")
        lines.append("---\n")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def build_corrected_srt(data, out_path):
    """根據校對後的語音細段或原始段落輸出標準 SRT 字幕檔"""
    all_segs = []
    for st in data["步驟清單"]:
        for seg in st.get("語音細段", []):
            txt = seg.get("校對文字") or seg.get("文字", "")
            if txt.strip():
                all_segs.append((float(seg["開始秒數"]), float(seg["結束秒數"]), txt.strip()))
    all_segs.sort(key=lambda x: x[0])

    with open(out_path, "w", encoding="utf-8-sig") as f:
        for i, (s0, s1, txt) in enumerate(all_segs, start=1):
            f.write(f"{i}\n")
            f.write(f"{fmt_srt_time(s0)} --> {fmt_srt_time(s1)}\n")
            f.write(f"{txt}\n\n")


def build_html(data, out_path):
    steps = data["步驟清單"]
    title_text = html.escape(data.get("手冊標題", "影片操作動作與語音圖文對照手冊"))
    dur_min = int(data["總長度秒數"] // 60)
    dur_sec = int(data["總長度秒數"] % 60)

    cards_html = []
    toc_html = []

    for st in steps:
        idx = st["步驟編號"]
        st_title = html.escape(st.get("步驟標題") or f"步驟 {idx:02d}")
        tc = html.escape(st["截圖時間點"])
        rng = html.escape(f"{st['區間開始']} ～ {st['區間結束']}")
        win = html.escape(st.get("所在視窗") or "主操作畫面")
        action = html.escape(st.get("動作說明") or "畫面操作與說明")
        speech = html.escape(st.get("校對語音") or st.get("語音逐字稿") or "（此瞬間為純操作切換畫面，無額外口語）")
        ann_rel = f"截圖_紅圈標註版/{st['標註圖檔名']}"
        raw_rel = f"截圖_乾淨原圖/{st['原圖檔名']}"

        sub_lines = []
        for seg in st.get("語音細段", []):
            s_txt = html.escape(seg.get("校對文字") or seg.get("文字", ""))
            sub_lines.append(f'<li><span class="seg-time">{html.escape(seg["開始時間"])} - {html.escape(seg["結束時間"])}</span> {s_txt}</li>')
        sub_html = f'<ul class="seg-list">{"".join(sub_lines)}</ul>' if sub_lines else ""

        clicks_html = ""
        if st.get("點擊座標清單"):
            c_items = [
                f'<span class="click-chip">{html.escape(c["時間點"])} {html.escape(c["事件類型"])} ({c["座標"][0]}, {c["座標"][1]})</span>'
                for c in st["點擊座標清單"]
            ]
            clicks_html = f'<div class="clicks-row"><span class="lbl">滑鼠點擊紀錄：</span>{"".join(c_items)}</div>'

        search_blob = html.escape(f"步驟 {idx:02d} {st.get('步驟標題','')} {st.get('所在視窗','')} {st.get('動作說明','')} {st.get('校對語音') or st.get('語音逐字稿','')} {tc}")

        toc_html.append(f'<a class="toc-item" href="#step-{idx:03d}"><span class="toc-no">{idx:02d}</span><span class="toc-time">{tc}</span><span class="toc-txt">{st_title}</span></a>')

        cards_html.append(f'''
        <article class="step-card" id="step-{idx:03d}" data-search="{search_blob}">
          <div class="step-media">
            <div class="media-bar">
              <span class="step-badge">步驟 {idx:02d}</span>
              <span class="time-pill">{tc}</span>
              <button class="mini-toggle" type="button" onclick="toggleSingleImg(this)">切換原圖</button>
            </div>
            <img class="step-img" src="{html.escape(ann_rel)}" data-ann="{html.escape(ann_rel)}" data-raw="{html.escape(raw_rel)}" data-mode="ann" alt="步驟 {idx:02d}" loading="lazy" onclick="openModal(this.src, '步驟 {idx:02d}｜{st_title}（{tc}）')" />
            <div class="img-hint">點一下圖片可放大檢視細節</div>
          </div>
          <div class="step-body">
            <h2 class="step-title">{st_title}</h2>
            <div class="meta-line">
              <span><strong>時間區間：</strong>{rng}</span>
              <span><strong>所在視窗：</strong>{win}</span>
            </div>
            <div class="box action-box">
              <div class="box-title">操作動作解說</div>
              <div class="box-content">{action}</div>
            </div>
            <div class="box speech-box">
              <div class="box-title">你當下說的話（字幕逐字稿）</div>
              <div class="box-content speech-main">{speech}</div>
              {sub_html}
            </div>
            {clicks_html}
          </div>
        </article>
        ''')

    doc = f'''<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_text}</title>
<style>
  :root {{
    --bg: #f1f5f9;
    --card: #ffffff;
    --ink: #0f172a;
    --muted: #475569;
    --line: #e2e8f0;
    --red: #dc2626;
    --blue: #1d4ed8;
    --green: #047857;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: "Microsoft JhengHei UI", "Microsoft JhengHei", sans-serif;
    background: var(--bg);
    color: var(--ink);
    line-height: 1.65;
  }}
  header {{
    position: sticky;
    top: 0;
    z-index: 30;
    background: #0f172a;
    color: #fff;
    padding: 14px 22px;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.2);
  }}
  .head-wrap {{
    max-width: 1360px;
    margin: 0 auto;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px;
    justify-content: space-between;
  }}
  h1 {{ margin: 0; font-size: 20px; }}
  .head-sub {{ font-size: 13px; color: #cbd5e1; margin-top: 2px; }}
  .toolbar {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  .search-input {{
    padding: 7px 12px;
    border-radius: 8px;
    border: 1px solid #334155;
    background: #1e293b;
    color: #fff;
    min-width: 240px;
    font-size: 14px;
  }}
  .btn {{
    padding: 7px 13px;
    border-radius: 8px;
    border: none;
    cursor: pointer;
    font-weight: 700;
    font-size: 13px;
    font-family: inherit;
  }}
  .btn-red {{ background: #ef4444; color: #fff; }}
  .btn-slate {{ background: #334155; color: #f8fafc; }}
  .layout {{
    max-width: 1360px;
    margin: 18px auto 48px;
    padding: 0 16px;
    display: grid;
    grid-template-columns: 280px 1fr;
    gap: 18px;
    align-items: start;
  }}
  aside {{
    position: sticky;
    top: 86px;
    max-height: calc(100vh - 104px);
    overflow-y: auto;
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 12px;
  }}
  .toc-title {{ font-weight: 700; font-size: 14px; color: var(--blue); margin-bottom: 8px; padding-bottom: 6px; border-bottom: 1px solid var(--line); }}
  .toc-item {{
    display: flex;
    align-items: baseline;
    gap: 6px;
    padding: 5px 6px;
    border-radius: 6px;
    text-decoration: none;
    color: var(--ink);
    font-size: 13px;
  }}
  .toc-item:hover {{ background: #eff6ff; color: var(--blue); }}
  .toc-no {{ background: #e2e8f0; color: #1e293b; border-radius: 4px; padding: 0 5px; font-weight: 700; font-size: 11px; flex-shrink: 0; }}
  .toc-time {{ color: #64748b; font-size: 11px; flex-shrink: 0; }}
  .toc-txt {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  main {{ display: flex; flex-direction: column; gap: 18px; }}
  .step-card {{
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 16px;
    display: grid;
    grid-template-columns: 320px 1fr;
    gap: 18px;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.05);
  }}
  .step-media {{ display: flex; flex-direction: column; gap: 8px; }}
  .media-bar {{ display: flex; align-items: center; gap: 6px; }}
  .step-badge {{ background: var(--red); color: #fff; font-weight: 700; font-size: 12px; padding: 3px 9px; border-radius: 999px; }}
  .time-pill {{ background: #e2e8f0; color: #0f172a; font-weight: 700; font-size: 12px; padding: 3px 9px; border-radius: 999px; }}
  .mini-toggle {{
    margin-left: auto;
    border: 1px solid #cbd5e1;
    background: #f8fafc;
    color: #334155;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 12px;
    cursor: pointer;
    font-family: inherit;
  }}
  .step-img {{
    width: 100%;
    border-radius: 10px;
    border: 1px solid #cbd5e1;
    cursor: zoom-in;
    display: block;
    background: #0f172a;
  }}
  .img-hint {{ text-align: center; font-size: 12px; color: #64748b; }}
  .step-title {{ margin: 0 0 8px; font-size: 19px; color: #0f172a; }}
  .meta-line {{ display: flex; flex-wrap: wrap; gap: 14px; font-size: 13px; color: var(--muted); margin-bottom: 12px; }}
  .box {{ border-radius: 10px; padding: 12px 14px; margin-bottom: 12px; }}
  .action-box {{ background: #eff6ff; border-left: 4px solid var(--blue); }}
  .speech-box {{ background: #ecfdf5; border-left: 4px solid var(--green); }}
  .box-title {{ font-size: 12px; font-weight: 700; margin-bottom: 4px; color: #334155; }}
  .box-content {{ font-size: 15px; }}
  .speech-main {{ font-size: 15px; color: #064e3b; }}
  .seg-list {{ margin: 8px 0 0; padding-left: 18px; font-size: 13px; color: #334155; }}
  .seg-time {{ color: #047857; font-weight: 700; margin-right: 4px; }}
  .clicks-row {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; font-size: 12px; color: #64748b; }}
  .click-chip {{ background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; border-radius: 6px; padding: 2px 7px; }}
  .modal {{
    display: none;
    position: fixed;
    inset: 0;
    z-index: 100;
    background: rgba(15, 23, 42, 0.88);
    padding: 20px;
    align-items: center;
    justify-content: center;
    flex-direction: column;
    gap: 10px;
  }}
  .modal.open {{ display: flex; }}
  .modal img {{ max-height: 88vh; max-width: 94vw; border-radius: 8px; box-shadow: 0 8px 30px rgba(0,0,0,0.5); }}
  .modal-cap {{ color: #fff; font-size: 15px; font-weight: 700; }}
  @media (max-width: 980px) {{
    .layout {{ grid-template-columns: 1fr; }}
    aside {{ position: static; max-height: 260px; }}
    .step-card {{ grid-template-columns: 1fr; }}
  }}
  @media print {{
    header, aside, .mini-toggle, .img-hint {{ display: none !important; }}
    .layout {{ grid-template-columns: 1fr; margin: 0; }}
    .step-card {{ break-inside: avoid; box-shadow: none; }}
  }}
</style>
</head>
<body>
<header>
  <div class="head-wrap">
    <div>
      <h1>{title_text}</h1>
      <div class="head-sub">來源影片：{html.escape(data['來源影片'])} ｜ 全長 {dur_min} 分 {dur_sec} 秒 ｜ 共 {len(steps)} 個關鍵步驟（整理自 {data['原始總點擊數']} 筆滑鼠點擊）</div>
    </div>
    <div class="toolbar">
      <input id="searchBox" class="search-input" type="text" placeholder="輸入關鍵字篩選步驟或語音..." oninput="filterSteps()" />
      <button id="globalModeBtn" class="btn btn-red" type="button" onclick="toggleAllMode()">全頁切換：改看乾淨原圖</button>
      <button class="btn btn-slate" type="button" onclick="window.print()">列印／另存文件</button>
    </div>
  </div>
</header>

<div class="layout">
  <aside>
    <div class="toc-title">步驟快速目錄（共 {len(steps)} 步）</div>
    {"".join(toc_html)}
  </aside>
  <main id="stepList">
    {"".join(cards_html)}
  </main>
</div>

<div class="modal" id="imgModal" onclick="closeModal()">
  <div class="modal-cap" id="modalCap"></div>
  <img id="modalImg" src="" alt="放大預覽" />
</div>

<script>
let globalMode = 'ann';
function toggleAllMode() {{
  globalMode = (globalMode === 'ann') ? 'raw' : 'ann';
  document.querySelectorAll('.step-img').forEach(img => {{
    img.dataset.mode = globalMode;
    img.src = (globalMode === 'ann') ? img.dataset.ann : img.dataset.raw;
    const btn = img.closest('.step-media').querySelector('.mini-toggle');
    if (btn) btn.textContent = (globalMode === 'ann') ? '切換原圖' : '切換紅圈';
  }});
  document.getElementById('globalModeBtn').textContent =
    (globalMode === 'ann') ? '全頁切換：改看乾淨原圖' : '全頁切換：改看紅圈標註';
}}
function toggleSingleImg(btn) {{
  const img = btn.closest('.step-media').querySelector('.step-img');
  const next = (img.dataset.mode === 'ann') ? 'raw' : 'ann';
  img.dataset.mode = next;
  img.src = (next === 'ann') ? img.dataset.ann : img.dataset.raw;
  btn.textContent = (next === 'ann') ? '切換原圖' : '切換紅圈';
}}
function filterSteps() {{
  const q = document.getElementById('searchBox').value.trim().toLowerCase();
  document.querySelectorAll('.step-card').forEach(card => {{
    const txt = (card.dataset.search || '').toLowerCase();
    card.style.display = (!q || txt.includes(q)) ? '' : 'none';
  }});
}}
function openModal(src, cap) {{
  document.getElementById('modalImg').src = src;
  document.getElementById('modalCap').textContent = cap;
  document.getElementById('imgModal').classList.add('open');
}}
function closeModal() {{
  document.getElementById('imgModal').classList.remove('open');
}}
document.addEventListener('keydown', e => {{ if (e.key === 'Escape') closeModal(); }});
</script>
</body>
</html>
'''
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(doc)


def main():
    if len(sys.argv) < 2:
        print("請傳入分析產出資料夾路徑")
        sys.exit(1)

    out_dir = sys.argv[1]
    final_json = os.path.join(out_dir, "步驟與語音_最終審閱定稿.json")
    if not os.path.isfile(final_json):
        final_json = os.path.join(out_dir, "步驟與語音對齊草稿.json")

    with open(final_json, "r", encoding="utf-8") as f:
        data = json.load(f)

    txt_path = os.path.join(out_dir, "操作與語音完整紀錄_純文字版.txt")
    md_path = os.path.join(out_dir, "圖文對照操作手冊.md")
    html_path = os.path.join(out_dir, "圖文對照操作手冊_網頁閱讀版.html")
    srt_path = os.path.join(out_dir, "標準語音字幕_校對版.srt")

    build_txt(data, txt_path)
    build_markdown(data, md_path)
    build_html(data, html_path)
    build_corrected_srt(data, srt_path)

    print("全套成品產出完成：")
    for p in [txt_path, srt_path, html_path, md_path]:
        print("  -", p)


if __name__ == "__main__":
    main()
