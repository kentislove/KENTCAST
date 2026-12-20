@echo off
chcp 65001 >nul
title 專屬單機長時間錄影小工具（第二版）
cd /d "%~dp0"
start "" pythonw.exe "%~dp0screen_recorder.py"
exit
