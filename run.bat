@echo off
cd /d "%~dp0"
venv\Scripts\python.exe update.py
venv\Scripts\python.exe tts.py
pause