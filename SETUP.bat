@echo off
rem CardCord - Created by Ryuto.
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python -m venv .venv
) else (
    py -3 -m venv .venv
)
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m playwright install chromium
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m cardcord key
if errorlevel 1 goto fail
echo.
echo Setup complete. Open DEMO.bat first.
pause
exit /b 0
:fail
echo Setup failed. Check the error above. Python 3.11 or newer is required.
pause
exit /b 1
