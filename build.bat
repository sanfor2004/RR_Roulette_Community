@echo off
rem Builds the app in output\<version>. "build.bat nopause" doesn't wait for a key and doesn't open the folder.
title Building Sanfor RR Roulette
cd /d "%~dp0"
set "NAME=Sanfor RR Roulette"
set "VERSION="
for /f %%v in ('python -c "import settings; print(settings.VERSION)"') do set "VERSION=%%v"
if not defined VERSION goto failed
set "OUT=output\%VERSION%"
python -m pip install -q -r requirements.txt pyinstaller || goto failed
python -m PyInstaller --noconfirm --windowed --icon assets\icon.ico --distpath "%OUT%" --name "%NAME%" rr_roulette.py || goto failed
xcopy /e /i /y /q digits "%OUT%\%NAME%\digits" >nul || goto failed
xcopy /e /i /y /q languages "%OUT%\%NAME%\languages" >nul || goto failed
xcopy /i /y /q assets\icon.ico "%OUT%\%NAME%\assets\" >nul || goto failed
copy /y docs\guide.md "%OUT%\%NAME%\" >nul || goto failed
copy /y LICENSE "%OUT%\%NAME%\" >nul || goto failed
powershell -NoProfile -Command "Compress-Archive -Force -Path '%OUT%\%NAME%' -DestinationPath '%OUT%\Sanfor-RR-Roulette-Community-%VERSION%-Windows.zip'" || goto failed
echo.
echo Done: %OUT%\%NAME%\%NAME%.exe
if /i "%~1"=="nopause" exit /b 0
explorer "%OUT%\%NAME%"
pause
exit /b 0

:failed
echo.
echo The build stopped: see the message above.
if /i not "%~1"=="nopause" pause
exit /b 1
