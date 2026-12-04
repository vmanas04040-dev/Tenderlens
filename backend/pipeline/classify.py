"""Content-based file role classification, precedence extraction, and cross-reference mapping."""

from __future__ import annotations

import re
from typing import Optional

from core.schema import PageStore, TenderIssue

ROLE_SIGNALS = {
    "CORRIGENDUM": ("corrigendum", "addendum", "amendment to tender", "earlier read as", "revised as"),
    "BOQ": ("bill of quantities", "price schedule", "schedule of quantities", "boq", "unit rate", "total amount"),
    "EXISTING_EQUIPMENT": ("existing pump", "existing installation", "site existing", "presently installed"),
    "DRAWING": ("cross section", "elevation", "fsl", "mwl", "lwl", "suction pipe", "delivery pipe", "schematic"),
    "ANNEXURE": ("annexure", "appendix", "meteorological", "water quality", "lab test", "soil report", "site data"),
    "MAIN_TENDER": ("notice inviting tender", "instructions to bidders", "eligibility", "earnest money deposit", "scope of work"),
}

PRECEDENCE_RE = re.compile(
    r"(?:order of precedence|priority of documents|conflict.*documents)(.{0,600})",
    re.IGNORECASE | re.DOTALL,
)


def classify_store(store: PageStore) -> list[TenderIssue]:
    """Classify each file by its extracted content and detect missing cross-references."""
    issues: list[TenderIssue] = []

    blocks_by_file: dict[str, list[str]] = {}
    all_refs: dict[str, set[str]] = {}

    for block in store.blocks:
        blocks_by_file.setdefault(block.file, []).append(block.text)
        for ref in block.clause_refs:
            all_refs.setdefault(block.file, set()).add(ref)

    for f_rec in store.files:
        if f_rec.status != "processed":
            continue
        if f_rec.file_type == "image":
            f_rec.role = "DRAWING"
            continue

        full_text = "\n".join(blocks_by_file.get(f_rec.filename, []))
        header_text = full_text[:1000].lower()
        sample_text = full_text[:6000].lower()

        if any(kw in header_text for kw in ("corrigendum", "addendum", "amendment notice")):
            f_rec.role = "CORRIGENDUM"
            continue

        scores: dict[str, int] = {}
        for role, keywords in ROLE_SIGNALS.items():
            scores[role] = sum(sample_text.count(kw) for kw in keywords)

        best_role = max(scores, key=lambda r: scores[r])
        if scores[best_role] > 0:
            f_rec.role = best_role  # type: ignore[assignment]
        elif f_rec.file_type == "xlsx":
            f_rec.role = "BOQ"
        else:
            f_rec.role = "OTHER"

    store.cross_references = {k: sorted(v) for k, v in all_refs.items()}

    # Check if any explicitly referenced Annexure letter/number has no matching file content
    corpus_lower = " ".join(
        " ".join(texts)[:2000].lower() for texts in blocks_by_file.values()
    )
    all_filenames_lower = " ".join(f.filename.lower() for f in store.files)
    seen_missing: set[str] = set()
    for src_file, refs in store.cross_references.items():
        for ref in refs:
            m = re.match(r"annexure[-\s]?([a-z0-9]+)", ref, re.IGNORECASE)
            if m:
                tag = m.group(1).lower()
                if (
                    f"annexure-{tag}" not in corpus_lower
                    and f"annexure {tag}" not in corpus_lower
                    and f"annex-{tag}" not in all_filenames_lower
                    and f"annex {tag}" not in all_filenames_lower
                    and f"annex{tag}" not in all_filenames_lower
                    and ref.lower() not in seen_missing
                ):
                    seen_missing.add(ref.lower())
                    issues.append(
                        TenderIssue(
                            severity="MEDIUM",
                            type="MISSING_REFERENCE",
                            message=f"'{ref}' is referenced in {src_file} but no matching Annexure content was found.",
                            source_file=src_file,
                        )
                    )
    return issues


def extract_precedence_order(store: PageStore) -> list[str]:
    """Extract the tender's stated order of precedence (e.g., Clause 4.3) if present."""
    for block in store.blocks:
        if "order of precedence" in block.text.lower() or "priority of documents" in block.text.lower():
            m = PRECEDENCE_RE.search(block.text)
            if m:
                snippet = m.group(1)
                lines = [ln.strip(" .;-•\t") for ln in snippet.splitlines() if ln.strip()]
                ordered = [ln for ln in lines if 4 < len(ln) < 60][:6]
                if ordered:
                    return ordered
    return ["Corrigendum", "Data Sheet", "BOQ", "Main Tender Clauses", "Drawings"]
