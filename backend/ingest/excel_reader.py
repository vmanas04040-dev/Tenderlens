"""Excel reader using openpyxl: expands merged cells, quarantines hidden/draft sheets."""

from __future__ import annotations

import statistics
from pathlib import Path
from typing import Any

import openpyxl

from core import config
from core.schema import PageBlock


def _is_quarantined_sheet(sheet_title: str, sheet_state: str) -> tuple[bool, str]:
    """Check if a sheet is hidden or marked as draft/superseded."""
    if sheet_state != "visible":
        return True, f"Sheet state is '{sheet_state}' (hidden)"
    lower = sheet_title.lower()
    for kw in config.QUARANTINE_SHEET_KEYWORDS:
        if kw in lower:
            return True, f"Sheet title matches quarantine keyword '{kw}'"
    return False, ""


def _expand_merged_grid(ws: openpyxl.worksheet.worksheet.Worksheet) -> list[list[Any]]:
    """Return a 2D grid of cell values with merged cell ranges expanded."""
    max_row = ws.max_row or 0
    max_col = ws.max_column or 0
    if max_row == 0 or max_col == 0:
        return []

    grid = [
        [ws.cell(row=r, column=c).value for c in range(1, max_col + 1)]
        for r in range(1, max_row + 1)
    ]
    for merged_range in ws.merged_cells.ranges:
        top_val = grid[merged_range.min_row - 1][merged_range.min_col - 1]
        for r in range(merged_range.min_row - 1, merged_range.max_row):
            for c in range(merged_range.min_col - 1, merged_range.max_col):
                if grid[r][c] is None:
                    grid[r][c] = top_val
    return grid


def _numeric_column_summary(grid: list[list[Any]]) -> str:
    """Compute deterministic min/max/avg for numeric columns (e.g. water quality reports)."""
    if len(grid) < 3:
        return ""
    num_cols = len(grid[0])
    summaries: list[str] = []
    for c in range(num_cols):
        header = str(grid[0][c] or f"Col_{c+1}").strip()
        vals: list[float] = []
        for r in range(1, len(grid)):
            cell = grid[r][c]
            if isinstance(cell, (int, float)) and not isinstance(cell, bool):
                vals.append(float(cell))
        if len(vals) >= 3:
            summaries.append(
                f"{header}: min={min(vals):.3g}, max={max(vals):.3g}, avg={statistics.mean(vals):.3g} (n={len(vals)})"
            )
    if not summaries:
        return ""
    return "\n[NUMERIC SUMMARY]\n" + "\n".join(summaries)


def read_excel(file_path: Path, filename: str) -> tuple[list[PageBlock], list[dict[str, str]], int]:
    """Read all visible sheets and quarantine hidden/draft sheets."""
    wb = openpyxl.load_workbook(str(file_path), data_only=True)
    blocks: list[PageBlock] = []
    quarantined: list[dict[str, str]] = []
    total_sheets = len(wb.sheetnames)

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        is_q, reason = _is_quarantined_sheet(sheet_name, ws.sheet_state)
        if is_q:
            quarantined.append({
                "file": filename,
                "sheet": sheet_name,
                "reason": reason,
            })
            continue

        grid = _expand_merged_grid(ws)
        lines: list[str] = []
        for r_idx, row in enumerate(grid, start=1):
            cleaned = [str(v).replace("\n", " ").strip() if v is not None else "" for v in row]
            if any(cleaned):
                lines.append(f"Row {r_idx}: " + " | ".join(cleaned))

        if not lines:
            continue

        text = "\n".join(lines) + _numeric_column_summary(grid)
        blocks.append(
            PageBlock(
                block_id=f"{filename}::{sheet_name}",
                file=filename,
                page_or_sheet=sheet_name,
                source_type="excel_sheet",
                text=text,
                metadata={"row_count": len(lines)},
            )
        )

    wb.close()
    return blocks, quarantined, total_sheets
