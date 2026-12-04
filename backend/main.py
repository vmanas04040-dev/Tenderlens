"""FastAPI server for TenderLens (API + static React frontend serving)."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import BackgroundTasks, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from core import config
from core.jobs import create_job, load_job, save_job, update_job_progress
from export.excel_exporter import export_to_excel_bytes
from pipeline.runner import run_pipeline

app = FastAPI(title="TenderLens API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _process_job(job_id: str, work_dir: Path, file_paths: list[Path], gemini_key: Optional[str]) -> None:
    try:
        result = run_pipeline(
            file_paths=file_paths,
            gemini_api_key=gemini_key,
            on_progress=lambda stage, msg: update_job_progress(job_id, stage, msg),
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
def health() -> dict[str, str]:
    return {"status": "ok", "service": "tenderlens"}


@app.post("/api/analyze")
async def analyze_tender(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    x_gemini_api_key: Optional[str] = Header(default=None, alias="X-Gemini-API-Key"),
) -> dict[str, str]:
    if not files:
        raise HTTPException(status_code=400, detail="Please upload at least one tender file.")

    job = create_job()
    work_dir = Path(tempfile.mkdtemp(prefix=f"tenderlens_{job.job_id}_"))
    saved_paths: list[Path] = []

    for upload in files:
        safe_name = Path(upload.filename or "unnamed_file").name
        dest = work_dir / safe_name
        content = await upload.read()
        dest.write_bytes(content)
        saved_paths.append(dest)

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
