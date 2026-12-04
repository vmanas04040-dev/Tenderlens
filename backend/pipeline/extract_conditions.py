"""Full-pack sweep for non-technical bidding conditions (Part B)."""

from __future__ import annotations

import re
from typing import Optional
from pydantic import BaseModel, Field

from core.llm import LLMClient
from core.schema import EvidenceRef, PageBlock, PageStore, TenderCondition
from pipeline.extract_pumps import _chunk_blocks_by_clauses, _format_blocks


class _ConditionBatch(BaseModel):
    conditions: list[TenderCondition] = Field(default_factory=list)


_REGEX_CONDITIONS = [
    ("deposit_emd", "Earnest Money Deposit (EMD)", re.compile(r"(?:earnest money|emd)[^\n.]{0,160}", re.IGNORECASE)),
    ("deadline", "Bid Submission / Opening Deadline", re.compile(r"(?:last date|submission|closing|opening date)[^\n.]{0,160}", re.IGNORECASE)),
    ("eligibility", "Bidder Eligibility / Qualification", re.compile(r"(?:turnover|experience|eligible|disqualified|blacklisted)[^\n.]{0,160}", re.IGNORECASE)),
    ("penalty_ld", "Liquidated Damages / Penalty", re.compile(r"(?:liquidated damages|penalty|delay)[^\n.]{0,160}", re.IGNORECASE)),
]


def _regex_conditions_baseline(store: PageStore) -> list[TenderCondition]:
    """Deterministic no-AI fallback for non-technical conditions."""
    results: list[TenderCondition] = []
    idx = 1
    seen_quotes: set[str] = set()
    for block in store.blocks:
        if not block.text.strip():
            continue
        for cat, title, pattern in _REGEX_CONDITIONS:
            for m in pattern.finditer(block.text):
                quote = " ".join(m.group(0).split())
                if quote.lower() in seen_quotes or len(quote) < 15:
                    continue
                seen_quotes.add(quote.lower())
                results.append(
                    TenderCondition(
                        id=f"COND-{idx:02d}",
                        category=cat,  # type: ignore[arg-type]
                        severity="ROUTINE",
                        title=title,
                        detail=quote,
                        status="vision_only" if block.source_type == "vision_only" else "stated",
                        evidence=[
                            EvidenceRef(
                                file=block.file,
                                page_or_sheet=block.page_or_sheet,
                                block_id=block.block_id,
                                quote=quote,
                            )
                        ],
                    )
                )
                idx += 1
                if idx > 40:
                    return results
    return results


def extract_conditions(store: PageStore, llm: Optional[LLMClient] = None) -> list[TenderCondition]:
    """Sweep every file in the pack (including BOQ notes & Corrigendums) for bidding conditions."""
    relevant_blocks = [
        b for b in store.blocks
        if b.text.strip() and any(f.filename == b.file and f.status == "processed" for f in store.files)
    ]
    if not relevant_blocks:
        return []

    collected: list[TenderCondition] = []
    if llm is not None:
        chunks = _chunk_blocks_by_clauses(relevant_blocks, max_chars=24000)
        for idx, chunk in enumerate(chunks):
            prompt = (
                "Extract ALL non-technical bidding conditions from this tender chunk.\n"
                "Cover: eligibility & qualification, deadlines, EMD/deposits/fees, required submission documents/forms, "
                "penalties/liquidated damages, payment & contract terms, site/delivery conditions, and special bidding mandates.\n"
                "CRITICAL RULES:\n"
                "1. Do NOT use a fixed checklist—capture whatever unusual or specific conditions appear.\n"
                "2. Set `severity`: 'CRITICAL' ONLY if missing/violating it causes bid rejection/disqualification/forfeiture, 'IMPORTANT' for major financial/schedule terms, 'ROUTINE' for standard terms.\n"
                "3. Extract `amount_inr` (numeric INR if stated) and `deadline_iso` (ISO 8601 string if a date/time is stated).\n"
                "4. Every condition MUST include `evidence` with exact `file`, `page_or_sheet`, `clause_or_cell`, and verbatim `quote`.\n\n"
                f"TENDER CHUNK {idx + 1}:\n{_format_blocks(chunk)}"
            )
            batch = llm.generate_structured(
                f"conditions::{store.tender_id}::c{idx}",
                prompt,
                _ConditionBatch,
            )
            if batch and batch.conditions:
                collected.extend(batch.conditions)

    if not collected:
        collected = _regex_conditions_baseline(store)

    # Deduplicate by normalized title + detail prefix and assign sequential IDs
    deduped: list[TenderCondition] = []
    seen: set[str] = set()
    for cond in collected:
        sig = f"{cond.category}|{' '.join(cond.title.lower().split())}|{' '.join(cond.detail.lower().split()[:8])}"
        if sig in seen:
            continue
        seen.add(sig)
        cond.id = f"COND-{len(deduped) + 1:02d}"
        deduped.append(cond)

    return deduped
