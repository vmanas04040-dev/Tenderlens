@echo off
cd /d "%~dp0backend"
if not exist ".venv" (
    python -m venv .venv
    .venv\Scripts\pip install -r requirements.txt
)
echo Starting TenderLens on http://127.0.0.1:8000
.venv\Scripts\uvicorn main:app --host 127.0.0.1 --port 8000
