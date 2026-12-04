"""Deterministic unit tests for TenderLens validation, SI conversion, and Excel quarantine."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import openpyxl
from core.schema import EvidenceRef, FileRecord, PageBlock, PageStore, PumpParameter, PumpQuantity, PumpSpec, TenderCondition
from ingest.excel_reader import read_excel
from pipeline.validate import _to_si, validate_tender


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


if __name__ == "__main__":
    unittest.main()
