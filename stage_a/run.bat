@echo off
set PYTHONUTF8=1
cd /d "%~dp0"
title a_stage dashboard
.venv\Scripts\python.exe start.py
pause
