# -*- coding: utf-8 -*-
"""
KentCast V6 公開發行版獨立執行檔（EXE）專屬啟動包裝器
設計重點：
1. 100% 無任何個人本機硬碟路徑，適用所有 Windows 電腦
2. 在 PyInstaller 凍結模式下，將設定與詞庫導向 .exe 所在實體資料夾，確保持久保存
3. 支援系統已安裝之 CUDA_PATH 或執行檔旁 cuda_dlls 目錄自動加速
"""

import os
import sys

if getattr(sys, "frozen", False):
    EXE_DIR = os.path.dirname(sys.executable)
    MEI_DIR = getattr(sys, "_MEIPASS", EXE_DIR)

    cuda_env = os.environ.get("CUDA_PATH", "")
    extra_dlls = [
        os.path.join(EXE_DIR, "cuda_dlls"),
        os.path.join(cuda_env, "bin") if cuda_env else "",
    ]
    for d in extra_dlls:
        if d and os.path.isdir(d):
            if d not in os.environ.get("PATH", ""):
                os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(d)
                except Exception:
                    pass

    from core import settings_manager as sm

    sm.APP_ROOT = EXE_DIR
    sm.CONFIG_DIR = os.path.join(EXE_DIR, "config")
    sm.LOCAL_SETTINGS_PATH = os.path.join(sm.CONFIG_DIR, "settings.local.json")
    sm.LOCAL_TERMS_PATH = os.path.join(sm.CONFIG_DIR, "custom_terms.local.json")

    ext_cfg_ex = os.path.join(sm.CONFIG_DIR, "settings.example.json")
    ext_trm_ex = os.path.join(sm.CONFIG_DIR, "custom_terms.example.json")
    sm.EXAMPLE_SETTINGS_PATH = ext_cfg_ex if os.path.isfile(ext_cfg_ex) else os.path.join(MEI_DIR, "config", "settings.example.json")
    sm.EXAMPLE_TERMS_PATH = ext_trm_ex if os.path.isfile(ext_trm_ex) else os.path.join(MEI_DIR, "config", "custom_terms.example.json")

    import kentcast_app
    kentcast_app.APP_ROOT = EXE_DIR
else:
    import kentcast_app

if __name__ == "__main__":
    kentcast_app.main()
