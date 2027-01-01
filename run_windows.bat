@echo off
title CareerAI Local Launcher
cd /d "%~dp0"

echo ========================================
echo   CareerAI - Starting local web server
echo ========================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    python -m venv .venv
)

echo Installing/checking required packages...
".venv\Scripts\python.exe" -m pip install -q --upgrade pip
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt

if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo Created .env from .env.example.
        echo TIP: Open .env in Notepad to add your GEMINI_API_KEY for AI explanations and chat.
        echo.
    )
)

echo Opening http://127.0.0.1:5000 in your default browser once the server starts...
start "" /min cmd /c "timeout /t 3 /nobreak >nul && start http://127.0.0.1:5000"

echo Starting Flask server (press Ctrl+C to stop)...
".venv\Scripts\python.exe" app.py
pause
