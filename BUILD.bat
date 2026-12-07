@echo off
rem CardCord - Created by Ryuto.
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Run SETUP.bat first.
    pause
    exit /b 1
)
.venv\Scripts\python.exe -m pip install platformio==6.2.0
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m platformio run -d firmware -e cardputer_adv
if errorlevel 1 goto fail
if not exist dist mkdir dist
copy /Y "firmware\.pio\build\cardputer_adv\firmware.bin" "dist\CARDCORD_ADV.bin" >nul
if errorlevel 1 goto fail
echo Firmware ready: dist\CARDCORD_ADV.bin
echo Install the app-only image using M5Launcher SD. No device was flashed.
pause
exit /b 0
:fail
echo Build failed. Do not install an old output.
pause
exit /b 1
