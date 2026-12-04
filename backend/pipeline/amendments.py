"""Corrigendum patch extraction and chronological precedence engine."""

from __future__ import annotations

import re
from typing import Optional

import dateparser
from pydantic import BaseModel, Field
from rapidfuzz import fuzz

from core.llm import LLMClient
from core.schema import AmendmentRecord, PageStore, PumpSpec, TenderCondition
from pipeline.validate import canonicalize_param_key


class _PatchList(BaseModel):
    amendments: list[AmendmentRecord] = Field(default_factory=list)


_CORRIGENDUM_REGEX = re.compile(
    r"(?:for|earlier|original)\s*[:\-]?\s*([^\n;]+?)\s+(?:read\s+as|revised\s+to|amended\s+as)\s*[:\-]?\s*([^\n;]+)",
    re.IGNORECASE,
)

_FIELD_ALIASES = {
    "rated_head": ("rated_head", "head", "total_head", "rated_tdh", "total_dynamic_head"),
    "rated_flow": ("rated_flow", "flow", "capacity", "flow_capacity", "rated_capacity"),
    "operating_head_range": ("operating_head_range", "head_range"),
    "motor_power": ("motor_power", "motor_rating", "power"),
}


def _keys_match(patch_field_l: str, param_key_l: str) -> bool:
    c_patch = canonicalize_param_key(patch_field_l)
    c_param = canonicalize_param_key(param_key_l)
    if c_patch == c_param:
        return True
    for group in _FIELD_ALIASES.values():
        if c_patch in group and c_param in group:
            return True
    return False


def _score_condition_match(patch: AmendmentRecord, cond: TenderCondition) -> float:
    """Score how specifically a Corrigendum patch targets a given condition."""
    target_l = patch.target.lower().strip()
    cat_l = cond.category.lower().strip()

    # If patch specifies a category target (e.g. 'deadline', 'deposit_emd'), avoid matching unrelated categories
    if target_l in ("deadline", "deposit_emd", "eligibility", "penalty_ld", "payment_contract", "submission_docs", "site_delivery"):
        if target_l != cat_l:
            return 0.0

    field_human = re.sub(r"[_\-]+", " ", patch.field).lower().strip()
    title_l = cond.title.lower().strip()
    detail_l = cond.detail.lower().strip()

    title_score = fuzz.token_set_ratio(field_human, title_l)
    combined_score = fuzz.token_set_ratio(field_human, f"{title_l} {detail_l}")
    score = 0.7 * title_score + 0.3 * combined_score

    # Strong boost if old_value overlaps with the condition's existing text or previous `was`
    if patch.old_value:
        old_l = patch.old_value.lower().strip()
        old_sim = fuzz.partial_ratio(old_l, f"{detail_l} {(cond.was or '').lower()}")
        if old_sim >= 70:
            score += 25.0

    return score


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
            for c_idx, chunk in enumerate(_chunk_blocks_by_clauses(blocks, max_chars=52000)):
                prompt = (
                    "Extract every amendment / corrigendum change from this document chunk as separate structured patches.\n"
                    "Emit ONE separate patch per changed field (never merge two different dates or two pump fields into one patch).\n"
                    "For each change, identify:\n"
                    "- target: pump ID (e.g. 'DS-02'), condition category ('deadline', 'deposit_emd', 'eligibility', 'penalty_ld'), or 'general'\n"
                    "- field: canonical field name (e.g. 'rated_head', 'rated_flow', 'bid_submission_deadline', 'technical_bid_opening_date')\n"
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

        # 1. Try matching a pump parameter (handling canonical key aliases)
        matched_pump = False
        for pump in pumps:
            if target_l in (pump.pump_id.lower(), pump.name.lower()) or target_l in pump.pump_id.lower():
                for param in pump.parameters:
                    if _keys_match(field_l, param.key.lower()):
                        if param.status != "amended":
                            orig = f"{param.value} {param.unit_original or ''}".strip()
                            param.was = patch.old_value or orig
                        param.value = patch.new_value
                        param.status = "amended"
                        matched_pump = True
                if matched_pump:
                    break
        if matched_pump:
            continue

        # 2. Match ONLY the single best-matching condition by field/title + old_value overlap (never wildcard category)
        best_cond: Optional[TenderCondition] = None
        best_score = 0.0
        for cond in conditions:
            score = _score_condition_match(patch, cond)
            if score > best_score:
                best_score = score
                best_cond = cond

        if best_cond is not None and best_score >= 58.0:
            if best_cond.status != "amended":
                best_cond.was = patch.old_value or best_cond.detail[:120]
            best_cond.detail = f"{patch.new_value} (Amended via {patch.source_file})"
            best_cond.status = "amended"
            if best_cond.category == "deadline":
                m_dt = re.search(r"\b(\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})(?:\s*[,(@]?\s*(?:at\s+)?(\d{1,2}:\d{2}))?", patch.new_value, re.IGNORECASE)
                if m_dt:
                    dt_str = f"{m_dt.group(1)} {m_dt.group(2)}" if m_dt.group(2) else m_dt.group(1)
                    parsed_dt = dateparser.parse(dt_str, settings={"DATE_ORDER": "DMY"})
                    if parsed_dt:
                        best_cond.deadline_iso = parsed_dt.isoformat()
