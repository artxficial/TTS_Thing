@echo off
cd /d "%~dp0"

py -3.12 --version >nul 2>nul
if errorlevel 1 (
    echo Python 3.12 was not found. Install it first - see README.txt.
    pause
    exit /b
)

echo Creating virtual environment...
py -3.12 -m venv venv
venv\Scripts\python.exe -m pip install --upgrade pip

nvidia-smi >nul 2>nul
if errorlevel 1 (
    echo No NVIDIA graphics card found - installing the CPU version.
) else (
    echo NVIDIA graphics card found - installing the GPU version. This is about 3 GB...
    venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cu128
)

echo Installing packages. This can take several minutes...
venv\Scripts\python.exe -m pip install -r requirements.txt

echo Downloading the voice model...
venv\Scripts\python.exe scripts\download_models.py

echo.
echo All done. Double-click run.bat to start.
pause