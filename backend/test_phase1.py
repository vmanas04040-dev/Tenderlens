"""Phase 1 verification script for TenderLens ingestion."""

from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ingest.router import ingest_pack


def run_synthetic_smoke_test() -> None:
    """Verify PDF, Excel (with hidden/draft quarantine), and PNG ingestion."""
    import fitz
    import openpyxl

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        # 1. Create a 2-page PDF: Page 1 digital text, Page 2 blank/scanned (<100 chars)
        pdf_path = tmp_dir / "test_tender.pdf"
        doc = fitz.open()
        p1 = doc.new_page()
        p1.insert_text((72, 72), "NOTICE INVITING TENDER\n" + ("Clause 6.7.2 pump voltage 415V. " * 6))
        doc.new_page()  # blank scanned-like page
        doc.save(str(pdf_path))
        doc.close()

        # 2. Create an Excel workbook with 1 visible sheet + 1 hidden draft sheet
        xlsx_path = tmp_dir / "test_boq.xlsx"
        wb = openpyxl.Workbook()
        ws1 = wb.active
        ws1.title = "Schedule_B"
        ws1.append(["Item", "Description", "Qty"])
        ws1.append([1, "Clear Water Pump", 3])
        ws2 = wb.create_sheet("Rev0_draft")
        ws2.sheet_state = "hidden"
        ws2.append(["Old draft data"])
        wb.save(str(xlsx_path))
        wb.close()

        # 3. Create a tiny 10x10 PNG
        png_path = tmp_dir / "drawing.png"
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 10, 10), False)
        pix.save(str(png_path))

        store, issues = ingest_pack([pdf_path, xlsx_path, png_path], llm=None, run_vision=False)
        print(f"[SYNTHETIC SMOKE TEST] tender_id={store.tender_id}")
        print(f"  Files: {len(store.files)}, Blocks: {len(store.blocks)}, Quarantined: {len(store.quarantined_sheets)}")
        assert len(store.files) == 3
        assert len(store.quarantined_sheets) == 1
        assert store.quarantined_sheets[0]["sheet"] == "Rev0_draft"
        vision_blocks = [b for b in store.blocks if b.needs_vision]
        assert len(vision_blocks) == 2  # Page 2 of PDF + drawing.png
        print("  ALL SYNTHETIC ASSERTIONS PASSED!")


def main() -> None:
    sample_dir = Path(__file__).resolve().parent.parent / "sample_data"
    if sample_dir.exists() and any(sample_dir.iterdir()):
        files = [p for p in sample_dir.rglob("*") if p.is_file()]
        print(f"Found {len(files)} files in {sample_dir}")
        store, issues = ingest_pack(files, llm=None, run_vision=False)
        print(f"Tender ID: {store.tender_id}")
        for f in store.files:
            print(f"  - {f.filename}: type={f.file_type}, pages={f.pages}, status={f.status}")
        print(f"Total blocks: {len(store.blocks)} (vision_needed={sum(1 for b in store.blocks if b.needs_vision)})")
        print(f"Quarantined sheets: {store.quarantined_sheets}")
        print(f"Issues: {len(issues)}")
    else:
        print(f"Note: {sample_dir} is empty or missing. Running synthetic smoke test...")
        run_synthetic_smoke_test()


if __name__ == "__main__":
    main()
