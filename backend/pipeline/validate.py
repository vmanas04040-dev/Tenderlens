"""Deterministic Python validation: canonical keys, quote grounding, pint SI units, physics, and CRITICAL floor."""

from __future__ import annotations

import re
from typing import Optional

import dateparser
import pint
from rapidfuzz import fuzz

from core import config
from core.schema import (
    EvidenceRef,
    PageStore,
    PumpParameter,
    PumpSpec,
    TenderCondition,
    TenderIssue,
)

MARGIN_RULE_RE = re.compile(
    r"(?:motor\s+(?:rating|power|margin)[^.\n]{0,60}?(\d{1,2})\s*%|(\d{1,2})\s*%\s*margin\s+over\s+(?:bkw|shaft|pump))",
    re.IGNORECASE,
)
EFF_RULE_RE = re.compile(
    r"(?:minimum\s+(?:pump\s+)?efficiency[^.\n]{0,40}?(\d{2}(?:\.\d+)?)\s*%)",
    re.IGNORECASE,
)

# Canonical snake_case dictionary to prevent duplicate aliases across chunks/providers
CANONICAL_PARAM_MAP = {
    "flow": "rated_flow",
    "capacity": "rated_flow",
    "flow_capacity": "rated_flow",
    "rated_capacity": "rated_flow",
    "rated_flow": "rated_flow",
    "discharge_capacity": "rated_flow",
    "head": "rated_head",
    "total_head": "rated_head",
    "total_dynamic_head": "rated_head",
    "rated_total_dynamic_head": "rated_head",
    "tdh": "rated_head",
    "rated_tdh": "rated_head",
    "rated_head": "rated_head",
    "head_range": "operating_head_range",
    "operating_head_range": "operating_head_range",
    "power": "motor_power",
    "motor_power": "motor_power",
    "motor_rating": "motor_power",
    "motor_kw": "motor_power",
    "driver_power": "motor_power",
    "voltage": "motor_voltage",
    "rated_voltage": "motor_voltage",
    "motor_voltage": "motor_voltage",
    "efficiency": "pump_efficiency",
    "pump_efficiency": "pump_efficiency",
    "min_efficiency": "pump_efficiency",
    "minimum_efficiency": "pump_efficiency",
    "speed": "speed_rpm",
    "rpm": "speed_rpm",
    "speed_rpm": "speed_rpm",
    "rated_speed": "speed_rpm",
    "npsh": "npsh_required",
    "npshr": "npsh_required",
    "npsh_required": "npsh_required",
    "npsha": "npsh_available",
    "npsh_a": "npsh_available",
    "npsh_available": "npsh_available",
    "liquid": "fluid",
    "pumped_liquid": "fluid",
    "fluid": "fluid",
    "medium": "fluid",
    "casing": "casing_moc",
    "casing_material": "casing_moc",
    "moc_casing": "casing_moc",
    "casing_moc": "casing_moc",
    "impeller": "impeller_moc",
    "impeller_material": "impeller_moc",
    "moc_impeller": "impeller_moc",
    "impeller_moc": "impeller_moc",
    "shaft": "shaft_moc",
    "shaft_material": "shaft_moc",
    "moc_shaft": "shaft_moc",
    "shaft_moc": "shaft_moc",
    "wear_ring": "wear_ring_moc",
    "moc_wear_ring": "wear_ring_moc",
    "wear_ring_moc": "wear_ring_moc",
    "starter": "starter_type",
    "driver_starter": "starter_type",
    "starter_type": "starter_type",
    "enclosure_protection": "enclosure",
    "motor_enclosure": "enclosure",
    "enclosure": "enclosure",
}

_STATUS_PRIORITY = {
    "amended": 5,
    "derived": 4,
    "vision_only": 3,
    "conflict": 2,
    "stated": 1,
    "not_stated": 0,
}

ureg = pint.UnitRegistry()

# Normalize common engineering unit aliases to pint-compatible expressions
UNIT_ALIASES = {
    "m3/hr": "m**3 / hour",
    "m3/h": "m**3 / hour",
    "cu.m/hr": "m**3 / hour",
    "cum/hr": "m**3 / hour",
    "lps": "liter / second",
    "l/s": "liter / second",
    "lpm": "liter / minute",
    "l/min": "liter / minute",
    "lph": "liter / hour",
    "l/hr": "liter / hour",
    "gpm": "gallon / minute",
    "mwc": "m",
    "mwg": "m",
    "meters": "m",
    "meter": "m",
    "mtr": "m",
    "kw": "kW",
    "hp": "horsepower",
    "bar": "bar",
    "kpa": "kPa",
    "mpa": "MPa",
    "psi": "psi",
    "kg/cm2": "kgf / cm**2",
    "kv": "kV",
    "v": "V",
}


