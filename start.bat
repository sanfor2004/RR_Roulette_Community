@echo off
title Sanfor RR Roulette
cd /d "%~dp0"
python -c "import cv2, numpy, mss" >nul 2>nul || python -m pip install -r requirements.txt || goto failed
start "" pythonw rr_roulette.py
exit /b
:failed
echo.
echo It didn't start: see the message above. If Python is missing, install it from python.org and tick "Add python.exe to PATH".
pause
