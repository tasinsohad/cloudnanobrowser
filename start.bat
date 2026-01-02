@echo off
REM Cloud Nano Browser - Windows Startup Script

echo ================================================
echo Cloud Nano Browser - Starting Up
echo ================================================

REM Change to backend directory
cd /d "%~dp0backend"

REM Check if virtual environment exists
if not exist "venv\Scripts\activate.bat" (
    echo Creating Python virtual environment...
    python -m venv venv
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Install dependencies if needed
if not exist "venv\Lib\site-packages\fastapi" (
    echo Installing dependencies...
    pip install -r requirements.txt
)

REM Install Playwright browser
echo Installing Playwright Chromium browser...
python -m playwright install chromium

REM Check for API keys
set GEMINI_KEY=%GEMINI_API_KEY%
set OPENROUTER_KEY=%OPENROUTER_API_KEY%

if "%GEMINI_KEY%"=="" (
    if "%OPENROUTER_KEY%"=="" (
        echo WARNING: No API keys found!
        echo The application will run in mock mode without AI features.
        echo To enable AI features, set GEMINI_API_KEY or OPENROUTER_API_KEY environment variable.
        echo.
    )
)

REM Start the server
echo.
echo Starting Cloud Nano Browser server...
echo Backend will run at: http://localhost:8000
echo API Documentation: http://localhost:8000/docs
echo.
echo Press Ctrl+C to stop the server.
echo.

python start.py

pause
