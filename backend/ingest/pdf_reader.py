"""PDF reader using PyMuPDF (fast C text/tables + scan detection + 200 DPI PNG)."""

from __future__ import annotations

import base64
import logging
import re
from pathlib import Path

import pymupdf as fitz  # PyMuPDF

from core import config
from core.schema import PageBlock

logger = logging.getLogger(__name__)

CLAUSE_REF_RE = re.compile(
    r"\b(?:Clause\s+\d+(?:\.\d+)*|Annexure[-\s]?(?:[A-Z]\b|\d+)|DS[-\s]?\d+|Drawing\s+[A-Z0-9-]+)\b",
)


def _is_garbled_text(text: str) -> bool:
    """Detect OCR garbage or stray symbols by checking readable alphanumeric token ratio."""
    tokens = text.split()
    if not tokens:
        return True
    readable = sum(1 for tok in tokens if re.match(r"^[A-Za-z0-9.,:/()%-]+$", tok))
    return (readable / len(tokens)) < config.SCAN_MIN_ALNUM_WORD_RATIO


def _page_image_area_ratio(page: fitz.Page) -> float:
    """Compute fraction of page area covered by embedded raster images."""
    page_area = abs(page.rect.width * page.rect.height)
    if page_area <= 0:
        return 0.0
    img_area = 0.0
    for img_info in page.get_images(full=True):
        xref = img_info[0]
        for rect in page.get_image_rects(xref):
            img_area += abs(rect.width * rect.height)
    return min(img_area / page_area, 1.0)


def read_pdf(file_path: Path, filename: str) -> tuple[list[PageBlock], int]:
    """Extract digital text/tables per page and render scanned pages to 200 DPI PNG."""
    blocks: list[PageBlock] = []
    doc = fitz.open(str(file_path))
    if doc.is_encrypted:
        doc.close()
        raise ValueError(f"PDF '{filename}' is password-protected.")

    num_pages = len(doc)

    for page_idx in range(num_pages):
        page_num = page_idx + 1
        page = doc[page_idx]
        raw_text = (page.get_text("text") or "").strip()
        img_ratio = _page_image_area_ratio(page)

        is_scan = (
            len(raw_text) < config.SCAN_MIN_CHARS
            or img_ratio >= config.SCAN_IMAGE_AREA_RATIO
            or _is_garbled_text(raw_text)
        )

        page_label = f"Page {page_num}"
        if is_scan:
            pix = page.get_pixmap(dpi=config.SCAN_RENDER_DPI)
            img_b64 = base64.b64encode(pix.tobytes("png")).decode("ascii")
            blocks.append(
                PageBlock(
                    block_id=f"{filename}::p{page_num}::vision",
                    file=filename,
                    page_or_sheet=page_label,
                    source_type="vision_only",
                    text="",
                    needs_vision=True,
                    image_bytes_b64=img_b64,
                    mime_type="image/png",
                    metadata={"img_area_ratio": round(img_ratio, 2), "raw_chars": len(raw_text)},
                )
            )
        else:
            refs = sorted(set(CLAUSE_REF_RE.findall(raw_text)))
            blocks.append(
                PageBlock(
                    block_id=f"{filename}::p{page_num}::text",
                    file=filename,
                    page_or_sheet=page_label,
                    source_type="digital_text",
                    text=raw_text,
                    clause_refs=refs,
                )
            )
            # Fast native C table detection via PyMuPDF
            try:
                tables = page.find_tables()
                for t_idx, tbl in enumerate(tables.tables, start=1):
                    rows = [
                        " | ".join((cell or "").replace("\n", " ").strip() for cell in row)
                        for row in tbl.extract()
                        if any((cell or "").strip() for cell in row)
                    ]
                    if rows:
                        tbl_text = "\n".join(rows)
                        blocks.append(
                            PageBlock(
                                block_id=f"{filename}::p{page_num}::table{t_idx}",
                                file=filename,
                                page_or_sheet=page_label,
                                source_type="digital_table",
                                text=tbl_text,
                                clause_refs=sorted(set(CLAUSE_REF_RE.findall(tbl_text))),
                            )
                        )
            except Exception as exc:
                logger.debug("PyMuPDF table check skipped on %s p%d: %s", filename, page_num, exc)

    doc.close()
    return blocks, num_pages
