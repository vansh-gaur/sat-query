@echo off
REM SAT Query — one-command start on Windows (the demo machine).
REM Creates .venv on first run, installs dependencies, starts the server.
REM Requires: Python 3.10+ on PATH. No Node, no database, no key.
cd /d %~dp0
where python >nul 2>&1
if errorlevel 1 (
  echo ERROR: python not found on PATH. Install Python 3.10+ and retry.
  exit /b 1
)
if not exist .venv (
  echo Creating virtual environment (.venv)...
  python -m venv .venv
  if errorlevel 1 (
    echo ERROR: could not create .venv. Check your Python install.
    exit /b 1
  )
)
.venv\Scripts\pip install -q -r requirements.txt
echo Starting SAT Query at http://127.0.0.1:8000/  (docs: /docs)
echo Stop with Ctrl+C.
.venv\Scripts\uvicorn backend.main:app --reload --port 8000
