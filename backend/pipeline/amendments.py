"""Corrigendum patch extraction and chronological precedence engine."""

from __future__ import annotations

import re
from typing import Optional
from pydantic import BaseModel, Field

from core.llm import LLMClient
from core.schema import AmendmentRecord, PageStore, PumpSpec, TenderCondition


class _PatchList(BaseModel):
    amendments: list[AmendmentRecord] = Field(default_factory=list)


_CORRIGENDUM_REGEX = re.compile(
    r"(?:for|earlier|original)\s*[:\-]?\s*([^\n;]+?)\s+(?:read\s+as|revised\s+to|amended\s+as)\s*[:\-]?\s*([^\n;]+)",
    re.IGNORECASE,
)


def extract_amendments(store: PageStore, llm: Optional[LLMClient] = None) -> list[AmendmentRecord]:
    """Extract structured patches from all CORRIGENDUM files."""
    corrigendum_files = [f.filename for f in store.files if f.role == "CORRIGENDUM"]
    if not corrigendum_files:
        return []

    all_amendments: list[AmendmentRecord] = []
    for fname in corrigendum_files:
        blocks = [b for b in store.blocks if b.file == fname and b.text.strip()]
        from pipeline.extract_pumps import _chunk_blocks_by_clauses, _format_blocks

        if llm is not None and blocks:
            extracted_for_file: list[AmendmentRecord] = []
            for c_idx, chunk in enumerate(_chunk_blocks_by_clauses(blocks, max_chars=22000)):
                prompt = (
                    "Extract every amendment / corrigendum change from this document chunk as structured patches.\n"
                    "For each change, identify:\n"
                    "- target: pump ID (e.g. 'DS-02'), condition category (e.g. 'deadline', 'deposit_emd'), or 'general'\n"
                    "- field: parameter or field name (e.g. 'rated_head', 'rated_flow', 'bid_submission_deadline')\n"
                    "- old_value: original text/value if stated\n"
                    "- new_value: revised text/value\n"
                    f"- source_file: '{fname}'\n"
                    "- issue_date: date of corrigendum if stated\n"
                    "- quote: exact verbatim quote from the text\n\n"
                    f"DOCUMENT CHUNK {c_idx + 1}:\n{_format_blocks(chunk)}"
                )
                res = llm.generate_structured(f"amendments::{fname}::c{c_idx}", prompt, _PatchList)
                if res and res.amendments:
                    extracted_for_file.extend(res.amendments)
            if extracted_for_file:
                all_amendments.extend(extracted_for_file)
                continue

        combined_text = "\n\n".join(f"[{b.page_or_sheet}]\n{b.text}" for b in blocks)

        # Regex baseline fallback when AI is unavailable
        for m in _CORRIGENDUM_REGEX.finditer(combined_text):
            all_amendments.append(
                AmendmentRecord(
                    target="general",
                    field="unspecified_clause",
                    old_value=m.group(1).strip()[:120],
                    new_value=m.group(2).strip()[:120],
                    source_file=fname,
                    quote=m.group(0).strip()[:200],
                )
            )

    return all_amendments


def apply_amendments(
    pumps: list[PumpSpec],
    conditions: list[TenderCondition],
    amendments: list[AmendmentRecord],
) -> None:
    """Apply corrigendum patches in order, preserving `was` audit history."""
    for patch in amendments:
        target_l = patch.target.lower().strip()
        field_l = patch.field.lower().strip()

        # 1. Try matching a pump parameter
        for pump in pumps:
            if target_l in (pump.pump_id.lower(), pump.name.lower()) or target_l in pump.pump_id.lower():
                for param in pump.parameters:
                    if field_l in param.key.lower() or param.key.lower() in field_l:
                        if param.status != "amended":
                            orig = f"{param.value} {param.unit_original or ''}".strip()
                            param.was = patch.old_value or orig
                        param.value = patch.new_value
                        param.status = "amended"
                        break

        # 2. Try matching a condition (e.g. deadline, EMD)
        for cond in conditions:
            if (
                target_l in cond.category.lower()
                or field_l in cond.title.lower()
                or field_l in cond.category.lower()
            ):
                if cond.status != "amended":
                    cond.was = patch.old_value or cond.detail[:120]
                cond.detail = f"{patch.new_value} (Amended via {patch.source_file})"
                cond.status = "amended"
