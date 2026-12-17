@echo off
cd /d "%~dp0"

rem uv installs into this folder, which isn't on PATH until a new terminal opens
set "PATH=%USERPROFILE%\.local\bin;%PATH%"

where uv >nul 2>nul
if errorlevel 1 (
    echo Installing uv...
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
)

echo Installing Python 3.12...
uv python install 3.12

echo Creating virtual environment...
if exist venv rmdir /s /q venv
uv venv venv --python 3.12

nvidia-smi >nul 2>nul
if errorlevel 1 (
    echo No NVIDIA graphics card found - installing the CPU version.
) else (
    echo NVIDIA graphics card found - installing the GPU version. This is about 3 GB...
    uv pip install --python venv\Scripts\python.exe torch --index-url https://download.pytorch.org/whl/cu128
)

echo Installing packages...
uv pip install --python venv\Scripts\python.exe -r requirements.txt

echo Downloading the voice model...
venv\Scripts\python.exe scripts\download_models.py

echo.
echo All done. Double-click run.bat to start.
pause