def canonicalize_param_key(raw_key: str) -> str:
    """Convert any free-text parameter label into canonical snake_case key."""
    slug = re.sub(r"[^a-z0-9]+", "_", (raw_key or "").lower()).strip("_")
    return CANONICAL_PARAM_MAP.get(slug, slug or "unknown_param")


def deduplicate_pump_parameters(params: list[PumpParameter]) -> list[PumpParameter]:
    """Canonicalize parameter keys and merge duplicates while keeping best status/evidence."""
    by_key: dict[str, PumpParameter] = {}
    for p in params:
        canon = canonicalize_param_key(p.key)
        p.key = canon
        if canon not in by_key:
            by_key[canon] = p
            continue

        cur = by_key[canon]
        cur_rank = _STATUS_PRIORITY.get(cur.status, 0)
        new_rank = _STATUS_PRIORITY.get(p.status, 0)
        cur_has_val = cur.value is not None and cur.value != "NOT STATED IN TENDER"
        new_has_val = p.value is not None and p.value != "NOT STATED IN TENDER"

        # Merge unique evidence references across duplicates
        seen_ev = {(e.file, e.page_or_sheet, e.quote) for e in cur.evidence}
        merged_ev = list(cur.evidence)
        for ev in p.evidence:
            sig = (ev.file, ev.page_or_sheet, ev.quote)
            if sig not in seen_ev:
                seen_ev.add(sig)
                merged_ev.append(ev)

        if (new_rank > cur_rank) or (new_rank == cur_rank and new_has_val and not cur_has_val):
            p.evidence = merged_ev
            by_key[canon] = p
        else:
            cur.evidence = merged_ev

    return list(by_key.values())


def deduplicate_special_requirements(reqs: list[str]) -> list[str]:
    """Deduplicate special requirements using fuzzy token-set matching (>=85%)."""
    deduped: list[str] = []
    for item in reqs:
        cleaned = " ".join((item or "").split()).strip()
        if not cleaned:
            continue
        matched_idx: Optional[int] = None
        for idx, existing in enumerate(deduped):
            if fuzz.token_set_ratio(cleaned.lower(), existing.lower()) >= 85:
                matched_idx = idx
                break
        if matched_idx is not None:
            if len(cleaned) > len(deduped[matched_idx]):
                deduped[matched_idx] = cleaned
        else:
            deduped.append(cleaned)
    return deduped


