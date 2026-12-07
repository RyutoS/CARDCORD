@echo off
rem CardCord - Created by Ryuto.
setlocal
cd /d "%~dp0"
if /I "%~1"=="--run" goto run
if not exist .venv\Scripts\python.exe (
    echo Run SETUP.bat first.
    pause
    exit /b 1
)
echo Experimental Discord relay. Discord restricts user-account automation.
echo Keep this service private. See README.md before continuing.
choice /C YN /M "Start with no browser window"
if errorlevel 2 exit /b 0
echo The CardCord console will be minimized. Open it and press Ctrl+C to stop.
start "CardCord - background" /min "%ComSpec%" /d /c ""%~f0" --run"
exit /b 0
:run
.venv\Scripts\python.exe -m cardcord serve --mode discord --headless --card-host 0.0.0.0
pause
