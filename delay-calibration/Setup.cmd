@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 goto error
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error
start "" ".venv\Scripts\pythonw.exe" "%~dp0app.py"
exit /b 0
:error
echo Setup did not finish. Install Python 3.12 with the Windows launcher and Tcl/Tk, then retry.
pause
exit /b 1
