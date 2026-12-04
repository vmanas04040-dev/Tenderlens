"""Deterministic Python validation: quote grounding, pint SI units, physics, qty, and CRITICAL floor."""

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
}


def _to_si(value: object, unit_raw: Optional[str], key: str) -> tuple[Optional[float], Optional[str]]:
    """Deterministically convert a numeric parameter to standard SI units using pint."""
    num: Optional[float] = None
    inferred_unit = unit_raw

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        num = float(value)
    elif isinstance(value, str):
        # Handle amended strings like "Capacity: 0 - 315 LPH (adjustable)" or "72 m"
        m_range = re.search(r"(\d+(?:\.\d+)?)\s*(?:to|-)\s*(\d+(?:\.\d+)?)\s*([A-Za-z0-9/²³^]+)?", value)
        m_single = re.search(r"([+-]?\d+(?:\.\d+)?)\s*([A-Za-z0-9/²³^]+)?", value)
        if m_range:
            num = float(m_range.group(2))
            if not inferred_unit and m_range.group(3):
                inferred_unit = m_range.group(3)
        elif m_single:
            num = float(m_single.group(1))
            if not inferred_unit and m_single.group(2):
                inferred_unit = m_single.group(2)

    if num is None or not inferred_unit:
        return None, None

    u_clean = inferred_unit.strip().lower()
    if u_clean in ("%", "percent", "rpm", "hz", "v", "volts", "a", "amps", "nos", "no"):
        return num, inferred_unit.strip()

    pint_expr = UNIT_ALIASES.get(u_clean, inferred_unit.strip())
    key_l = key.lower()

    try:
        qty = ureg.Quantity(num, pint_expr)
        if "flow" in key_l or "capacity" in key_l:
            return round(float(qty.to("m**3 / hour").magnitude), 4), "m3/h"
        if "head" in key_l or "npsh" in key_l or "elevation" in key_l or "level" in key_l:
            return round(float(qty.to("m").magnitude), 4), "m"
        if "power" in key_l or "motor" in key_l:
            return round(float(qty.to("kW").magnitude), 4), "kW"
        if "pressure" in key_l:
            return round(float(qty.to("bar").magnitude), 4), "bar"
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
    margin_mult = 1.0  # compare against shaft power with 'at least' unless margin stated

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

    # Record quarantined sheets in coverage_map so every sheet/page is accounted for
    for q in store.quarantined_sheets:
        store.coverage_map[f"{q['file']}::{q['sheet']}"] = "quarantined"

    # 1. Quote grounding & SI unit conversion on pumps
    for pump in pumps:
        for param in pump.parameters:
            val_si, unit_si = _to_si(param.value, param.unit_original, param.key)
            if val_si is not None:
                param.value_si = val_si
                param.unit_si = unit_si
            for ev in param.evidence:
                ev.verified = _verify_evidence(ev, text_by_file)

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

        if eff_p and eff_p.value_si is not None and eff_p.value_si > 100:
            issues.append(
                TenderIssue(
                    severity="HIGH",
                    type="PHYSICS_WARNING",
                    message=f"{pump.pump_id}: stated efficiency ({eff_p.value_si}%) exceeds 100%.",
                    related_id=pump.pump_id,
                )
            )

        if flow_p and head_p and motor_p and flow_p.value_si and head_p.value_si and motor_p.value_si:
            q_m3h = flow_p.value_si
            h_m = head_p.value_si
            # Hydraulic power in kW for water (rho=1000 kg/m3, g=9.81 m/s2)
            p_hyd_kw = (1000.0 * 9.81 * (q_m3h / 3600.0) * h_m) / 1000.0
            eff = (eff_p.value_si / 100.0) if (eff_p and eff_p.value_si and 10 <= eff_p.value_si <= 100) else tender_eff_default
            min_required_kw = (p_hyd_kw / eff) * tender_margin_mult
            # Compare with "at least", allowing 5% tolerance to avoid false alarms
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

    # 4. Quote grounding, deterministic date normalization, & CRITICAL consequence-word floor
    for cond in conditions:
        for ev in cond.evidence:
            ev.verified = _verify_evidence(ev, text_by_file)
        if cond.category == "deadline" and not cond.deadline_iso:
            m_dt = re.search(r"\b\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}(?:\s+\d{1,2}:\d{2})?", cond.detail)
            if m_dt:
                parsed_dt = dateparser.parse(m_dt.group(0), settings={"DATE_ORDER": "DMY"})
                if parsed_dt:
                    cond.deadline_iso = parsed_dt.isoformat()
        combined = f"{cond.title} {cond.detail} " + " ".join(ev.quote for ev in cond.evidence)
        combined_l = combined.lower()
        if any(word in combined_l for word in config.CRITICAL_CONSEQUENCE_WORDS):
            cond.severity = "CRITICAL"

    return issues
