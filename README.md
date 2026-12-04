# TenderLens — Pump Tender Requirement Extractor

TenderLens is an evidence-backed, conflict-aware tender requirement extraction tool built for a pump manufacturer's sales engineer.

## Key Capabilities
- **Content-Based Ingestion (`backend/ingest/`):** Detects PDF, Excel, and Image roles by content—never hardcoded filenames. Quarantines hidden/draft/superseded Excel sheets (`Rev0_draft`, etc.) and flags them in `Issues`.
- **Two-Step Vision Pipeline:** Scanned/low-text/garbled PDF pages (`<100` chars or high image coverage) and `.png`/`.jpg` drawings are rendered at 200 DPI, transcribed by Gemini Vision, and then parsed so every value can be quote-checked.
- **Multi-Provider Chain + Disk Cache (`backend/core/llm.py`):** Tries Gemini 2.5 Flash $\rightarrow$ Groq $\rightarrow$ OpenRouter $\rightarrow$ deterministic Regex baseline, with SHA-256 disk caching.
- **Corrigendum Precedence Engine (`backend/pipeline/amendments.py`):** Extracts structured patches from Corrigendums, overrides stale values, and preserves `was` audit history.
- **Deterministic Python Validation (`backend/pipeline/validate.py`):** Verifies verbatim quotes (`rapidfuzz`), normalizes units to SI (`pint`), checks hydraulic power & quantity consistency, and enforces `CRITICAL` severity on consequence keywords.
- **Database-Ready Schema (`backend/core/schema.py`):** Normalized long-format parameters (`value_si`, `unit_si`) + typed conditions for multi-tender SQL/analytics.

## Quick Start (Local)

1. **Configure API Key (Optional but recommended for Vision & full extraction):**
   Copy `backend/.env.example` to `backend/.env` and add a free [Google AI Studio](https://aistudio.google.com/) `GEMINI_API_KEY` (or enter it directly in the UI's optional key box).

2. **Build Frontend (one-time):**
   ```bash
   cd frontend
   npm install
   npm run build
   ```

3. **Run Single Service (serves both API & built React UI):**
   - Windows: double-click `run.bat`
   - macOS/Linux: `./run.sh`
   - Open `http://127.0.0.1:8000`
