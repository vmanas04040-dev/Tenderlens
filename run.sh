#!/usr/bin/env bash
set -e
ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

if [ ! -f "frontend/dist/index.html" ]; then
  echo "Building React frontend..."
  (cd frontend && npm install && npm run build)
fi

cd "$ROOT_DIR/backend"
if [ ! -d ".venv" ]; then
  echo "Creating Python virtual environment..."
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi

echo "Starting TenderLens on http://127.0.0.1:8000"
.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000
