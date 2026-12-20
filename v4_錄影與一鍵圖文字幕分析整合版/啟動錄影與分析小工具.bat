@echo off
chcp 65001 >nul
title 專屬單機長時間錄影與一鍵圖文字幕分析小工具（第四版）
cd /d "%~dp0"
start "" pythonw.exe "%~dp0screen_recorder_v4.py"
exit
