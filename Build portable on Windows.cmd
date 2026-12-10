@echo off
setlocal
cd /d "%~dp0"
if not exist ".build-venv\Scripts\python.exe" (
    py -3.12 -m venv .build-venv
    if errorlevel 1 goto error
)
".build-venv\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 goto error
".build-venv\Scripts\python.exe" build_windows.py
if errorlevel 1 goto error
echo Portable ZIP is in dist.
pause
exit /b 0
:error
echo Build failed. See the error above.
pause
exit /b 1
