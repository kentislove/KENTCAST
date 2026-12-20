@echo off
chcp 65001 >nul
title KentCast
cd /d "%~dp0"
start "" pythonw.exe "%~dp0kentcast_app.py"
exit
