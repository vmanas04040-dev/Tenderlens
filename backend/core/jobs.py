"""Persistent JSON-backed background job tracker for TenderLens."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Literal, Optional
from pydantic import BaseModel

from core import config
from core.schema import MasterTenderOutput


class JobState(BaseModel):
    job_id: str
    status: Literal["running", "completed", "failed"] = "running"
    stage: int = 1
    message: str = "Queued..."
    error: Optional[str] = None
    result: Optional[MasterTenderOutput] = None


def _job_path(job_id: str) -> Path:
    return config.JOBS_DIR / f"{job_id}.json"


def create_job() -> JobState:
    job_id = uuid.uuid4().hex[:12]
    state = JobState(job_id=job_id)
    save_job(state)
    return state


def save_job(state: JobState) -> None:
    _job_path(state.job_id).write_text(state.model_dump_json(indent=2), encoding="utf-8")


def load_job(job_id: str) -> Optional[JobState]:
    path = _job_path(job_id)
    if not path.exists():
        return None
    return JobState.model_validate(json.loads(path.read_text(encoding="utf-8")))


def update_job_progress(job_id: str, stage: int, message: str) -> None:
    state = load_job(job_id)
    if state:
        state.stage = stage
        state.message = message
        save_job(state)
