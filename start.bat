@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 or newer is required. Install it from https://www.python.org and tick "Add to PATH".
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe (
  echo Creating virtual environment...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
python -c "import critiguard, streamlit, uvicorn" >nul 2>nul
if errorlevel 1 (
  echo Installing dependencies, this takes a few minutes the first time...
  pip install -q -e ".[dev]"
)
python launcher.py
pause
