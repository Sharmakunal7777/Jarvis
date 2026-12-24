@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
set "PY=.runtime\python\python.exe"
if not exist "%PY%" set "PY=.venv\Scripts\python.exe"
"%PY%" scripts\enroll_voice.py
pause
