# TenderLens — Pump Tender Requirement Extractor

> **Evidence-backed, conflict-aware tender analysis for pump sales engineers.**  
> Upload an entire multi-file tender pack and get separated pump selection specs, SI-normalized engineering values, prioritized commercial disqualifiers, and database-ready exports—with every number tied to a verified source quote or drawing preview.

**Live Application:** **[https://tenderlens-3jap.onrender.com](https://tenderlens-3jap.onrender.com)**

---

## Table of Contents
1. [Quick Start for Sales Engineers (No Programming Required)](#1-quick-start-for-sales-engineers-no-programming-required)
2. [Problem Understanding & Domain Research](#2-problem-understanding--domain-research)
3. [System Architecture (6-Stage Pipeline)](#3-system-architecture-6-stage-pipeline)
4. [Output Design & Multi-Tender Database Readiness](#4-output-design--multi-tender-database-readiness)
5. [Deterministic Guardrails & AI Verification Strategy](#5-deterministic-guardrails--ai-verification-strategy)
6. [Supported Inputs, Exports & API Reference](#6-supported-inputs-exports--api-reference)
7. [Local Setup & Testing (Windows / macOS / Linux)](#7-local-setup--testing-windows--macos--linux)
8. [Production Deployment (Docker / Render)](#8-production-deployment-docker--render)
9. [Repository Layout & Confidentiality](#9-repository-layout--confidentiality)

---

## 1. Quick Start for Sales Engineers (No Programming Required)

1. **Open TenderLens:** Visit **[https://tenderlens-3jap.onrender.com](https://tenderlens-3jap.onrender.com)** in any browser (or launch locally via `run.bat` on Windows / `./run.sh` on macOS & Linux).
   - *Note:* The live instance already has server-side AI keys configured—leave the optional API key field blank unless you want to supply your own Gemini key. *(Render Free instances may take ~30–45s on cold start if idle.)*
2. **Upload the Complete Tender Pack:** Drag and drop all files of a tender together (`.pdf` NITs/corrigendums/annexures, `.xlsx`/`.xlsm` BOQs & lab reports, `.png`/`.jpg` hydraulic drawings, or a `.zip` archive), then click **Analyze Tender Pack**.
3. **Track Live Progress:** Watch the 6-stage pipeline progress through file ingestion, scan/drawing Vision OCR, parameter extraction, corrigendum patching, and deterministic engineering checks.
4. **Inspect the Interactive Workbench Across 4 Tabs:**
   - **Pump Workbench:** View each pump group separately (`DS-01`, `DS-02`, etc.) with Total/Working/Standby quantities, toggle cleanly between **SI Units** (`m3/h`, `m`, `kW`, `bar`) and **Original Tender Units**, check `AMENDED` (`was -> now`) diffs, and click **Copy for Selection Software** to paste specs straight into pump selection tools.
   - **Bid Conditions & Risks:** View **Critical Disqualifying Conditions** (highlighted in red at the top), separated from **Deposits/Fees**, **Deadlines & Milestones**, and routine contract terms.
   - **Conflicts & Coverage:** Inspect flagged alerts (such as quarantined hidden/draft Excel tabs like `Rev0_draft`, quantity mismatches, physics warnings, and missing annexures) plus a per-page/sheet coverage audit (`digital extracted`, `vision transcribed`, `quarantined`, `not read`).
   - **Isolated Equipment:** Confirm non-pump balance of plant (valves, EOT/HOT cranes, blowers, transformers, switchboards) and existing-site pumps slated for dismantling are cleanly isolated from new pump supply requirements.
5. **Audit Any Value:** Click any file/page badge on a parameter or condition to open the **Source Provenance Inspector (Evidence Drawer)** showing the verbatim quote, clause/cell location, quote verification status, and rendered scan/drawing image preview.
6. **Download Reports:** Click **Master JSON** (`tenderlens_output.json`) or **Excel Report** (`tenderlens_report.xlsx`).

---

## 2. Problem Understanding & Domain Research

Industrial and municipal pump tenders rarely state a single clean table. Key specifications are scattered across digital PDFs, rotated scans, Excel workbooks with superseded tabs, and CAD/hydraulic elevation drawings:

- **Pump Selection Inputs Researched:** Structured extraction prioritizes parameters actually needed by pump selection software across pump families (Vertical Turbine, Horizontal Split Casing, Chemical Dosing, Submersible Non-Clog, Fire-Fighting & Jockey):
  - *Hydraulic:* Rated flow (`rated_flow`), rated total dynamic head (`rated_head`), discharge pressure, operating head range, minimum pump efficiency, rated speed (`rpm`), `NPSH available` vs. `NPSH required`, pump/suction/sump elevation levels.
  - *Fluid & Site Quality:* Pumped medium, temperature, pH, turbidity, suspended solids, specific gravity (including Annexure lab water-quality data).
  - *Metallurgy (MOC):* Casing/bowl, impeller, shaft, and wear-ring materials.
  - *Driver & Electrical:* Motor power (`kW` / `HP`), voltage (`V` / `kV` resolved across electrical clauses), enclosure (`IP55` / `IP68`), starter type.
  - *Compliance & Special Requirements:* Standards (`IS`, `API`, `HI`, `NBC`), minimum submergence, duty-point/BEP margins, dismantling scope.
- **Zero-Hallucination & Equipment Boundary Discipline:**
  - Values are never guessed or filled with engineering defaults (`NOT STATED IN TENDER` / `not_stated`).
  - Existing site pumps (e.g., reference data in `Annexure-F`) and ancillary equipment (valves, cranes, panels, blowers, pipes) are extracted into dedicated arrays so they never contaminate new pump counts.

---

## 3. System Architecture (6-Stage Pipeline)

```text
Uploaded Tender Pack (.pdf, .xlsx/.xlsm, .png/.jpg/.webp, or .zip)
   │
   ▼
[Stage 1] Universal Ingestion & Vision OCR (backend/ingest/)
   ├─ SHA-256 file deduplication + magic-byte file type detection
   ├─ PDF reader (PyMuPDF): fast C word-box table reconstruction; scans (<100 chars,
   │  >=65% image area, or garbled text) rendered at 150 DPI PNG -> Gemini Vision OCR
   ├─ Excel reader (openpyxl): merged-cell expansion + numeric stats; quarantines
   │  hidden / veryHidden / draft / Rev0 / superseded sheets -> QUARANTINED_SHEET
   └─ Image reader (.png/.jpg/.webp) -> Gemini Vision OCR + saved asset previews
   │
   ▼
[Stage 2] Content-Based Role Classification & Cross-References (classify.py)
   ├─ Detects MAIN_TENDER, CORRIGENDUM, BOQ, ANNEXURE, DRAWING, EXISTING_EQUIPMENT
   │  strictly from document text (never trusting filenames)
   ├─ Extracts Order of Precedence (Clause 4.3 hierarchy)
   └─ Flags explicitly cited but missing Annexures (MISSING_REFERENCE)
   │
   ▼
[Stage 3] Map-Reduce Extraction & Condition Sweep (extract_pumps.py, extract_conditions.py)
   ├─ Splits long docs at Clause headings with overlap (no silent truncation)
   ├─ Pass 1: Inventories pump groups, tags, quantities & isolates non-pumps
   ├─ Pass 2A/2B: Extracts canonical parameters, resolves Clause cross-refs (`derived`),
   │  and selectively attaches matching Annexure parameters
   └─ Sweeps ALL files (including BOQ notes & Corrigendums) for open-ended conditions
   │
   ▼
[Stage 4] Corrigendum Precedence Engine (amendments.py)
   ├─ Extracts structured amendment patches from Corrigendum/Addendum blocks
   ├─ Overrides matching Pump Parameters (exact/canonical key match) & Conditions
   │  (title/field fuzzy match) while preserving original `was` values
   │
   ▼
[Stage 5] Deterministic Engineering Validation (validate.py)
   ├─ Canonicalizes duplicate parameter aliases & deduplicates special requirements (>=85%)
   ├─ Converts units to standard SI via `pint` (`m3/h`, `m`, `kW`, `bar`, `V`) + float sync
   ├─ Grounds quotes against source text (`rapidfuzz` partial_ratio >= 82)
   ├─ Checks quantity math (`working + standby == total` and tag counts), hydraulic shaft
   │  power margin (`Q*H` vs. tender eff/margin rules), and physical sanity bounds
   └─ Enforces CRITICAL severity on consequence words (`rejected`, `disqualified`, etc.)
   │
   ▼
[Stage 6] Master Schema & Exports (export/ & frontend/)
   └─ Serves interactive React workbench + `tenderlens_output.json` + `tenderlens_report.xlsx`
```

---

## 4. Output Design & Multi-Tender Database Readiness

To support future multi-tender market analytics (comparing requested capacities, heads, metallurgies, and recurring commercial risks across hundreds of tenders without schema migrations), `MasterTenderOutput` (`backend/core/schema.py`) uses a **normalized relational-ready layout**:

1. **Long-Format Pump Parameters (EAV-style rows):** Instead of wide fixed columns that break on unseen pump types, every parameter uses canonical `snake_case` keys (`rated_flow`, `rated_head`, `motor_power`, `motor_voltage`, `casing_moc`, etc.) categorized under `hydraulic | liquid | moc | driver | installation | site | compliance | other`.
2. **Dual Unit Preservation (`value` + `value_si`):** Stores both the exact tender expression (`value`, `unit_original`) and deterministic SI equivalents (`value_si`, `unit_si`) so SQL queries like `WHERE key = 'rated_flow' AND value_si BETWEEN 500 AND 1000` work uniformly regardless of whether a tender wrote `LPS`, `LPM`, `LPH`, `GPM`, or `m3/hr`.
3. **Full Lineage & Amendment Diff (`status`, `was`, `evidence[]`):** Distinguishes `stated`, `amended`, `derived`, `vision_only`, `conflict`, and `not_stated`, keeping prior Corrigendum values in `was` and exact verbatim provenance in `evidence`.
4. **Structured Conditions (`TenderCondition`):** Uses typed `severity` (`CRITICAL | IMPORTANT | ROUTINE`), `category`, numeric `amount_inr`, and ISO-8601 `deadline_iso` for timeline/risk indexing.
5. **6-Sheet Excel Export (`tenderlens_report.xlsx`):** `Summary`, `Pumps`, `Parameters`, `Conditions`, `Issues`, and `Other_Equipment`.

---

## 5. Deterministic Guardrails & AI Verification Strategy

LLMs are used strictly as structured readers, while engineering math, unit conversions, and verification run in deterministic Python:

- **Quote-First Verification:** `rapidfuzz` checks each `EvidenceRef.quote` against extracted page/sheet text (`verified: true/false`) so auditors can immediately spot ungrounded claims.
- **No LLM Math or Unit Guessing:** All unit conversions (`LPS → m3/h`, `HP → kW`, `kg/cm2 → bar`, `kV → V`, `MWC → m`) are computed deterministically via `pint`.
- **Consequence-Verified Critical Floor:** Even if an AI provider classifies a disqualifying term as `ROUTINE` or `IMPORTANT`, `validate.py` upgrades any clause containing consequence terms (`rejected`, `disqualified`, `non-responsive`, `forfeited`, `blacklisted`, `debarred`, etc.) to `CRITICAL`.
- **Physics & Consistency Checks:** Cross-checks `working + standby == total`, verifies motor `kW` against hydraulic shaft power + tender margin/efficiency clauses, flags unrealistic bounds (e.g., `<= 0` flow/head, efficiency `> 100%`, speed `> 3600 rpm`, `NPSHr > 10 m`), and isolates hidden/draft Excel sheets before extraction.
- **Resilient Provider Chain & Caching:** Structured calls cascade `Gemini (gemini-3.5-flash-lite) → Groq (llama-3.3-70b-versatile) → OpenRouter (openrouter/free) → deterministic Regex baseline`, backed by SHA-256 disk caching (`backend/.cache/`) so repeated runs are fast and free of duplicate token spend.

---

## 6. Supported Inputs, Exports & API Reference

- **Supported Upload Formats:** `.pdf` (digital text + scanned/rotated), `.xlsx`, `.xlsm`, `.png`, `.jpg`, `.jpeg`, `.webp`, and `.zip` archives containing any combination of the above (up to `25` files, `50 MB/file`, `150 MB` total).
- **API Endpoints (`backend/main.py`):**
  - `GET /api/health` — Service health and configured AI provider status.
  - `POST /api/analyze` — Accepts multipart `files` (and optional `X-Gemini-API-Key` header), returns `{ "job_id": "..." }`.
  - `GET /api/status/{job_id}` — Stage (`1–6`), progress message, status, and result payload upon completion.
  - `GET /api/results/{job_id}` — Full `MasterTenderOutput` JSON once completed.
  - `GET /api/jobs/{job_id}/asset/{asset_name}` — Serves rendered PNG/JPG images for the Evidence Drawer.
  - `GET /api/export/{job_id}/json` — Downloads `tenderlens_output.json`.
  - `GET /api/export/{job_id}/excel` — Downloads `tenderlens_report.xlsx`.

---

## 7. Local Setup & Testing (Windows / macOS / Linux)

### Prerequisites
- **Python 3.11+** and **Node.js 20+** (only needed for building frontend assets if `frontend/dist/` is not built yet).

### Steps
1. **Configure API Key:**  
   Copy `backend/.env.example` to `backend/.env` and add a free [Google AI Studio](https://aistudio.google.com/) `GEMINI_API_KEY` (and optional `GROQ_API_KEY` / `OPENROUTER_API_KEY` fallback), or enter a key directly in the web UI.
2. **Build Frontend (one-time):**
   ```bash
   cd frontend
   npm install
   npm run build
   ```
3. **Start the Single-Service App:**
   - **Windows:** double-click `run.bat`
   - **macOS / Linux:** `chmod +x run.sh && ./run.sh`
   - Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)**
4. **Run Unit Tests (9 deterministic tests covering SI conversion, quarantine, amendment key isolation, physics checks, precedence, and ZIP E2E):**
   ```bash
   # Windows
   backend\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v

   # macOS / Linux
   backend/.venv/bin/python -m unittest discover -s backend/tests -v
   ```

---

## 8. Production Deployment (Docker / Render)

TenderLens packages as a **single container** (`Dockerfile` + `.dockerignore` + `render.yaml`) using a multi-stage build (Node 22 builds `frontend/dist/`, Python 3.11-slim serves both FastAPI API and static React bundle on `${PORT:-8000}`):

1. Push the repository to GitHub (private/unlisted).
2. Connect to [Render](https://render.com) using `render.yaml` (`runtime: docker`, `healthCheckPath: /api/health`) or deploy the `Dockerfile` on any container platform (e.g., Hugging Face Spaces with `PORT=7860`).
3. Set `GEMINI_API_KEY` (and optional `OPENROUTER_API_KEY` / `GROQ_API_KEY`) in host Environment Variables so end users do not need to supply keys manually.

---

## 9. Repository Layout & Confidentiality

```text
tenderlens/
├── backend/
│   ├── core/            # Config, Pydantic schema, AI provider chain + cache, atomic job store
│   ├── ingest/          # Universal router, fast word-box PDF/scan reader, Excel & image readers
│   ├── pipeline/        # Role classifier, pump & condition extractors, corrigendum engine, validator
│   ├── export/          # Styled multi-sheet Excel exporter
│   ├── tests/           # Unit & end-to-end ZIP/API test suite
│   ├── .env.example     # Safe template for API keys & CORS origins
│   ├── main.py          # FastAPI API + static SPA serving
│   └── requirements.txt
├── frontend/            # React 18 + Vite + Tailwind CSS + Framer Motion UI
├── Dockerfile           # Multi-stage production container build
├── render.yaml          # Render deployment blueprint
├── run.bat / run.sh     # One-click local launchers for non-programmers
└── README.md
```

> **Confidentiality Notice:** Per challenge rules, private tender packs (`sample_data/`), API secrets (`.env`), challenge briefs (`*.pdf`), and temporary job/cache files are excluded via `.gitignore` and `.dockerignore` and are never committed to this repository.
