@echo off
setlocal
cd /d "%~dp0"

REM --- 1. Ensure .env exists ---
if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo.
  echo  Created .env from the template.
  echo  Open .env in a text editor, paste your keys, then run start.bat again:
  echo    - ANTHROPIC_API_KEY   (from console.anthropic.com)
  echo    - APIFY_TOKEN         (from console.apify.com)
  echo.
  echo  Tip: leave MOCK_MODE=1 to try the app with no API credits used.
  echo.
  pause
  exit /b
)

REM --- 2. Virtual environment + dependencies ---
if not exist ".venv" (
  echo Creating virtual environment...
  python -m venv .venv
)
call ".venv\Scripts\activate.bat"
echo Installing dependencies...
pip install -q -r requirements.txt

REM --- 3. Seed the database on first run ---
if not exist "tracker.db" (
  echo Seeding database from your spreadsheets...
  python seed.py
)

REM --- 4. Launch ---
echo.
echo Cold Outreach Cockpit is starting at http://127.0.0.1:5000
echo (Close this window to stop the app.)
echo.
start "" http://127.0.0.1:5000
python app.py