def _to_si(value: object, unit_raw: Optional[str], key: str) -> tuple[Optional[float], Optional[str]]:
    """Deterministically convert numeric parameters to SI units via pint (never modifies string values)."""
    if value is None or isinstance(value, bool):
        return None, None
    if "range" in key.lower():
        return None, None

    num: Optional[float] = None
    inferred_unit = unit_raw

    if isinstance(value, (int, float)):
        num = float(value)
    elif isinstance(value, str):
        stripped = value.strip()
        # Only parse strings that clearly start with / express a numeric measurement
        m_range = re.search(r"(\d+(?:\.\d+)?)\s*(?:to|-)\s*(\d+(?:\.\d+)?)\s*([A-Za-z0-9/²³^]+)?", stripped)
        m_with_unit = re.search(
            r"([+-]?\d+(?:\.\d+)?)\s*(m3/hr|m3/h|m3/s|lps|lpm|lph|gpm|mwc|mwg|kg/cm2|kpa|mpa|bar|psi|kw|hp|hz|rpm|v|kv|m)\b",
            stripped,
            re.IGNORECASE,
        )
        m_pure_num = re.match(r"^\s*([+-]?\d+(?:\.\d+)?)\s*([A-Za-z0-9/²³^]+)?\s*$", stripped)
        if m_range:
            num = float(m_range.group(2))
            if not inferred_unit and m_range.group(3):
                inferred_unit = m_range.group(3)
        elif m_with_unit:
            num = float(m_with_unit.group(1))
            inferred_unit = m_with_unit.group(2)
        elif m_pure_num:
            num = float(m_pure_num.group(1))
            if not inferred_unit and m_pure_num.group(2):
                inferred_unit = m_pure_num.group(2)
        else:
            return None, None

    if num is None or not inferred_unit:
        return None, None

    u_clean = re.sub(r"\s*\((?:g|a|abs|gauge)\)\s*$", "", inferred_unit.strip(), flags=re.IGNORECASE).lower()
    if u_clean in ("kv", "kilovolt", "kilovolts") or ("voltage" in key.lower() and u_clean in ("v", "kv")):
        try:
            qty = ureg.Quantity(num, "kV" if ("kv" in u_clean or "kilo" in u_clean) else "V")
            return round(float(qty.to("V").magnitude), 4), "V"
        except Exception:
            return num, inferred_unit.strip()
    if u_clean in ("%", "percent", "rpm", "hz", "v", "volts", "a", "amps", "nos", "no"):
        return num, inferred_unit.strip()

    pint_expr = UNIT_ALIASES.get(u_clean, u_clean)
    key_l = key.lower()

    try:
        qty = ureg.Quantity(num, pint_expr)
        if u_clean in ("bar", "kpa", "mpa", "psi", "kg/cm2", "pa") or "pressure" in key_l:
            return round(float(qty.to("bar").magnitude), 4), "bar"
        if "flow" in key_l or "capacity" in key_l:
            return round(float(qty.to("m**3 / hour").magnitude), 4), "m3/h"
        if "head" in key_l or "npsh" in key_l or "elevation" in key_l or "level" in key_l:
            return round(float(qty.to("m").magnitude), 4), "m"
        if "power" in key_l or "motor" in key_l:
            return round(float(qty.to("kW").magnitude), 4), "kW"
    except Exception:
        return None, None
    return None, None


def _verify_evidence(ev: EvidenceRef, text_by_file: dict[str, str]) -> bool:
    """Verify verbatim quote exists in the cited file using rapidfuzz partial_ratio."""
    if not ev.quote or len(ev.quote.strip()) < 4:
        return False
    haystack = text_by_file.get(ev.file, "")
    if not haystack:
        return False
    score = fuzz.partial_ratio(" ".join(ev.quote.lower().split()), " ".join(haystack.lower().split()))
    return score >= 82


def _get_si_param(pump: PumpSpec, keyword: str) -> Optional[PumpParameter]:
    for p in pump.parameters:
        if keyword in p.key.lower() and p.value_si is not None:
            return p
    return None


def _extract_tender_physics_rules(full_corpus: str) -> tuple[float, float]:
    """Read the tender's own efficiency and motor margin rule from text (defaults: 70% eff, 10% margin)."""
    eff_default = 0.70
    margin_mult = 1.0

    m_eff = EFF_RULE_RE.search(full_corpus)
    if m_eff:
        val = float(m_eff.group(1))
        if 30 <= val <= 96:
            eff_default = val / 100.0

    m_mar = MARGIN_RULE_RE.search(full_corpus)
    if m_mar:
        pct = float(m_mar.group(1) or m_mar.group(2))
        if 5 <= pct <= 50:
            margin_mult = 1.0 + (pct / 100.0)

    return eff_default, margin_mult


