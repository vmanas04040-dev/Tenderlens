"""End-to-end 6-stage pipeline runner with stage progress callbacks."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from core.llm import LLMClient
from core.schema import MasterTenderOutput
from ingest.router import ingest_pack
from pipeline.amendments import apply_amendments, extract_amendments
from pipeline.classify import classify_store, extract_precedence_order
from pipeline.extract_conditions import extract_conditions
from pipeline.extract_pumps import extract_pumps
from pipeline.validate import validate_tender

ProgressCallback = Optional[Callable[[int, str], None]]


def run_pipeline(
    file_paths: list[Path],
    gemini_api_key: Optional[str] = None,
    on_progress: ProgressCallback = None,
) -> MasterTenderOutput:
    """Execute the full TenderLens pipeline and return MasterTenderOutput."""

    def _step(stage: int, msg: str) -> None:
        if on_progress:
            on_progress(stage, msg)

    llm = LLMClient(gemini_api_key=gemini_api_key)
    has_any_ai = bool(llm.gemini_api_key or llm.groq_api_key or llm.openrouter_api_key)

    _step(1, "Ingesting files, detecting scans, and quarantining hidden sheets...")
    store, ingest_issues = ingest_pack(file_paths, llm=llm if has_any_ai else None, run_vision=True)

    _step(2, "Classifying document roles, precedence order, and cross-references...")
    classify_issues = classify_store(store)
    precedence = extract_precedence_order(store)

    _step(3, "Extracting pumps, isolating non-pumps, and sweeping conditions...")
    pumps, other_equip, existing_equip, pump_issues = extract_pumps(store, llm=llm if has_any_ai else None)
    conditions = extract_conditions(store, llm=llm if has_any_ai else None)

    _step(4, "Applying Corrigendum patches and precedence rules...")
    amendments = extract_amendments(store, llm=llm if has_any_ai else None)
    apply_amendments(pumps, conditions, amendments)

    _step(5, "Running deterministic quote, SI unit, physics, and severity checks...")
    val_issues = validate_tender(store, pumps, conditions)

    all_issues = ingest_issues + classify_issues + pump_issues + val_issues

    _step(6, "Finalizing database-ready Master JSON and Excel report...")
    return MasterTenderOutput(
        schema_version="1.0",
        tender_id=store.tender_id,
        analyzed_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        provider_used=llm.last_provider_used if has_any_ai else "regex_baseline",
        files=store.files,
        pumps=pumps,
        conditions=conditions,
        issues=all_issues,
        other_equipment=other_equip,
        existing_equipment=existing_equip,
        amendments=amendments,
        precedence_order=precedence,
        coverage_map=store.coverage_map,
    )
