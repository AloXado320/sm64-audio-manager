@echo off

REM Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Python is not found. Installing Python... please do not close this window.
    
    REM Download Python installer for 3.12
    curl -o python_installer.exe https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe

    REM Run Python installer
    start /wait python_installer.exe InstallAllUsers=1 PrependPath=1

    REM Remove installer
    del python_installer.exe

    echo Python has been installed.
)

REM Install uv only if it is not available yet
python -m uv --version >nul 2>&1
if %errorlevel% neq 0 (
    python -m pip install uv
)

REM Run the GUI. uv creates and syncs .venv only when dependencies change,
REM so keeping the venv around makes later launches much faster.
python -m uv run src/gui/gui_main.py
