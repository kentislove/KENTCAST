# -*- coding: utf-8 -*-
"""KentCast v6.0.0 公開發行版 — PyInstaller 自動封包腳本"""
import hashlib
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)

EXE_NAME = "KentCast_v6.0.0_Windows_x64"
subprocess.run(["taskkill", "/F", "/IM", f"{EXE_NAME}.exe", "/T"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

cmd = [
    sys.executable, "-m", "PyInstaller",
    f"--name={EXE_NAME}",
    "--onefile",
    "--windowed",
    "--noconfirm",
    "--icon=build_assets\\kentcast.ico",
    "--add-data=config\\settings.example.json;config",
    "--add-data=config\\custom_terms.example.json;config",
    "--add-data=docs\\MODELS_SETUP.md;docs",
    "--collect-all=opencc",
    "--collect-all=faster_whisper",
    "--collect-all=ctranslate2",
    "--hidden-import=PySide6.QtSvg",
    "--hidden-import=PySide6.QtXml",
    "--exclude-module=torch",
    "--exclude-module=torchvision",
    "--exclude-module=torchaudio",
    "--exclude-module=matplotlib",
    "--exclude-module=scipy",
    "--exclude-module=pandas",
    "--exclude-module=tkinter",
    "--exclude-module=PyQt5",
    "--exclude-module=PyQt6",
    "--exclude-module=IPython",
    "--exclude-module=jupyter",
    "--exclude-module=notebook",
    "--exclude-module=pytest",
    "build_launcher.py",
]

print(f"開始封包 {EXE_NAME}.exe ...")
r = subprocess.run(cmd)
if r.returncode != 0:
    print("封包失敗，代碼:", r.returncode)
    sys.exit(r.returncode)

exe_path = os.path.join(BASE, "dist", f"{EXE_NAME}.exe")
sha = hashlib.sha256()
with open(exe_path, "rb") as f:
    for chunk in iter(lambda: f.read(1024 * 1024), b""):
        sha.update(chunk)
digest = sha.hexdigest()
sha_file = os.path.join(BASE, "dist", "SHA256SUMS.txt")
with open(sha_file, "w", encoding="utf-8") as f:
    f.write(f"{digest}  {EXE_NAME}.exe\n")

print("封包成功！輸出檔案:", exe_path, "大小(MB):", round(os.path.getsize(exe_path) / (1024 * 1024), 2))
print("SHA256:", digest)
