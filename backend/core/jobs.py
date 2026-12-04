"""Persistent JSON-backed background job tracker with atomic writes and TTL cleanup."""

from __future__ import annotations

import json
import os
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Literal, Optional
from pydantic import BaseModel

from core import config
from core.schema import MasterTenderOutput

_JOB_ID_RE = re.compile(r"^[a-f0-9]{12}$")


class JobState(BaseModel):
    job_id: str
    status: Literal["running", "completed", "failed"] = "running"
    stage: int = 1
    message: str = "Queued..."
    error: Optional[str] = None
    result: Optional[MasterTenderOutput] = None


def _job_path(job_id: str) -> Path:
    if not _JOB_ID_RE.match(job_id):
        raise ValueError("Invalid job ID format")
    return config.JOBS_DIR / f"{job_id}.json"


def prune_old_jobs(max_age_seconds: int = 86400) -> None:
    """Remove expired job files and asset folders to keep container storage bounded."""
    now = time.time()
    for entry in config.JOBS_DIR.iterdir():
        try:
            if now - entry.stat().st_mtime > max_age_seconds:
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=True)
                else:
                    entry.unlink(missing_ok=True)
        except Exception:
            pass


def create_job() -> JobState:
    prune_old_jobs()
    job_id = uuid.uuid4().hex[:12]
    state = JobState(job_id=job_id)
    save_job(state)
    return state


def save_job(state: JobState) -> None:
    """Atomically write job JSON so concurrent polling reads never observe partial files."""
    target = _job_path(state.job_id)
    tmp_path = target.with_suffix(".json.tmp")
    tmp_path.write_text(state.model_dump_json(indent=2), encoding="utf-8")
    os.replace(tmp_path, target)


def load_job(job_id: str) -> Optional[JobState]:
    try:
        path = _job_path(job_id)
    except ValueError:
        return None
    if not path.exists():
        return None
    return JobState.model_validate(json.loads(path.read_text(encoding="utf-8")))


def update_job_progress(job_id: str, stage: int, message: str) -> None:
    state = load_job(job_id)
    if state:
        state.stage = stage
        state.message = message
        save_job(state)
