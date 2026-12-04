"""Phase 2 verification script: tests full extraction, amendments, validation, and Excel export."""

from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))

from export.excel_exporter import export_to_excel_bytes
from pipeline.runner import run_pipeline


def _run_synthetic_e2e() -> None:
    import fitz
    import openpyxl

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        nit_pdf = tmp_dir / "NIT_Sample.pdf"
        doc = fitz.open()
        p1 = doc.new_page()
        p1.insert_text(
            (50, 50),
            "NOTICE INVITING TENDER\n"
            "Earnest Money Deposit (EMD): Rs 18,50,000. Bid without EMD shall be summarily rejected.\n"
            "Last date of submission: 15-12-2026.\n"
            "DS-02 Clear Water Pump: Rated flow 450 m3/hr, Rated head 68 m, Motor 110 kW.\n"
            "DS-06 Fire Fighting Pump: Quantity 1 Working. Data sheet to be submitted later.\n",
        )
        doc.save(str(nit_pdf))
        doc.close()

        corr_pdf = tmp_dir / "Corrigendum_01.pdf"
        doc2 = fitz.open()
        cp1 = doc2.new_page()
        cp1.insert_text(
            (50, 50),
            "CORRIGENDUM 01\n"
            "For: DS-02 Rated head 68 m Read as: 72 m\n"
            "For: Last date of submission 15-12-2026 Read as: 29-12-2026 15:00 hrs\n",
        )
        doc2.save(str(corr_pdf))
        doc2.close()

        boq_xlsx = tmp_dir / "BOQ_Schedule.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "BOQ"
        ws.append(["Item", "Description", "Qty"])
        ws.append(["1", "DS-02 Clear Water Pump", 3])
        ws_hidden = wb.create_sheet("Rev0_draft")
        ws_hidden.sheet_state = "hidden"
        ws_hidden.append(["Obsolete draft"])
        wb.save(str(boq_xlsx))
        wb.close()

        result = run_pipeline([nit_pdf, corr_pdf, boq_xlsx])
        excel_bytes = export_to_excel_bytes(result)
        print(f"[PHASE 2 SYNTHETIC E2E] provider={result.provider_used}")
        print(f"  Pumps: {len(result.pumps)}, Conditions: {len(result.conditions)}, Issues: {len(result.issues)}, Amendments: {len(result.amendments)}")
        print(f"  Excel export size: {len(excel_bytes)} bytes")
        assert len(result.pumps) >= 1
        assert any(i.type == "QUARANTINED_SHEET" for i in result.issues)
        assert any(c.severity == "CRITICAL" for c in result.conditions)
        assert len(excel_bytes) > 1000
        print("  ALL PHASE 2 ASSERTIONS PASSED!")


def main() -> None:
    sample_dir = Path(__file__).resolve().parent.parent / "sample_data"
    if sample_dir.exists() and any(sample_dir.iterdir()):
        files = [p for p in sample_dir.rglob("*") if p.is_file()]
        print(f"Running Phase 2 pipeline on {len(files)} files in sample_data/...")
        result = run_pipeline(files, on_progress=lambda s, m: print(f"  [Stage {s}] {m}"))
        print(f"Done! Provider={result.provider_used}, Pumps={len(result.pumps)}, Conditions={len(result.conditions)}, Issues={len(result.issues)}")
        out_json = Path(__file__).resolve().parent / "sample_output_check.json"
        out_json.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        print(f"Saved {out_json}")
    else:
        print("sample_data/ not populated yet; running synthetic Phase 2 E2E check...")
        _run_synthetic_e2e()


if __name__ == "__main__":
    main()
