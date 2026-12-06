"""Universal ingestion router: deduplication, error isolation, and two-step vision."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Optional

from core.llm import LLMClient
from core.schema import FileRecord, PageBlock, PageStore, TenderIssue
from ingest.excel_reader import read_excel
from ingest.image_reader import read_image
from ingest.pdf_reader import read_pdf

logger = logging.getLogger(__name__)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _detect_file_type(path: Path) -> str:
    """Detect file type from magic bytes first, falling back to extension."""
    header = path.read_bytes()[:16]
    if header.startswith(b"%PDF"):
        return "pdf"
    if header.startswith(b"\x89PNG"):
        return "image"
    if header.startswith(b"\xff\xd8\xff"):
        return "image"
    if header.startswith(b"PK\x03\x04"):
        ext = path.suffix.lower()
        if ext in (".xlsx", ".xlsm"):
            return "xlsx"
    ext = path.suffix.lower()
    if ext == ".pdf":
        return "pdf"
    if ext in (".xlsx", ".xlsm"):
        return "xlsx"
    if ext in (".png", ".jpg", ".jpeg", ".webp"):
        return "image"
    return "unknown"


def ingest_pack(
    file_paths: list[Path],
    llm: Optional[LLMClient] = None,
    run_vision: bool = True,
    on_progress=None,
) -> tuple[PageStore, list[TenderIssue]]:
    """Ingest all tender files into a unified PageStore with isolated errors."""
    seen_hashes: set[str] = set()
    file_records: list[FileRecord] = []
    all_blocks: list[PageBlock] = []
    quarantined_all: list[dict[str, str]] = []
    issues: list[TenderIssue] = []

    pack_hasher = hashlib.sha256()
    sorted_paths = sorted(file_paths, key=lambda p: p.name)

    for f_idx, path in enumerate(sorted_paths, start=1):
        filename = path.name
        if on_progress:
            on_progress(1, f"Reading file {f_idx}/{len(sorted_paths)}: {filename}")
        try:
            file_hash = _sha256_file(path)
            pack_hasher.update(file_hash.encode("ascii"))
            if file_hash in seen_hashes:
                file_records.append(
                    FileRecord(
                        filename=filename,
                        sha256=file_hash,
                        status="duplicate_skipped",
                        notes="Exact SHA-256 duplicate of another uploaded file.",
                    )
                )
                continue
            seen_hashes.add(file_hash)

            ftype = _detect_file_type(path)
            if ftype == "pdf":
                blocks, page_count = read_pdf(path, filename, on_progress=on_progress)
                all_blocks.extend(blocks)
                file_records.append(
                    FileRecord(filename=filename, sha256=file_hash, file_type="pdf", pages=page_count)
                )
            elif ftype == "xlsx":
                blocks, quarantined, sheet_count = read_excel(path, filename)
                all_blocks.extend(blocks)
                quarantined_all.extend(quarantined)
                for q in quarantined:
                    issues.append(
                        TenderIssue(
                            severity="HIGH",
                            type="QUARANTINED_SHEET",
                            message=f"Sheet '{q['sheet']}' in {filename} was excluded ({q['reason']}).",
                            source_file=filename,
                        )
                    )
                file_records.append(
                    FileRecord(filename=filename, sha256=file_hash, file_type="xlsx", pages=sheet_count)
                )
            elif ftype == "image":
                blocks = read_image(path, filename)
                all_blocks.extend(blocks)
                file_records.append(
                    FileRecord(filename=filename, sha256=file_hash, file_type="image", pages=1)
                )
            else:
                file_records.append(
                    FileRecord(
                        filename=filename,
                        sha256=file_hash,
                        file_type="unknown",
                        status="corrupt_skipped",
                        notes="Unsupported file format.",
                    )
                )
                issues.append(
                    TenderIssue(
                        severity="LOW",
                        type="INGEST_ERROR",
                        message=f"Unsupported file type skipped: {filename}",
                        source_file=filename,
                    )
                )
        except Exception as exc:
            logger.exception("Failed ingesting %s", filename)
            file_records.append(
                FileRecord(
                    filename=filename,
                    status="corrupt_skipped",
                    notes=str(exc),
                )
            )
            issues.append(
                TenderIssue(
                    severity="HIGH",
                    type="INGEST_ERROR",
                    message=f"Could not read {filename}: {exc}",
                    source_file=filename,
                )
            )

    # Two-step Vision transcription for scanned pages and drawings
    if run_vision:
        vision_blocks = [b for b in all_blocks if b.needs_vision and b.image_bytes_b64]
        for v_idx, block in enumerate(vision_blocks, start=1):
            if on_progress:
                on_progress(1, f"Vision transcribing scan {v_idx}/{len(vision_blocks)}: {block.file} ({block.page_or_sheet})")
            transcribed = None
            if llm is not None:
                transcribed = llm.transcribe_image(
                    block.image_bytes_b64,
                    block.mime_type or "image/png",
                    context_hint=f"File: {block.file}, {block.page_or_sheet}",
                )
            if transcribed:
                block.text = transcribed
                block.needs_vision = False
            else:
                issues.append(
                    TenderIssue(
                        severity="HIGH",
                        type="UNREAD_SCAN",
                        message=f"Scanned page/image '{block.page_or_sheet}' in {block.file} could not be read (no Vision AI provider available).",
                        source_file=block.file,
                    )
                )

    # Build initial per-page coverage map
    coverage_map: dict[str, str] = {}
    for block in all_blocks:
        key = f"{block.file}::{block.page_or_sheet}"
        if block.needs_vision and not block.text:
            coverage_map[key] = "not_read"
        elif block.source_type == "vision_only":
            coverage_map[key] = "vision_transcribed"
        else:
            coverage_map[key] = "digital_extracted"

    store = PageStore(
        tender_id=pack_hasher.hexdigest()[:16],
        files=file_records,
        blocks=all_blocks,
        quarantined_sheets=quarantined_all,
        coverage_map=coverage_map,
    )
    return store, issues
