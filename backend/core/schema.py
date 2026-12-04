"""Pydantic v2 Master Schema and internal PageStore models for TenderLens."""

from __future__ import annotations

from typing import Literal, Optional, Union
from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Internal Ingestion & PageStore Models
# ---------------------------------------------------------------------------

class PageBlock(BaseModel):
    """A single atomic unit of text, table, or vision-transcribed content."""
    block_id: str
    file: str
    page_or_sheet: str
    source_type: Literal["digital_text", "digital_table", "excel_sheet", "vision_only"]
    text: str
    needs_vision: bool = False
    image_bytes_b64: Optional[str] = None
    mime_type: Optional[str] = None
    clause_refs: list[str] = Field(default_factory=list)
    metadata: dict[str, Union[str, int, float, bool, None]] = Field(default_factory=dict)


class FileRecord(BaseModel):
    """Metadata and role classification for an uploaded file."""
    filename: str
    sha256: str = ""
    file_type: Literal["pdf", "xlsx", "image", "unknown"] = "unknown"
    role: Literal[
        "MAIN_TENDER",
        "CORRIGENDUM",
        "BOQ",
        "ANNEXURE",
        "DRAWING",
        "EXISTING_EQUIPMENT",
        "OTHER",
    ] = "OTHER"
    pages: int = 0
    status: Literal["processed", "duplicate_skipped", "corrupt_skipped", "partial"] = "processed"
    notes: Optional[str] = None


class PageStore(BaseModel):
    """Unified normalized store of all pages, sheets, and images in a tender pack."""
    tender_id: str
    files: list[FileRecord] = Field(default_factory=list)
    blocks: list[PageBlock] = Field(default_factory=list)
    quarantined_sheets: list[dict[str, str]] = Field(default_factory=list)
    cross_references: dict[str, list[str]] = Field(default_factory=dict)
    coverage_map: dict[str, str] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Master Database-Ready Output Schema (v1.0)
# ---------------------------------------------------------------------------

class EvidenceRef(BaseModel):
    """Exact provenance link verified against source text."""
    file: str
    page_or_sheet: str
    clause_or_cell: str = ""
    block_id: str = ""
    quote: str = ""
    verified: bool = False
    image_url: Optional[str] = None


class PumpQuantity(BaseModel):
    """Structured quantity breakdown for a pump group."""
    total: Optional[int] = None
    working: Optional[int] = None
    standby: Optional[int] = None


class PumpParameter(BaseModel):
    """Long-format, DB-ready parameter record with SI normalization."""
    key: str
    category: Literal[
        "hydraulic",
        "liquid",
        "installation",
        "moc",
        "driver",
        "site",
        "compliance",
        "other",
    ] = "other"
    value: Union[float, int, str, None] = "NOT STATED IN TENDER"
    unit_original: Optional[str] = None
    value_si: Optional[float] = None
    unit_si: Optional[str] = None
    comparator: Literal["exact", "min", "max", "range"] = "exact"
    basis: Literal["rated", "operating", "design", "max", "min", "range", "not_stated"] = "not_stated"
    status: Literal[
        "stated",
        "amended",
        "derived",
        "vision_only",
        "conflict",
        "not_stated",
    ] = "stated"
    was: Optional[str] = None
    evidence: list[EvidenceRef] = Field(default_factory=list)

    @field_validator("category", mode="before")
    @classmethod
    def _norm_category(cls, v: object) -> str:
        allowed = {"hydraulic", "liquid", "installation", "moc", "driver", "site", "compliance", "other"}
        s = str(v or "other").strip().lower()
        return s if s in allowed else "other"

    @field_validator("comparator", mode="before")
    @classmethod
    def _norm_comparator(cls, v: object) -> str:
        allowed = {"exact", "min", "max", "range"}
        s = str(v or "exact").strip().lower()
        return s if s in allowed else "exact"

    @field_validator("basis", mode="before")
    @classmethod
    def _norm_basis(cls, v: object) -> str:
        allowed = {"rated", "operating", "design", "max", "min", "range", "not_stated"}
        s = str(v or "not_stated").strip().lower()
        return s if s in allowed else "not_stated"

    @field_validator("status", mode="before")
    @classmethod
    def _norm_status(cls, v: object) -> str:
        allowed = {"stated", "amended", "derived", "vision_only", "conflict", "not_stated"}
        s = str(v or "stated").strip().lower()
        return s if s in allowed else "stated"

    @field_validator("evidence", mode="before")
    @classmethod
    def _norm_evidence(cls, v: object) -> list:
        return v if isinstance(v, list) else []


class PumpSpec(BaseModel):
    """Complete technical specification for one pump type/group."""
    pump_id: str
    name: str
    tags: list[str] = Field(default_factory=list)
    family: Optional[str] = None
    qty: PumpQuantity = Field(default_factory=PumpQuantity)
    location: Optional[str] = None
    parameters: list[PumpParameter] = Field(default_factory=list)
    special_requirements: list[str] = Field(default_factory=list)


class TenderCondition(BaseModel):
    """A single non-technical bidding condition or commercial requirement."""
    id: str
    category: Literal[
        "eligibility",
        "deadline",
        "deposit_emd",
        "submission_docs",
        "penalty_ld",
        "payment_contract",
        "site_delivery",
        "other",
    ] = "other"
    severity: Literal["CRITICAL", "IMPORTANT", "ROUTINE"] = "ROUTINE"
    title: str
    detail: str
    amount_inr: Optional[float] = None
    deadline_iso: Optional[str] = None
    status: Literal["stated", "amended", "derived", "vision_only"] = "stated"
    was: Optional[str] = None
    evidence: list[EvidenceRef] = Field(default_factory=list)


class TenderIssue(BaseModel):
    """Conflict, missing data sheet, quarantined sheet, or physics warning."""
    severity: Literal["HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    type: Literal[
        "QUARANTINED_SHEET",
        "MISSING_DATA_SHEET",
        "QUANTITY_MISMATCH",
        "PHYSICS_WARNING",
        "CONFLICT",
        "UNREAD_SCAN",
        "MISSING_REFERENCE",
        "INGEST_ERROR",
    ]
    message: str
    source_file: Optional[str] = None
    related_id: Optional[str] = None


class EquipmentItem(BaseModel):
    """Non-pump equipment or existing site pump kept isolated from new pumps."""
    name: str
    qty: Optional[str] = None
    reason: str
    source_file: str
    page_or_sheet: Optional[str] = None


class AmendmentRecord(BaseModel):
    """Audit trail of a Corrigendum override."""
    target: str
    field: str
    old_value: Optional[str] = None
    new_value: str
    source_file: str
    issue_date: Optional[str] = None
    quote: Optional[str] = None


class MasterTenderOutput(BaseModel):
    """Top-level normalized JSON output for TenderLens."""
    schema_version: str = "1.0"
    tender_id: str
    analyzed_at: str
    provider_used: str = "gemini"
    files: list[FileRecord] = Field(default_factory=list)
    pumps: list[PumpSpec] = Field(default_factory=list)
    conditions: list[TenderCondition] = Field(default_factory=list)
    issues: list[TenderIssue] = Field(default_factory=list)
    other_equipment: list[EquipmentItem] = Field(default_factory=list)
    existing_equipment: list[EquipmentItem] = Field(default_factory=list)
    amendments: list[AmendmentRecord] = Field(default_factory=list)
    precedence_order: list[str] = Field(default_factory=list)
    coverage_map: dict[str, str] = Field(default_factory=dict)
