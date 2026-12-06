"""End-to-end 6-stage pipeline runner with stage progress callbacks."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
from pathlib import Path
import re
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


def _save_vision_assets(
    store,
    asset_dir: Optional[Path],
    asset_url_prefix: str,
) -> dict[tuple[str, str], str]:
    """Persist rendered scan/drawing images so the UI can show them inside EvidenceDrawer."""
    url_map: dict[tuple[str, str], str] = {}
    if not asset_dir or not asset_url_prefix:
        return url_map
    asset_dir.mkdir(parents=True, exist_ok=True)
    for idx, blk in enumerate(store.blocks, start=1):
        if blk.image_bytes_b64:
            ext = "jpg" if blk.mime_type == "image/jpeg" else "png"
            safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{idx}_{blk.file}_{blk.page_or_sheet}")
            filename = f"{safe_stem}.{ext}"
            (asset_dir / filename).write_bytes(base64.b64decode(blk.image_bytes_b64))
            url_map[(blk.file, blk.page_or_sheet)] = f"{asset_url_prefix.rstrip('/')}/{filename}"
    return url_map


def run_pipeline(
    file_paths: list[Path],
    gemini_api_key: Optional[str] = None,
    on_progress: ProgressCallback = None,
    asset_dir: Optional[Path] = None,
    asset_url_prefix: str = "",
) -> MasterTenderOutput:
    """Execute the full TenderLens pipeline and return MasterTenderOutput."""

    def _step(stage: int, msg: str) -> None:
        if on_progress:
            on_progress(stage, msg)

    llm = LLMClient(gemini_api_key=gemini_api_key)
    has_any_ai = bool(llm.gemini_api_key or llm.groq_api_key or llm.openrouter_api_key)

    _step(1, "Ingesting files, detecting scans, and quarantining hidden sheets...")
    store, ingest_issues = ingest_pack(
        file_paths,
        llm=llm if has_any_ai else None,
        run_vision=True,
        on_progress=on_progress,
    )
    vision_urls = _save_vision_assets(store, asset_dir, asset_url_prefix)
    # Free base64 image buffers from RAM immediately after saving asset files (critical on 512MB hosts)
    for blk in store.blocks:
        blk.image_bytes_b64 = None

    _step(2, "Classifying document roles, precedence order, and cross-references...")
    classify_issues = classify_store(store)
    precedence = extract_precedence_order(store)

    _step(3, "Extracting pumps, isolating non-pumps, and sweeping conditions...")
    pumps, other_equip, existing_equip, pump_issues = extract_pumps(
        store,
        llm=llm if has_any_ai else None,
        on_progress=on_progress,
    )
    conditions = extract_conditions(store, llm=llm if has_any_ai else None)

    _step(4, "Applying Corrigendum patches and precedence rules...")
    amendments = extract_amendments(store, llm=llm if has_any_ai else None)
    apply_amendments(pumps, conditions, amendments)

    _step(5, "Running deterministic quote, SI unit, physics, and severity checks...")
    val_issues = validate_tender(store, pumps, conditions)

    if vision_urls:
        for p in pumps:
            for param in p.parameters:
                for ev in param.evidence:
                    ev.image_url = vision_urls.get((ev.file, ev.page_or_sheet))
        for cond in conditions:
            for ev in cond.evidence:
                ev.image_url = vision_urls.get((ev.file, ev.page_or_sheet))

    all_issues = ingest_issues + classify_issues + pump_issues + val_issues

    _step(6, "Finalizing database-ready Master JSON and Excel report...")
    ai_providers = [p for p in llm.used_providers if p != "regex"]
    if not has_any_ai or not ai_providers:
        provider_label = "regex_baseline"
    elif "regex" in llm.used_providers:
        provider_label = f"{ai_providers[0]} (+ regex fallback)"
    else:
        provider_label = ai_providers[0]

    return MasterTenderOutput(
        schema_version="1.0",
        tender_id=store.tender_id,
        analyzed_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        provider_used=provider_label,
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