def validate_tender(
    store: PageStore,
    pumps: list[PumpSpec],
    conditions: list[TenderCondition],
) -> list[TenderIssue]:
    """Run all deterministic Python checks on extracted pumps and conditions."""
    issues: list[TenderIssue] = []

    text_by_file: dict[str, str] = {}
    for blk in store.blocks:
        text_by_file[blk.file] = text_by_file.get(blk.file, "") + "\n" + blk.text
    full_corpus = "\n".join(text_by_file.values())
    tender_eff_default, tender_margin_mult = _extract_tender_physics_rules(full_corpus)

    for q in store.quarantined_sheets:
        store.coverage_map[f"{q['file']}::{q['sheet']}"] = "quarantined"

    # 1. Canonicalize, deduplicate, enforce invariants, verify quotes, and compute SI units
    for pump in pumps:
        pump.parameters = deduplicate_pump_parameters(pump.parameters)
        pump.special_requirements = deduplicate_special_requirements(pump.special_requirements)

        cleaned_params: list[PumpParameter] = []
        for param in pump.parameters:
            # Bug 4 invariant: unamended parameters must NEVER carry a stale `was` value
            if param.status != "amended":
                param.was = None

            # Bug 2 invariant: null / empty values must NEVER be marked "stated"
            is_empty_val = param.value is None or (isinstance(param.value, str) and not param.value.strip())
            if is_empty_val:
                param.status = "not_stated"
                param.value = "NOT STATED IN TENDER"
                param.was = None
                # Omit optional unstated fields that have no evidence quote
                has_quote = any(ev.quote and ev.quote.strip() for ev in param.evidence)
                if not has_quote and param.category != "hydraulic":
                    continue

            # Sync unit_original if string or evidence quote explicitly gives kV while unit says V
            if param.key == "motor_voltage":
                ev_quotes = " ".join(ev.quote for ev in param.evidence if ev.quote)
                if isinstance(param.value, str) and re.search(r"\bkv\b", param.value, re.IGNORECASE):
                    param.unit_original = "kV"
                elif (param.unit_original or "").strip().lower() == "v" and isinstance(param.value, (int, float)) and param.value < 50:
                    if re.search(rf"\b{re.escape(str(param.value))}\s*kv\b", ev_quotes, re.IGNORECASE):
                        param.unit_original = "kV"

            val_si, unit_si = _to_si(param.value, param.unit_original, param.key)
            if val_si is not None:
                param.value_si = val_si
                param.unit_si = unit_si

            # Ensure numeric value with unit_original is stored as a pure float instead of a string
            if param.value_si is not None and param.unit_original:
                if isinstance(param.value, (int, float)) and not isinstance(param.value, bool):
                    param.value = float(param.value)
                elif isinstance(param.value, str) and not re.search(r"\d\s*(?:to|-)\s*\d", param.value, re.IGNORECASE):
                    m_lead = re.match(r"^\s*([+-]?\d+(?:\.\d+)?)", param.value)
                    m_labeled = re.search(r":\s*([+-]?\d+(?:\.\d+)?)\b", param.value)
                    nums_in_str = re.findall(r"[+-]?\d+(?:\.\d+)?", param.value)
                    if m_lead:
                        param.value = float(m_lead.group(1))
                    elif m_labeled and len(nums_in_str) == 1:
                        param.value = float(m_labeled.group(1))

            for ev in param.evidence:
                ev.verified = _verify_evidence(ev, text_by_file)

            cleaned_params.append(param)

        pump.parameters = cleaned_params

        # 2. Quantity reconciliation
        q = pump.qty
        if q.working is not None and q.standby is not None and q.total is not None:
            if q.working + q.standby != q.total:
                issues.append(
                    TenderIssue(
                        severity="HIGH",
                        type="QUANTITY_MISMATCH",
                        message=f"{pump.pump_id}: working ({q.working}) + standby ({q.standby}) != total ({q.total}).",
                        related_id=pump.pump_id,
                    )
                )
        equipment_tags = [t for t in (pump.tags or []) if re.search(r"\d", t)]
        if q.total is not None and equipment_tags and len(equipment_tags) != q.total:
            issues.append(
                TenderIssue(
                    severity="MEDIUM",
                    type="QUANTITY_MISMATCH",
                    message=f"{pump.pump_id}: total quantity ({q.total}) does not match tag count ({len(equipment_tags)}: {equipment_tags}).",
                    related_id=pump.pump_id,
                )
            )

        # 3. Physics check: motor kW must be AT LEAST (hydraulic shaft power * tender margin rule)
        flow_p = _get_si_param(pump, "flow") or _get_si_param(pump, "capacity")
        head_p = _get_si_param(pump, "head")
        motor_p = _get_si_param(pump, "motor_power") or _get_si_param(pump, "power")
        eff_p = _get_si_param(pump, "efficiency")

        if flow_p and flow_p.value_si is not None and flow_p.value_si <= 0:
            issues.append(
                TenderIssue(
                    severity="HIGH",
                    type="PHYSICS_WARNING",
                    message=f"{pump.pump_id}: stated flow ({flow_p.value_si} {flow_p.unit_si or ''}) must be greater than zero.",
                    related_id=pump.pump_id,
                )
            )
        if head_p and head_p.value_si is not None and head_p.value_si <= 0:
            issues.append(
                TenderIssue(
                    severity="HIGH",
                    type="PHYSICS_WARNING",
                    message=f"{pump.pump_id}: stated head ({head_p.value_si} {head_p.unit_si or ''}) must be greater than zero.",
                    related_id=pump.pump_id,
                )
            )
        if eff_p and eff_p.value_si is not None and (eff_p.value_si <= 0 or eff_p.value_si > 100):
            issues.append(
                TenderIssue(
                    severity="HIGH",
                    type="PHYSICS_WARNING",
                    message=f"{pump.pump_id}: stated efficiency ({eff_p.value_si}%) is outside realistic bounds (0-100%).",
                    related_id=pump.pump_id,
                )
            )
        speed_p = _get_si_param(pump, "speed_rpm")
        if speed_p and speed_p.value_si is not None and (speed_p.value_si <= 0 or speed_p.value_si > 3600):
            issues.append(
                TenderIssue(
                    severity="HIGH",
                    type="PHYSICS_WARNING",
                    message=f"{pump.pump_id}: stated speed ({speed_p.value_si} rpm) is outside typical pump speed bounds.",
                    related_id=pump.pump_id,
                )
            )
        npshr_p = _get_si_param(pump, "npsh_required")
        npsha_p = _get_si_param(pump, "npsh_available")
        if npshr_p and npshr_p.value_si is not None and npshr_p.value_si > 10.0:
            issues.append(
                TenderIssue(
                    severity="HIGH",
                    type="PHYSICS_WARNING",
                    message=f"{pump.pump_id}: stated NPSH required ({npshr_p.value_si} m) exceeds atmospheric water head (~10 m).",
                    related_id=pump.pump_id,
                )
            )
        if npsha_p and npshr_p and npsha_p.value_si is not None and npshr_p.value_si is not None:
            min_npsha = max(npshr_p.value_si + 1.0, npshr_p.value_si * 1.3)
            if npsha_p.value_si < min_npsha:
                issues.append(
                    TenderIssue(
                        severity="HIGH",
                        type="PHYSICS_WARNING",
                        message=f"{pump.pump_id}: NPSH available ({npsha_p.value_si} m) is below safe margin ({min_npsha:.2f} m) for NPSHr ({npshr_p.value_si} m).",
                        related_id=pump.pump_id,
                    )
                )

        if flow_p and head_p and motor_p and flow_p.value_si and head_p.value_si and motor_p.value_si:
            q_m3h = flow_p.value_si
            h_m = head_p.value_si
            p_hyd_kw = (1000.0 * 9.81 * (q_m3h / 3600.0) * h_m) / 1000.0
            eff = (eff_p.value_si / 100.0) if (eff_p and eff_p.value_si and 10 <= eff_p.value_si <= 100) else tender_eff_default
            min_required_kw = (p_hyd_kw / eff) * tender_margin_mult
            if motor_p.value_si < min_required_kw * 0.95:
                issues.append(
                    TenderIssue(
                        severity="HIGH",
                        type="PHYSICS_WARNING",
                        message=(
                            f"{pump.pump_id}: Motor power ({motor_p.value_si} kW) is below required minimum "
                            f"({min_required_kw:.2f} kW at {eff*100:.0f}% eff & {tender_margin_mult:.2f}x margin for {q_m3h} m3/h @ {h_m} m)."
                        ),
                        related_id=pump.pump_id,
                    )
                )

    # 4. Quote grounding, deterministic date normalization, `was` cleanup, & CRITICAL consequence floor
    for cond in conditions:
        if cond.status != "amended":
            cond.was = None
        for ev in cond.evidence:
            ev.verified = _verify_evidence(ev, text_by_file)
        if cond.category == "deadline" and not cond.deadline_iso:
            m_dt = re.search(r"\b(\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})(?:\s*[,(@]?\s*(?:at\s+)?(\d{1,2}:\d{2}))?", cond.detail, re.IGNORECASE)
            if m_dt:
                dt_str = f"{m_dt.group(1)} {m_dt.group(2)}" if m_dt.group(2) else m_dt.group(1)
                parsed_dt = dateparser.parse(dt_str, settings={"DATE_ORDER": "DMY"})
                if parsed_dt:
                    cond.deadline_iso = parsed_dt.isoformat()
        combined = f"{cond.title} {cond.detail} " + " ".join(ev.quote for ev in cond.evidence)
        combined_l = combined.lower()
        if any(word in combined_l for word in config.CRITICAL_CONSEQUENCE_WORDS):
            cond.severity = "CRITICAL"

    return issues
