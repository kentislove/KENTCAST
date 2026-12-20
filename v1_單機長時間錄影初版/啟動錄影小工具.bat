@echo off
chcp 65001 >nul
title 專屬單機長時間錄影小工具（第一版）
cd /d "%~dp0"
start "" pythonw.exe "%~dp0screen_recorder.py"
exit
