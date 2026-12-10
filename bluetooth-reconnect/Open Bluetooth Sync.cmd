@echo off
cd /d "%~dp0"
where pyw >nul 2>nul
if errorlevel 1 (
  echo Install 64-bit Python with the Windows launcher and Tcl/Tk, then retry.
  pause
  exit /b 1
)
start "" pyw -3 "%~dp0app.py"
