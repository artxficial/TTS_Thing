@echo off
cd /d "%~dp0"
venv\Scripts\python.exe scripts\update.py
start "" venv\Scripts\pythonw.exe app\main.py