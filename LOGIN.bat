@echo off
rem CardCord - Created by Ryuto.
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Run SETUP.bat first.
    pause
    exit /b 1
)
.venv\Scripts\python.exe -m cardcord login
pause
