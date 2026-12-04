@echo off
setlocal
cd /d "%~dp0"

if not exist "frontend\dist\index.html" (
    echo Building React frontend...
    pushd frontend
    call npm install
    call npm run build
    popd
)

cd backend
if not exist ".venv" (
    echo Creating Python virtual environment...
    python -m venv .venv
    .venv\Scripts\pip install -r requirements.txt
)

echo Starting TenderLens on http://127.0.0.1:8000
.venv\Scripts\uvicorn main:app --host 127.0.0.1 --port 8000
