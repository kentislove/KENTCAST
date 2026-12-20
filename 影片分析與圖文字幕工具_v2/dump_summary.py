# -*- coding: utf-8 -*-
import json, os
p = r"F:\雜記\專屬單機長時間錄影小工具\recordings\20261219_234647_TEST\分析產出\步驟與語音對齊草稿.json"
d = json.load(open(p, encoding="utf-8"))
out = []
for s in d["步驟清單"]:
    pts = [(c["座標"][0], c["座標"][1]) for c in s["點擊座標清單"]]
    out.append(f"{s['步驟編號']:03d} | {s['截圖時間點']} | {s['類型']} | {s['所在視窗'][:24]} | pts={pts} | {s['語音逐字稿']}")
dst = os.path.join(os.path.dirname(p), "審閱摘要清單.txt")
with open(dst, "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print("寫出完成:", len(out))
