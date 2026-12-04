"""Multi-sheet styled Excel exporter using pandas and XlsxWriter."""

from __future__ import annotations

from io import BytesIO
import pandas as pd

from core.schema import MasterTenderOutput


def export_to_excel_bytes(data: MasterTenderOutput) -> bytes:
    """Generate a styled multi-sheet Excel workbook from MasterTenderOutput."""
    buf = BytesIO()

    summary_rows = [
        {"Metric": "Tender ID", "Value": data.tender_id},
        {"Metric": "Analyzed At", "Value": data.analyzed_at},
        {"Metric": "AI Provider Used", "Value": data.provider_used},
        {"Metric": "Total Files Processed", "Value": len(data.files)},
        {"Metric": "New Pump Groups", "Value": len(data.pumps)},
        {"Metric": "Total New Pump Units", "Value": sum(p.qty.total or 0 for p in data.pumps)},
        {"Metric": "Critical Disqualifying Conditions", "Value": sum(1 for c in data.conditions if c.severity == "CRITICAL")},
        {"Metric": "Corrigendum Amendments", "Value": len(data.amendments)},
        {"Metric": "Issues & Conflicts Flagged", "Value": len(data.issues)},
    ]

    pump_rows = [
        {
            "Pump ID": p.pump_id,
            "Name": p.name,
            "Family": p.family or "",
            "Location": p.location or "",
            "Total Qty": p.qty.total,
            "Working": p.qty.working,
            "Standby": p.qty.standby,
            "Tags": ", ".join(p.tags),
            "Special Requirements": "; ".join(p.special_requirements),
        }
        for p in data.pumps
    ]

    param_rows = []
    for p in data.pumps:
        for param in p.parameters:
            ev = param.evidence[0] if param.evidence else None
            param_rows.append(
                {
                    "Pump ID": p.pump_id,
                    "Category": param.category,
                    "Parameter": param.key,
                    "Value": param.value,
                    "Unit (Original)": param.unit_original or "",
                    "Value (SI)": param.value_si,
                    "Unit (SI)": param.unit_si or "",
                    "Status": param.status,
                    "Was": param.was or "",
                    "Source File": ev.file if ev else "",
                    "Location": ev.page_or_sheet if ev else "",
                    "Quote Verified": ev.verified if ev else False,
                    "Quote": ev.quote if ev else "",
                }
            )

    cond_rows = [
        {
            "ID": c.id,
            "Severity": c.severity,
            "Category": c.category,
            "Title": c.title,
            "Detail": c.detail,
            "Amount (INR)": c.amount_inr,
            "Deadline (ISO)": c.deadline_iso or "",
            "Status": c.status,
            "Was": c.was or "",
            "Source File": c.evidence[0].file if c.evidence else "",
            "Quote": c.evidence[0].quote if c.evidence else "",
        }
        for c in data.conditions
    ]

    issue_rows = [
        {
            "Severity": i.severity,
            "Type": i.type,
            "Source File": i.source_file or "",
            "Related ID": i.related_id or "",
            "Message": i.message,
        }
        for i in data.issues
    ]

    other_rows = [
        {"Group": "Other Equipment (Excluded)", "Name": o.name, "Qty": o.qty or "", "Reason": o.reason, "Source": o.source_file}
        for o in data.other_equipment
    ] + [
        {"Group": "Existing Site Pumps", "Name": e.name, "Qty": e.qty or "", "Reason": e.reason, "Source": e.source_file}
        for e in data.existing_equipment
    ]

    with pd.ExcelWriter(buf, engine="xlsxwriter") as writer:
        sheets = {
            "Summary": pd.DataFrame(summary_rows),
            "Pumps": pd.DataFrame(pump_rows),
            "Parameters": pd.DataFrame(param_rows),
            "Conditions": pd.DataFrame(cond_rows),
            "Issues": pd.DataFrame(issue_rows),
            "Other_Equipment": pd.DataFrame(other_rows),
        }
        workbook = writer.book
        header_fmt = workbook.add_format({"bold": True, "bg_color": "#0F172A", "font_color": "#FFFFFF", "border": 1})

        for name, df in sheets.items():
            if df.empty:
                df = pd.DataFrame([{"Info": "No items recorded."}])
            df.to_excel(writer, sheet_name=name, index=False)
            ws = writer.sheets[name]
            for col_idx, col_name in enumerate(df.columns):
                ws.write(0, col_idx, col_name, header_fmt)
                max_len = max([len(str(col_name))] + [len(str(v)) for v in df[col_name].head(50)])
                ws.set_column(col_idx, col_idx, min(max_len + 4, 55))

    return buf.getvalue()
