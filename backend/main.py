"""FastAPI server for TenderLens (API + static React frontend serving)."""

from __future__ import annotations

import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Optional

from fastapi import BackgroundTasks, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from core import config
from core.jobs import create_job, load_job, save_job, update_job_progress
from export.excel_exporter import export_to_excel_bytes
from pipeline.runner import run_pipeline

SUPPORTED_EXTS = {".pdf", ".xlsx", ".xlsm", ".png", ".jpg", ".jpeg", ".webp"}
MAX_UPLOAD_FILES = 25
MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_TOTAL_BYTES = 150 * 1024 * 1024

app = FastAPI(title="TenderLens API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _unpack_zip_safely(zip_path: Path, target_dir: Path) -> list[Path]:
    """Extract supported tender files from a .zip archive with zip-slip & size protection."""
    extracted: list[Path] = []
    uncompressed_total = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            member_name = Path(member.filename).name
            if not member_name or member_name.startswith(".") or "__MACOSX" in member.filename:
                continue
            if Path(member_name).suffix.lower() not in SUPPORTED_EXTS:
                continue
            uncompressed_total += member.file_size
            if member.file_size > MAX_FILE_BYTES or uncompressed_total > MAX_TOTAL_BYTES:
                raise HTTPException(status_code=413, detail="ZIP archive exceeds maximum allowed size (150 MB).")
            dest = (target_dir / member_name).resolve()
            if not str(dest).startswith(str(target_dir.resolve())):
                continue
            with zf.open(member) as src, dest.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            extracted.append(dest)
            if len(extracted) >= MAX_UPLOAD_FILES:
                break
    return extracted


def _process_job(job_id: str, work_dir: Path, file_paths: list[Path], gemini_key: Optional[str]) -> None:
    try:
        asset_dir = config.JOBS_DIR / f"{job_id}_assets"
        result = run_pipeline(
            file_paths=file_paths,
            gemini_api_key=gemini_key,
            on_progress=lambda stage, msg: update_job_progress(job_id, stage, msg),
            asset_dir=asset_dir,
            asset_url_prefix=f"/api/jobs/{job_id}/asset",
        )
        state = load_job(job_id)
        if state:
            state.status = "completed"
            state.stage = 6
            state.message = "Analysis complete."
            state.result = result
            save_job(state)
    except Exception as exc:
        state = load_job(job_id)
        if state:
            state.status = "failed"
            state.error = str(exc)
            state.message = f"Pipeline failed: {exc}"
            save_job(state)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "tenderlens",
        "providers_configured": {
            "gemini": bool(config.GEMINI_API_KEY),
            "groq": bool(config.GROQ_API_KEY),
            "openrouter": bool(config.OPENROUTER_API_KEY),
        },
    }


@app.post("/api/analyze")
async def analyze_tender(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    x_gemini_api_key: Optional[str] = Header(default=None, alias="X-Gemini-API-Key"),
) -> dict[str, str]:
    if not files:
        raise HTTPException(status_code=400, detail="Please upload at least one tender file.")
    if len(files) > MAX_UPLOAD_FILES:
        raise HTTPException(status_code=400, detail=f"Too many files (max {MAX_UPLOAD_FILES}).")

    job = create_job()
    work_dir = Path(tempfile.mkdtemp(prefix=f"tenderlens_{job.job_id}_"))
    saved_paths: list[Path] = []
    total_bytes = 0

    try:
        for upload in files:
            safe_name = Path(upload.filename or "unnamed_file").name
            data = await upload.read()
            if len(data) > MAX_FILE_BYTES:
                raise HTTPException(status_code=413, detail=f"File '{safe_name}' exceeds 50 MB limit.")
            total_bytes += len(data)
            if total_bytes > MAX_TOTAL_BYTES:
                raise HTTPException(status_code=413, detail="Total upload exceeds 150 MB limit.")

            dest = work_dir / safe_name
            dest.write_bytes(data)
            if dest.suffix.lower() == ".zip":
                saved_paths.extend(_unpack_zip_safely(dest, work_dir))
                dest.unlink(missing_ok=True)
            elif dest.suffix.lower() in SUPPORTED_EXTS or dest.suffix == "":
                saved_paths.append(dest)
    except HTTPException:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise

    if not saved_paths:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail="No supported tender files (.pdf, .xlsx, .png, .jpg) found.")

    background_tasks.add_task(_process_job, job.job_id, work_dir, saved_paths, x_gemini_api_key)
    return {"job_id": job.job_id}


@app.get("/api/status/{job_id}")
def get_status(job_id: str) -> dict:
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job.model_dump()


@app.get("/api/results/{job_id}")
def get_results(job_id: str) -> dict:
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.status != "completed" or not job.result:
        raise HTTPException(status_code=409, detail=f"Job status is '{job.status}'.")
    return job.result.model_dump()


@app.get("/api/jobs/{job_id}/asset/{asset_name}")
def get_job_asset(job_id: str, asset_name: str) -> FileResponse:
    safe_job = Path(job_id).name
    safe_asset = Path(asset_name).name
    asset_path = config.JOBS_DIR / f"{safe_job}_assets" / safe_asset
    if not asset_path.exists() or not asset_path.is_file():
        raise HTTPException(status_code=404, detail="Asset not found.")
    return FileResponse(str(asset_path))


@app.get("/api/export/{job_id}/json")
def export_json(job_id: str) -> Response:
    job = load_job(job_id)
    if not job or not job.result:
        raise HTTPException(status_code=404, detail="Completed job result not found.")
    return Response(
        content=job.result.model_dump_json(indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="tenderlens_output.json"'},
    )


@app.get("/api/export/{job_id}/excel")
def export_excel(job_id: str) -> Response:
    job = load_job(job_id)
    if not job or not job.result:
        raise HTTPException(status_code=404, detail="Completed job result not found.")
    xls_bytes = export_to_excel_bytes(job.result)
    return Response(
        content=xls_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="tenderlens_report.xlsx"'},
    )


# Serve built React frontend if available (single-service deployment)
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
