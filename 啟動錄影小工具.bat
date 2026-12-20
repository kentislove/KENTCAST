@echo off
chcp 65001 >nul
title KentCast
cd /d "%~dp0v6_KentCast_公開發布清理版"
start "" pythonw.exe "%~dp0v6_KentCast_公開發布清理版\kentcast_app.py"
exit
