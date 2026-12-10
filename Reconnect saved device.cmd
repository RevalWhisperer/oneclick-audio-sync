@echo off
cd /d "%~dp0"
where pyw >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.12 x64 with the Windows launcher and Tcl/Tk.
  pause
  exit /b 1
)
start "" pyw -3.12 "%~dp0dashboard.py" --reconnect
