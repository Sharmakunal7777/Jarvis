@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
set HF_HUB_OFFLINE=1
set "PY=.runtime\python\python.exe"
if not exist "%PY%" set "PY=.venv\Scripts\python.exe"
start "" /b powershell.exe -NoProfile -WindowStyle Hidden -Command "for ($i=0;$i -lt 80;$i++) { try { $null=Invoke-RestMethod http://127.0.0.1:8765/api/status -TimeoutSec 1; Start-Process http://127.0.0.1:8765; break } catch { Start-Sleep 1 } }"
"%PY%" main.py %*
if errorlevel 1 pause
