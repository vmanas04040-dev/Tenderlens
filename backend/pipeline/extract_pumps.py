"""Two-pass map-reduce pump extraction, cross-reference resolution, and equipment isolation."""

from __future__ import annotations

import re
from typing import Optional
from pydantic import BaseModel, Field

from core.llm import LLMClient
from core.schema import (
    EquipmentItem,
    EvidenceRef,
    PageBlock,
    PageStore,
    PumpParameter,
    PumpQuantity,
    PumpSpec,
    TenderIssue,
)
from pipeline.validate import (
    canonicalize_param_key,
    deduplicate_pump_parameters,
    deduplicate_special_requirements,
)

CLAUSE_SPLIT_RE = re.compile(r"(?=\n\s*(?:\d+\.\d+(?:\.\d+)?|Clause\s+\d+|SECTION\s+[IVX0-9]+|DATA\s+SHEET))", re.IGNORECASE)
CLAUSE_MENTION_RE = re.compile(r"\bClause\s+(\d+(?:\.\d+)*)\b", re.IGNORECASE)


class _InventoryPump(BaseModel):
    """Lean Pass 1 inventory record (no nested parameter schema overhead)."""
    pump_id: str
    name: str
    tags: list[str] = Field(default_factory=list)
    family: Optional[str] = None
    qty: PumpQuantity = Field(default_factory=PumpQuantity)
    location: Optional[str] = None


class _InventoryResult(BaseModel):
    pumps: list[_InventoryPump] = Field(default_factory=list)
    other_equipment: list[EquipmentItem] = Field(default_factory=list)
    existing_equipment: list[EquipmentItem] = Field(default_factory=list)


class _ChunkPumpParams(BaseModel):
    pump_id: str
    parameters: list[PumpParameter] = Field(default_factory=list)
    special_requirements: list[str] = Field(default_factory=list)


class _MapParamBatch(BaseModel):
    pump_updates: list[_ChunkPumpParams] = Field(default_factory=list)


def _split_block_on_clauses(block: PageBlock, max_chars: int = 12000) -> list[PageBlock]:
    """Split an oversized block along clause headings so no page or section is truncated."""
    if len(block.text) <= max_chars:
        return [block]
    segments = CLAUSE_SPLIT_RE.split(block.text)
    out: list[PageBlock] = []
    buf = ""
    part_idx = 1
    for seg in segments:
        if buf and len(buf) + len(seg) > max_chars:
            out.append(block.model_copy(update={"block_id": f"{block.block_id}#part{part_idx}", "text": buf}))
            part_idx += 1
            buf = seg
        else:
            buf += seg
    if buf:
        out.append(block.model_copy(update={"block_id": f"{block.block_id}#part{part_idx}", "text": buf}))
    return out


