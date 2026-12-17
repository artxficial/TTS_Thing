@echo off
cd /d "%~dp0"
venv\Scripts\python.exe scripts\update.py
venv\Scripts\python.exe app\main.py
pause