# TenderLens — Pump Tender Requirement Extractor

**Live Deployed App:** **[https://tenderlens-3jap.onrender.com](https://tenderlens-3jap.onrender.com)**

TenderLens is an evidence-backed, conflict-aware tender requirement extraction tool built for a pump manufacturer's sales engineer. Upload an entire tender pack (digital/scanned PDFs, Excel BOQs/lab reports, PNG/JPG drawings, or a `.zip` archive) and receive separated, unit-normalized pump specifications, prioritized bidding conditions, conflict alerts, and database-ready JSON/Excel exports—without reading every page manually.

---

## How to Use (For Sales Engineers — No Programming Required)

1. **Open the App:** Visit **[https://tenderlens-3jap.onrender.com](https://tenderlens-3jap.onrender.com)** (or run `run.bat` / `./run.sh` locally).
2. **Upload the Full Tender Pack:** Drag and drop all tender files together (NIT PDF, Corrigendums, BOQ Excel `.xlsx`, Annexure PDFs/Excels, PNG/JPG hydraulic drawings, or a `.zip` bundle).
3. **Watch the 6-Stage Analysis:** TenderLens automatically detects document roles, transcribes scanned/rotated pages and drawings, resolves clause cross-references, and applies Corrigendum amendments.
4. **Review Results Across 4 Tabs:**
   - **Pump Workbench:** Every pump group (`DS-01`, `DS-02`, ...) appears separately with Working + Standby quantities, SI vs. Original Tender Unit toggle (`m3/h`, `m`, `kW`, `bar` vs. `LPS`/`LPM`/`MWC`/`kg/cm2`), `amended` (`was -> now`) badges, and one-click **"Copy for Selection Software"**.
   - **Bid Conditions & Risks:** Critical disqualifying clauses (EMD forfeiture, mandatory site visits, eligibility gates, submission deadlines) are highlighted in red separately from routine terms.
   - **Conflicts & Coverage:** Surfaces quarantined hidden/draft Excel sheets, quantity mismatches, physics sanity warnings, missing references, and a per-page/sheet coverage audit.
   - **Other & Existing Equipment:** Isolates valves, cranes, air blowers, switchgear, and existing-site pumps to be dismantled so non-pump items never pollute new pump selection data.
5. **Verify Any Number:** Click any source citation badge to open the **Evidence Drawer** showing the exact verbatim quote, page/sheet/clause location, and rendered scan/drawing preview.
6. **Export:** Click **Master JSON** (for software/database ingestion) or **Excel Report** (multi-sheet `.xlsx` workbook).

---

## Engineering & Database Design Decisions

- **Pump Selection Parameter Scope:** Researched standard centrifugal, VT, dosing, submersible, and fire-fighting pump selection workflows (hydraulic duty Q/H/operating range/NPSHa vs. NPSHr/efficiency/speed, fluid & solids/pH/temperature, casing/impeller/shaft/wear-ring metallurgy, driver kW/voltage/starting/enclosure, installation & testing standards).
- **Zero Fabrication Guarantee:** Every extracted number/claim requires source evidence (`rapidfuzz` verified); unstated optional fields stay marked unstated rather than guessed.
- **Database-Ready Output Schema (`backend/core/schema.py`):** Long-format normalized pump parameters (`key`, `category`, `value`, `unit_original`, `value_si`, `unit_si`, `status`, `was`, `evidence[]`) and typed commercial conditions (`severity`, `category`, `amount_inr`, `deadline_iso`) allow hundreds of processed tenders to be loaded into SQL/analytics tables and queried consistently across tender formats.
- **Precedence & Quarantine Discipline:** Hidden/draft Excel tabs (e.g., `Rev0_draft`) are quarantined before extraction (`QUARANTINED_SHEET` alert), while Corrigendums override base NIT/Data Sheet values with `was` audit history preserved.

---

## Architecture & Key Capabilities
- **Content-Based Ingestion (`backend/ingest/`):** Detects file roles by document content (never filenames). Quarantines hidden/draft/superseded Excel sheets (`Rev0_draft`, etc.) and flags them in `Issues`.
- **Two-Step Vision Pipeline:** Low-text, image-heavy, or garbled PDF pages and `.png`/`.jpg` drawings are rendered at 200 DPI, transcribed by Gemini Vision (`vision_only`), and displayed directly inside the Evidence Drawer.
- **Multi-Provider AI Chain + Disk Cache (`backend/core/llm.py`):** Gemini (`gemini-3.5-flash-lite`) → Groq → OpenRouter → deterministic Regex baseline, backed by SHA-256 disk caching.
- **Long-Document Map-Reduce & Cross-Ref Resolution (`backend/pipeline/extract_pumps.py`):** Splits long documents at clause headings with overlap (no silent truncation), resolves `Clause X.Y` cross-references (`derived`), and attaches matching Annexure design parameters.
- **Corrigendum Precedence Engine (`backend/pipeline/amendments.py`):** Extracts structured patches, overrides stale values, and preserves `was` audit history.
- **Deterministic Validation (`backend/pipeline/validate.py`):** Verifies verbatim quotes (`rapidfuzz`), converts units to SI (`pint`), checks hydraulic shaft power margin, physical sanity bounds, and quantities, and enforces `CRITICAL` severity on consequence keywords (`rejected`, `disqualified`, `forfeited`, `blacklisted`).

---

## Quick Start (Local)

1. **Configure API Key (Optional for UI key entry; recommended in `.env`):**
   Copy `backend/.env.example` to `backend/.env` and add a free [Google AI Studio](https://aistudio.google.com/) `GEMINI_API_KEY` (plus optional `OPENROUTER_API_KEY` / `GROQ_API_KEY` fallback), or paste a key directly in the UI.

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

---

## Production Deployment (Docker / Render)

- **Live Deployment:** `https://tenderlens-3jap.onrender.com`
- Builds as a single container ([Dockerfile](Dockerfile) + [render.yaml](render.yaml)) serving both FastAPI and built React assets on `${PORT:-8000}`.
- Health check endpoint: `GET /api/health`.
- Private tender packs (`sample_data/`) and secrets (`.env`) are strictly excluded via `.gitignore` and `.dockerignore`.