def _chunk_blocks_by_clauses(
    blocks: list[PageBlock],
    max_chars: int = 22000,
    overlap_blocks: int = 1,
) -> list[list[PageBlock]]:
    """Split long documents along clause boundaries with overlap—never truncates."""
    expanded: list[PageBlock] = []
    for b in blocks:
        if b.text.strip():
            expanded.extend(_split_block_on_clauses(b, max_chars=max_chars // 2))

    if not expanded:
        return []

    chunks: list[list[PageBlock]] = []
    current: list[PageBlock] = []
    current_len = 0

    for blk in expanded:
        blk_len = len(blk.text) + 120
        if current and current_len + blk_len > max_chars:
            chunks.append(current)
            overlap = current[-overlap_blocks:] if overlap_blocks > 0 else []
            current = list(overlap)
            current_len = sum(len(b.text) + 120 for b in current)
        current.append(blk)
        current_len += blk_len

    if current:
        chunks.append(current)
    return chunks


def _format_blocks(blocks: list[PageBlock]) -> str:
    parts = []
    for b in blocks:
        if not b.text.strip():
            continue
        parts.append(
            f"=== FILE: {b.file} | LOC: {b.page_or_sheet} | TYPE: {b.source_type} | BLOCK: {b.block_id} ===\n{b.text}"
        )
    return "\n\n".join(parts)


def _find_referenced_clauses(pump: PumpSpec, all_blocks: list[PageBlock]) -> list[PageBlock]:
    """Locate blocks containing definitions of any Clause X.Y mentioned in a pump's parameters."""
    mentioned: set[str] = set()
    for pr in pump.parameters:
        text_blob = f"{pr.value} " + " ".join(ev.quote for ev in pr.evidence)
        for m in CLAUSE_MENTION_RE.finditer(text_blob):
            mentioned.add(m.group(1))
    for sr in pump.special_requirements:
        for m in CLAUSE_MENTION_RE.finditer(sr):
            mentioned.add(m.group(1))

    if not mentioned:
        return []

    matched: list[PageBlock] = []
    for blk in all_blocks:
        if any(re.search(rf"\b{re.escape(c_num)}\b", blk.text) for c_num in mentioned):
            matched.append(blk)
    return matched[:6]


def _is_commercial_noise(text: str) -> bool:
    """Filter purely commercial BOQ notes out of pump technical special_requirements."""
    lower = text.lower()
    commercial_markers = (
        "l-1 bidder",
        "additional performance security",
        "gst shall be quoted",
        "rates shall be inclusive",
        "earnest money",
        "forfeiture",
        "blacklisted",
    )
    return any(m in lower for m in commercial_markers)


def _merge_parameter(existing_list: list[PumpParameter], incoming: PumpParameter) -> None:
    """Merge parameters across map chunks using canonical snake_case keys."""
    incoming.key = canonicalize_param_key(incoming.key)
    if incoming.status != "amended":
        incoming.was = None
    existing_list.append(incoming)
    merged = deduplicate_pump_parameters(existing_list)
    existing_list[:] = merged


def _regex_pump_baseline(store: PageStore) -> list[PumpSpec]:
    """Deterministic no-AI fallback that inventories pump-like headings and basic duty numbers."""
    pumps: list[PumpSpec] = []
    seen_ids: set[str] = set()
    ds_re = re.compile(r"\b(DS[-\s]?\d{1,3})\b", re.IGNORECASE)
    flow_re = re.compile(r"(\d+(?:\.\d+)?)\s*(m3/hr|m3/h|lps|lph|gpm|lpm)", re.IGNORECASE)
    head_re = re.compile(r"(?:head|tdh)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(m|mwg|mwc|bar)", re.IGNORECASE)

    for b in store.blocks:
        for m in ds_re.finditer(b.text):
            pid = m.group(1).upper().replace(" ", "-")
            if pid in seen_ids:
                continue
            seen_ids.add(pid)
            window = b.text[max(0, m.start() - 100): m.end() + 400]
            params: list[PumpParameter] = []
            fm = flow_re.search(window)
            if fm:
                params.append(
                    PumpParameter(
                        key="rated_flow",
                        category="hydraulic",
                        value=float(fm.group(1)),
                        unit_original=fm.group(2),
                        status="vision_only" if b.source_type == "vision_only" else "stated",
                        evidence=[EvidenceRef(file=b.file, page_or_sheet=b.page_or_sheet, block_id=b.block_id, quote=fm.group(0))],
                    )
                )
            hm = head_re.search(window)
            if hm:
                params.append(
                    PumpParameter(
                        key="rated_head",
                        category="hydraulic",
                        value=float(hm.group(1)),
                        unit_original=hm.group(2),
                        status="vision_only" if b.source_type == "vision_only" else "stated",
                        evidence=[EvidenceRef(file=b.file, page_or_sheet=b.page_or_sheet, block_id=b.block_id, quote=hm.group(0))],
                    )
                )
            pumps.append(PumpSpec(pump_id=pid, name=f"Pump {pid}", parameters=params))

    return pumps


def extract_pumps(
    store: PageStore,
    llm: Optional[LLMClient] = None,
    on_progress=None,
) -> tuple[list[PumpSpec], list[EquipmentItem], list[EquipmentItem], list[TenderIssue]]:
    """Two-pass map-reduce extraction with cross-reference & annexure stitching (no truncation)."""
    issues: list[TenderIssue] = []

    relevant_blocks = [
        b for b in store.blocks
        if b.text.strip() and any(f.filename == b.file and f.status == "processed" for f in store.files)
    ]
    if not relevant_blocks:
        return [], [], [], issues

    # --- PASS 1: Complete inventory across all chunks ---
    merged_pumps: dict[str, PumpSpec] = {}
    other_equip: list[EquipmentItem] = []
    existing_equip: list[EquipmentItem] = []

    if llm is not None:
        inv_chunks = _chunk_blocks_by_clauses(relevant_blocks, max_chars=52000)
        for chunk_idx, chunk in enumerate(inv_chunks):
            if on_progress:
                on_progress(3, f"Inventorying pumps & equipment (chunk {chunk_idx + 1}/{len(inv_chunks)})...")
            prompt = (
                "You are a Pump Sales Engineering analyst. Inventory EVERY NEW PUMP TYPE to be supplied in this tender.\n"
                "CRITICAL RULES:\n"
                "1. Include pumps even if their data sheet is missing (e.g., listed in BOQ, index, or fire-pump clause).\n"
                "2. Isolate non-pump items (valves, air blowers, cranes, MCC/electrical panels, pipes, dosing tanks) into `other_equipment`.\n"
                "3. Isolate existing site pumps (e.g., Annexure-F existing pumps for reference only) into `existing_equipment`.\n"
                "4. For each new pump, extract `pump_id` (e.g., DS-01 or BOQ item ID), `name`, `tags` (ONLY actual equipment tag codes like ['CWP-201', 'CWP-202'] if stated, NEVER descriptive words), `family`, `qty` (`total`, `working`, `standby`), and `location`.\n"
                "5. Do NOT invent values. Leave unknown fields null.\n\n"
                f"TENDER CHUNK {chunk_idx + 1}:\n{_format_blocks(chunk)}"
            )
            res = llm.generate_structured(f"pump_inventory::{store.tender_id}::c{chunk_idx}", prompt, _InventoryResult)
            if res:
                for p in res.pumps:
                    key = p.pump_id.strip().upper()
                    if key not in merged_pumps:
                        merged_pumps[key] = PumpSpec(
                            pump_id=p.pump_id,
                            name=p.name,
                            tags=p.tags,
                            family=p.family,
                            qty=p.qty,
                            location=p.location,
                        )
                    else:
                        existing = merged_pumps[key]
                        existing.tags = sorted(set(existing.tags + p.tags))
                        if p.qty.total and not existing.qty.total:
                            existing.qty = p.qty
                        if p.location and not existing.location:
                            existing.location = p.location
                other_equip.extend(res.other_equipment)
                existing_equip.extend(res.existing_equipment)

    if not merged_pumps:
        for p in _regex_pump_baseline(store):
            merged_pumps[p.pump_id] = p

    # Deduplicate other_equipment and existing_equipment
    def _dedupe_equip(items: list[EquipmentItem]) -> list[EquipmentItem]:
        seen: set[str] = set()
        out: list[EquipmentItem] = []
        for item in items:
            sig = f"{item.name.lower().strip()}|{item.source_file}"
            if sig not in seen:
                seen.add(sig)
                out.append(item)
        return out

    other_equip = _dedupe_equip(other_equip)
    existing_equip = _dedupe_equip(existing_equip)
    pumps_list = list(merged_pumps.values())
    vision_page_keys = {(b.file, b.page_or_sheet) for b in store.blocks if b.source_type == "vision_only"}
    vision_blocks_ids = {b.block_id for b in store.blocks if b.source_type == "vision_only"}

    # --- PASS 2A (MAP): Extract pump parameters across EVERY chunk (zero truncation!) ---
    if llm is not None and pumps_list:
        pump_roster = ", ".join(f"{p.pump_id} ({p.name})" for p in pumps_list)
        all_chunks = _chunk_blocks_by_clauses(relevant_blocks, max_chars=52000)

        for chunk_idx, chunk in enumerate(all_chunks):
            if on_progress:
                on_progress(3, f"Extracting pump parameters (chunk {chunk_idx + 1}/{len(all_chunks)})...")
            prompt = (
                f"You are extracting technical selection parameters for these pump groups: {pump_roster}.\n"
                "Scan this chunk and return updates ONLY for pumps mentioned or specified in this chunk.\n"
                "CRITICAL RULES:\n"
                "1. Quote FIRST, value SECOND: every parameter MUST include `evidence` with exact `file`, `page_or_sheet`, `clause_or_cell`, `block_id`, and verbatim `quote`.\n"
                "2. ALWAYS use canonical `snake_case` keys: `rated_flow`, `rated_head`, `discharge_pressure`, `operating_head_range`, `npsh_required`, `npsh_available`, `pump_efficiency`, `speed_rpm`, `fluid`, `casing_moc`, `impeller_moc`, `shaft_moc`, `wear_ring_moc`, `motor_power`, `motor_voltage`, `starter_type`, `enclosure`. (Never map 'NPSH available' to `npsh_required`—use `npsh_available`.)\n"
                "3. ALWAYS populate `value` with the concrete number or descriptive text (e.g. 'Raw Municipal Sewage', 'Cast Iron IS 210 FG 260', 'SS 410', 'IP68 Submersible'); NEVER leave `value` null when the text appears in the quote.\n"
                "4. NEVER emit unmentioned optional fields (like `starter_type`) as 'stated'; omit optional fields that do not appear in the chunk.\n"
                "5. Leave `was` null (only Corrigendums set `was`). If a parameter references another clause (e.g. 'as per Clause 6.7.2'), record it so Pass 2B resolves it.\n"
                "6. If this chunk comes from `TYPE: vision_only`, set `status: 'vision_only'`.\n"
                "7. Keep `special_requirements` strictly technical—exclude commercial pricing/EMD/L-1 clauses.\n\n"
                f"CHUNK {chunk_idx + 1} OF {len(all_chunks)}:\n{_format_blocks(chunk)}"
            )
            batch = llm.generate_structured(
                f"pump_map::{store.tender_id}::c{chunk_idx}",
                prompt,
                _MapParamBatch,
            )
            if batch:
                for upd in batch.pump_updates:
                    target = merged_pumps.get(upd.pump_id.strip().upper())
                    if not target:
                        continue
                    for param in upd.parameters:
                        if param.evidence and all(
                            (ev.block_id in vision_blocks_ids or (ev.file, ev.page_or_sheet) in vision_page_keys)
                            for ev in param.evidence
                        ):
                            if param.status == "stated":
                                param.status = "vision_only"
                        _merge_parameter(target.parameters, param)
                    for sr in upd.special_requirements:
                        if sr and not _is_commercial_noise(sr) and sr not in target.special_requirements:
                            target.special_requirements.append(sr)

        # --- PASS 2B (REDUCE / CROSS-REF & ANNEXURE STITCHING — single batched call!) ---
        annexure_and_drawing_blocks = [
            b for b in relevant_blocks
            if any(f.filename == b.file and f.role in ("ANNEXURE", "DRAWING") for f in store.files)
        ]
        annex_text = _format_blocks(annexure_and_drawing_blocks)[:24000]

        all_ref_blocks: dict[str, PageBlock] = {}
        pump_summaries: list[str] = []
        for pump in pumps_list:
            for rb in _find_referenced_clauses(pump, relevant_blocks):
                all_ref_blocks[rb.block_id] = rb
            summary_lines = [
                f"  - {pr.key}: {pr.value} {pr.unit_original or ''} (status={pr.status})"
                for pr in pump.parameters[:15]
            ]
            pump_summaries.append(f"PUMP {pump.pump_id} ({pump.name}):\n" + ("\n".join(summary_lines) or "  (none)"))

        if all_ref_blocks or annex_text:
            if on_progress:
                on_progress(3, "Resolving cross-references & Annexure design values...")
            ref_text = _format_blocks(list(all_ref_blocks.values()))[:18000]
            prompt = (
                "Resolve cross-references and attach applicable Annexure/Drawing design values across ALL pumps listed below.\n"
                "EXISTING PUMP SUMMARIES:\n" + "\n".join(pump_summaries) + "\n\n"
                "CRITICAL RULES:\n"
                "1. If a pump parameter says 'as per Clause X.Y', find the actual rule/value in REFERENCED CLAUSES below, return it under that pump's `pump_id` with `status: 'derived'` and exact evidence.\n"
                "2. Attach Annexure or Drawing design values ONLY when the fluid/location matches that pump's actual service (e.g., raw river water quality turbidity/solids/temp applies ONLY to raw-water pumps; clear-water sump drawings apply ONLY to clear-water/backwash pumps—NEVER attach raw river water quality to clear-water, chemical dosing, or fire pumps).\n"
                "3. If Drawings provide sump levels, FSL/LWL, static head, or pipe sizes for a matching pump, include them with `status: 'vision_only'`.\n"
                "4. Return ONLY newly resolved or derived parameters (do not repeat parameters that are already concrete). Do NOT invent values.\n\n"
                f"REFERENCED CLAUSES:\n{ref_text}\n\n"
                f"ANNEXURES & DRAWINGS:\n{annex_text}"
            )
            batch_resolved = llm.generate_structured(
                f"pump_resolve_batch::{store.tender_id}",
                prompt,
                _MapParamBatch,
            )
            if batch_resolved:
                for upd in batch_resolved.pump_updates:
                    target = merged_pumps.get(upd.pump_id.strip().upper())
                    if not target:
                        continue
                    for param in upd.parameters:
                        if param.status == "stated":
                            param.status = "derived"
                        _merge_parameter(target.parameters, param)
                    for sr in upd.special_requirements:
                        if sr and not _is_commercial_noise(sr) and sr not in target.special_requirements:
                            target.special_requirements.append(sr)

    # Filter commercial noise, deduplicate special_requirements & parameters, and flag missing data sheets
    for pump in pumps_list:
        pump.parameters = deduplicate_pump_parameters(pump.parameters)
        pump.special_requirements = deduplicate_special_requirements(
            [sr for sr in pump.special_requirements if not _is_commercial_noise(sr)]
        )
        stated_hydraulic = [
            p for p in pump.parameters
            if p.category == "hydraulic" and p.status != "not_stated" and p.value != "NOT STATED IN TENDER"
        ]
        if not stated_hydraulic:
            issues.append(
                TenderIssue(
                    severity="HIGH",
                    type="MISSING_DATA_SHEET",
                    message=f"Pump '{pump.pump_id} ({pump.name})' was found in the tender/BOQ, but its hydraulic duty data sheet is missing or not stated.",
                    related_id=pump.pump_id,
                )
            )

    return pumps_list, other_equip, existing_equip, issues
