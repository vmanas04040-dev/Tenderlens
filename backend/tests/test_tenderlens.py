"""Deterministic unit tests for TenderLens validation, SI conversion, and Excel quarantine."""

import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import openpyxl
from fastapi.testclient import TestClient
from core.schema import AmendmentRecord, EvidenceRef, FileRecord, PageBlock, PageStore, PumpParameter, PumpQuantity, PumpSpec, TenderCondition
from ingest.excel_reader import read_excel
from main import app
from pipeline.amendments import _keys_match, apply_amendments
from pipeline.classify import extract_precedence_order
from pipeline.validate import _to_si, deduplicate_pump_parameters, deduplicate_special_requirements, validate_tender


class TestTenderLensValidation(unittest.TestCase):
    def test_pint_si_conversions(self) -> None:
        val, unit = _to_si(285, "LPS", "capacity")
        self.assertAlmostEqual(val, 1026.0, places=2)
        self.assertEqual(unit, "m3/h")

        val2, unit2 = _to_si("Capacity: 0 - 315 LPH (adjustable)", None, "capacity")
        self.assertAlmostEqual(val2, 0.315, places=3)
        self.assertEqual(unit2, "m3/h")

        val3, unit3 = _to_si(6, "kg/cm2", "discharge_pressure")
        self.assertAlmostEqual(val3, 5.884, places=2)
        self.assertEqual(unit3, "bar")

    def test_critical_consequence_floor_only(self) -> None:
        store = PageStore(
            tender_id="test1",
            files=[FileRecord(filename="nit.pdf", role="MAIN_TENDER", pages=1)],
            blocks=[
                PageBlock(
                    block_id="nit.pdf::p1::text",
                    file="nit.pdf",
                    page_or_sheet="Page 1",
                    source_type="digital_text",
                    text="EMD of Rs 5,00,000 is required. Bids without EMD shall be summarily rejected. Standard payment 30 days.",
                )
            ],
        )
        cond_critical = TenderCondition(
            id="C1",
            category="deposit_emd",
            severity="ROUTINE",
            title="EMD",
            detail="Bids without EMD shall be summarily rejected.",
            evidence=[EvidenceRef(file="nit.pdf", page_or_sheet="Page 1", quote="Bids without EMD shall be summarily rejected.")],
        )
        cond_routine = TenderCondition(
            id="C2",
            category="payment_contract",
            severity="ROUTINE",
            title="Payment",
            detail="Standard payment 30 days.",
            evidence=[EvidenceRef(file="nit.pdf", page_or_sheet="Page 1", quote="Standard payment 30 days.")],
        )
        validate_tender(store, [], [cond_critical, cond_routine])
        self.assertEqual(cond_critical.severity, "CRITICAL")
        self.assertEqual(cond_routine.severity, "ROUTINE")
        self.assertTrue(cond_critical.evidence[0].verified)

    def test_physics_at_least_and_quantity_mismatch(self) -> None:
        store = PageStore(
            tender_id="test2",
            blocks=[
                PageBlock(
                    block_id="b1",
                    file="nit.pdf",
                    page_or_sheet="Page 1",
                    source_type="digital_text",
                    text="Minimum pump efficiency 80%. Motor rating shall have 15% margin over BKW.",
                )
            ],
        )
        pump = PumpSpec(
            pump_id="DS-99",
            name="Test Pump",
            qty=PumpQuantity(total=3, working=2, standby=2),  # 2+2 != 3
            parameters=[
                PumpParameter(key="capacity", category="hydraulic", value=500, unit_original="m3/h"),
                PumpParameter(key="rated_head", category="hydraulic", value=60, unit_original="m"),
                PumpParameter(key="motor_power", category="driver", value=50, unit_original="kW"),  # way too small (~117 kW needed)
            ],
        )
        issues = validate_tender(store, [pump], [])
        types = {i.type for i in issues}
        self.assertIn("QUANTITY_MISMATCH", types)
        self.assertIn("PHYSICS_WARNING", types)

    def test_excel_hidden_sheet_quarantine(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "boq.xlsx"
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Active_BOQ"
            ws.append(["Item", "Qty"])
            ws.append(["Pump A", 2])
            hidden = wb.create_sheet("Old_Draft_Sheet")
            hidden.sheet_state = "hidden"
            hidden.append(["Do not use"])
            wb.save(str(path))
            wb.close()

            blocks, quarantined, total = read_excel(path, "boq.xlsx")
            self.assertEqual(total, 2)
            self.assertEqual(len(blocks), 1)
            self.assertEqual(len(quarantined), 1)
            self.assertEqual(quarantined[0]["sheet"], "Old_Draft_Sheet")
            self.assertEqual(quarantined[0]["reason"], "Sheet state is 'hidden'")

    def test_duplicate_params_null_values_was_cleanup_and_special_reqs(self) -> None:
        store = PageStore(
            tender_id="test_bugs",
            blocks=[PageBlock(block_id="b1", file="ds.pdf", page_or_sheet="Page 1", source_type="digital_text", text="Cast Iron IS 210 FG 260")],
        )
        pump = PumpSpec(
            pump_id="DS-01",
            name="Sewage Pump",
            parameters=[
                PumpParameter(key="Rated Flow", category="hydraulic", value=250, unit_original="m3/h", status="stated"),
                PumpParameter(key="rated_flow", category="hydraulic", value=260, unit_original="m3/h", status="amended", was="250 m3/h"),
                PumpParameter(key="Rated Total Dynamic Head", category="hydraulic", value=32, unit_original="m", status="stated"),
                PumpParameter(key="rated_tdh", category="hydraulic", value=32, unit_original="m", status="stated"),
                PumpParameter(key="Motor Rating", category="driver", value=45, unit_original="kW", status="stated"),
                PumpParameter(key="motor_voltage", category="driver", value="415 V", status="stated", was="415V"),
                PumpParameter(key="casing_moc", category="moc", value="Cast Iron IS 210 FG 260", status="stated"),
                PumpParameter(key="starter_type", category="driver", value=None, status="stated"),
                PumpParameter(key="pump_head_check", category="hydraulic", value="26 m", unit_original="m", status="stated"),
                PumpParameter(key="aux_power", category="driver", value="30 kW", unit_original="kW", status="stated"),
                PumpParameter(key="supply_voltage", category="driver", value="415V, 3-Phase, 50 Hz", unit_original="V", status="stated"),
            ],
            special_requirements=[
                "Duty point must lie within 80% to 110% of BEP flow",
                "Duty point must lie within 80% to 110% of BEP",
            ],
        )
        validate_tender(store, [pump], [])
        keys = [p.key for p in pump.parameters]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertIn("rated_flow", keys)
        self.assertIn("rated_head", keys)
        self.assertIn("motor_power", keys)
        self.assertNotIn("starter_type", keys)  # omitted when value=None and no quote
        voltage_p = [p for p in pump.parameters if p.key == "motor_voltage"][0]
        self.assertIsNone(voltage_p.was)
        casing_p = [p for p in pump.parameters if p.key == "casing_moc"][0]
        self.assertEqual(casing_p.value, "Cast Iron IS 210 FG 260")
        self.assertEqual(len(pump.special_requirements), 1)
        by_k = {p.key: p for p in pump.parameters}
        self.assertIsInstance(by_k["pump_head_check"].value, float)
        self.assertEqual(by_k["pump_head_check"].value, 26.0)
        self.assertEqual(by_k["aux_power"].value, 30.0)
        self.assertEqual(by_k["supply_voltage"].value, 415.0)

    def test_corrigendum_deadline_does_not_overwrite_wrong_condition(self) -> None:
        c8 = TenderCondition(
            id="COND-08",
            category="deadline",
            title="Bid Submission Deadline Extension",
            detail="Earlier date 15-01-2027",
        )
        c9 = TenderCondition(
            id="COND-09",
            category="deadline",
            title="Technical Bid Opening Date",
            detail="Earlier opening 17-01-2027",
        )
        patches = [
            AmendmentRecord(
                target="deadline",
                field="bid_submission_deadline",
                old_value="15-01-2027",
                new_value="28-01-2027 17:00 hrs",
                source_file="Corrigendum_01.pdf",
            ),
            AmendmentRecord(
                target="deadline",
                field="technical_bid_opening_date",
                old_value="17-01-2027",
                new_value="30-01-2027 (11:00 HRS IST)",
                source_file="Corrigendum_01.pdf",
            ),
        ]
        apply_amendments([], [c8, c9], patches)
        self.assertIn("28-01-2027", c8.detail)
        self.assertNotIn("30-01-2027", c8.detail)
        self.assertIn("30-01-2027", c9.detail)
        self.assertEqual(c8.deadline_iso, "2027-01-28T17:00:00")
        self.assertEqual(c9.deadline_iso, "2027-01-30T11:00:00")

    def test_amendment_key_matching_does_not_bleed(self) -> None:
        self.assertTrue(_keys_match("rated_head", "head"))
        self.assertFalse(_keys_match("operating_head_range", "rated_head"))
        self.assertFalse(_keys_match("operating_head_range", "head"))

    def test_kv_unit_sync_labeled_amendment_physics_bounds_and_precedence(self) -> None:
        store = PageStore(
            tender_id="test_audit_fixes",
            blocks=[
                PageBlock(
                    block_id="boq::Notes",
                    file="boq.xlsx",
                    page_or_sheet="Notes",
                    source_type="excel_sheet",
                    text="In case of discrepancy, the order of precedence in GCC Clause 4.3 shall apply.",
                ),
                PageBlock(
                    block_id="nit::p8",
                    file="nit.pdf",
                    page_or_sheet="Page 8",
                    source_type="digital_text",
                    text="4.3 Order of Precedence\n(a) Corrigenda and addenda\n(b) Special Conditions\n(c) Data Sheets\n(d) Technical Specifications",
                ),
            ],
        )
        precedence = extract_precedence_order(store)
        self.assertGreaterEqual(len(precedence), 3)
        self.assertIn("Corrigenda", precedence[0])

        pump = PumpSpec(
            pump_id="DS-02",
            name="Clear Water Pump",
            parameters=[
                PumpParameter(
                    key="motor_voltage",
                    category="driver",
                    value=3.3,
                    unit_original="V",
                    status="derived",
                    evidence=[EvidenceRef(file="nit.pdf", page_or_sheet="Page 14", quote="motors rated above 150 kW: 3.3 kV, 3 phase")],
                ),
                PumpParameter(key="rated_head", category="hydraulic", value="Rated head: 72 m", unit_original="m", status="amended", was="68 m"),
                PumpParameter(key="npsh_available", category="hydraulic", value=10.1, unit_original="m", status="stated"),
                PumpParameter(key="npsh_required", category="hydraulic", value=11.0, unit_original="m", status="stated"),
            ],
        )
        issues = validate_tender(store, [pump], [])
        by_k = {p.key: p for p in pump.parameters}
        self.assertEqual(by_k["motor_voltage"].unit_original, "kV")
        self.assertAlmostEqual(by_k["motor_voltage"].value_si, 3300.0, places=1)
        self.assertEqual(by_k["rated_head"].value, 72.0)
        self.assertIn("PHYSICS_WARNING", {i.type for i in issues})

    def test_zip_upload_and_exports_e2e(self) -> None:
        import pymupdf

        buf = io.BytesIO()
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((50, 50), "DS-01 Clear Water Pump: 200 m3/hr at 45 m head. Bids without EMD rejected.")
        pdf_bytes = doc.tobytes()
        doc.close()

        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("tender_sample.pdf", pdf_bytes)
        buf.seek(0)

        client = TestClient(app)
        res = client.post("/api/analyze", files=[("files", ("pack.zip", buf.getvalue(), "application/zip"))])
        self.assertEqual(res.status_code, 200)
        job_id = res.json()["job_id"]

        st = client.get(f"/api/status/{job_id}").json()
        self.assertEqual(st["status"], "completed")
        self.assertEqual(client.get(f"/api/export/{job_id}/json").status_code, 200)
        self.assertEqual(client.get(f"/api/export/{job_id}/excel").status_code, 200)


if __name__ == "__main__":
    unittest.main()
