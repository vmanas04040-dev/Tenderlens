# TenderLens — Pump Tender Requirement Extractor

TenderLens is an evidence-backed, conflict-aware tender requirement extraction tool designed for a pump manufacturer's sales engineer. Upload a tender pack (individual PDFs, Excel sheets, images, or a `.zip` archive) and receive normalized technical pump parameters, non-technical bidding conditions, conflict alerts, and database-ready JSON/Excel exports.

## Architecture & Key Capabilities
- **Content-Based Ingestion (`backend/ingest/`):** Detects file roles by document content (never filenames). Quarantines hidden/draft/superseded Excel sheets (`Rev0_draft`, etc.) and flags them in `Issues`.
- **Two-Step Vision Pipeline:** Low-text, image-heavy, or garbled PDF pages and `.png`/`.jpg` drawings are rendered at 200 DPI, transcribed by Gemini Vision (`vision_only`), and displayed directly inside the Evidence Drawer.
- **Multi-Provider AI Chain + Disk Cache (`backend/core/llm.py`):** Gemini (`gemini-3.5-flash-lite`) $\rightarrow$ Groq $\rightarrow$ OpenRouter $\rightarrow$ deterministic Regex baseline, backed by SHA-256 disk caching.
- **Long-Document Map-Reduce & Cross-Ref Resolution (`backend/pipeline/extract_pumps.py`):** Splits long documents at clause headings with overlap (no silent truncation), resolves `Clause X.Y` cross-references (`derived`), and attaches matching Annexure design parameters.
- **Corrigendum Precedence Engine (`backend/pipeline/amendments.py`):** Extracts structured patches, overrides stale values, and preserves `was` audit history.
- **Deterministic Validation (`backend/pipeline/validate.py`):** Verifies verbatim quotes (`rapidfuzz`), converts units to SI (`pint`), checks hydraulic power vs. tender efficiency/margin rules, reconciles quantities, and enforces `CRITICAL` severity on consequence keywords (`rejected`, `disqualified`, `forfeited`, `blacklisted`).
- **Database-Ready Schema (`backend/core/schema.py`):** Long-format normalized parameters (`value_si`, `unit_si`) and typed conditions ready for multi-tender SQL analytics.

## Quick Start (Local)

1. **Configure API Key (Optional but recommended for Vision & full extraction):**
   Copy `backend/.env.example` to `backend/.env` and add a free [Google AI Studio](https://aistudio.google.com/) `GEMINI_API_KEY` (and optional `GROQ_API_KEY` fallback), or paste a key directly in the UI.

2. **Build Frontend (one-time):**
   ```bash
   cd frontend
   npm install
   npm run build
   ```

3. **Run Single Service (serves both API & built React UI):**
   - Windows: double-click `run.bat`
   - macOS/Linux: `./run.sh`
   - Open **`http://127.0.0.1:8000`**

4. **Run Unit Tests:**
   ```bash
   backend/.venv/Scripts/python.exe -m unittest discover -s backend/tests -v
   ```

## Production Deployment (Docker / Render / Hugging Face Spaces)
TenderLens builds as a **single container** (`Dockerfile` + `.dockerignore` + `render.yaml`) serving both the FastAPI API and static React UI on `${PORT:-8000}`:
1. Push your repository to GitHub (`.gitignore` and `.dockerignore` keep `sample_data/` and `.env` excluded).
2. Create a new **Web Service** on [Render](https://render.com) (using `render.yaml` / Docker runtime) or a **Docker Space** on Hugging Face Spaces (setting `PORT=7860`).
3. Set `GEMINI_API_KEY` (and optional `OPENROUTER_API_KEY` / `GROQ_API_KEY`) in the host's Environment Variables.
4. Health check endpoint: `GET /api/health`.

