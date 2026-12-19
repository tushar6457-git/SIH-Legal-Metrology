import tempfile
import unittest
from pathlib import Path

from backend.app import storage
from backend.app.main import (
    _create_access_token,
    _sanitize_panel_label,
    admin_decide_registration,
    admin_list_registrations,
    escalate_to_higher_officials,
    get_current_inspector,
    get_inspection_analytics,
    get_inspection_by_id,
    get_inspection_history,
    login_inspector,
    re_evaluate_corrected_ocr,
    save_inspection_report,
    LoginRequest,
    ReEvaluateRequest,
    RegistrationDecisionRequest,
    SaveReportRequest,
    EscalateRequest,
)
from backend.app.rules.validator import validate_lmpc_compliance, validate_multi_panel_lmpc
from ocr.extractor import OcrLine, OcrResult, _clean_lmpc_ocr_noise


class TestStorageAndAuth(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        storage.DB_PATH = Path(self.tmp.name) / "test_inspections.db"
        storage.init_db()

    def tearDown(self):
        self.tmp.cleanup()

    def test_verify_inspector_and_jwt_login(self):
        res = login_inspector(LoginRequest(email="tester101@gmail.com", password="tester101"))
        self.assertTrue(res["authenticated"])
        self.assertIn("access_token", res)
        self.assertEqual(res["inspector"]["email"], "tester101@gmail.com")

    def test_save_and_escalate_report_roundtrip(self):
        inspector = {"email": "tester101@gmail.com", "full_name": "Tester 101 (Inspector)", "zone": "Karnataka"}
        saved = save_inspection_report(
            SaveReportRequest(scan_id="scan-001", product_name="Test Soap 100g"),
            inspector=inspector,
        )
        self.assertIsNotNone(saved)
        self.assertEqual(saved["scan_id"], "scan-001")
        self.assertEqual(saved["officer_name"], "Tester 101 (Inspector)")

        escalated = escalate_to_higher_officials(
            "scan-001",
            EscalateRequest(target_authority="Central Enforcement Cell (DoCA)", remarks="Missing USP"),
            inspector=inspector,
        )
        self.assertIsNotNone(escalated)
        self.assertTrue(escalated["escalated"])
        self.assertTrue(escalated["escalation_ref"].startswith("DoCA/LM/2026/"))

        history = get_inspection_history(inspector=inspector)
        self.assertEqual(history["count"], 1)
        fetched = get_inspection_by_id("scan-001", inspector=inspector)
        self.assertEqual(fetched["scan_id"], "scan-001")

    def test_panel_label_sanitization(self):
        self.assertEqual(_sanitize_panel_label("../../etc/passwd", "panel_1"), "______etc_passwd")
        self.assertEqual(_sanitize_panel_label("front_pdp", "panel_1"), "front_pdp")

    def test_analytics_and_admin_registration_flow(self):
        inspector = {"email": "tester101@gmail.com", "full_name": "Tester 101 (Inspector)", "zone": "Karnataka"}
        save_inspection_report(
            SaveReportRequest(scan_id="s-1", product_name="Repeat Brand", status="NON_COMPLIANT", compliance_score=50),
            inspector=inspector,
        )
        save_inspection_report(
            SaveReportRequest(scan_id="s-2", product_name="Repeat Brand", status="NON_COMPLIANT", compliance_score=40),
            inspector=inspector,
        )
        analytics = get_inspection_analytics(scope="mine", inspector=inspector)
        self.assertEqual(analytics["total_inspections"], 2)
        self.assertEqual(analytics["non_compliant_count"], 2)
        self.assertEqual(len(analytics["repeat_offenders"]), 1)

        reg = storage.save_registration("New Officer", "new.officer@gov.in", "9876543210", "EMP-99", "Delhi")
        listed = admin_list_registrations(inspector=inspector)
        self.assertEqual(listed["count"], 1)
        decided = admin_decide_registration(reg["reg_id"], RegistrationDecisionRequest(decision="APPROVED"), inspector=inspector)
        self.assertEqual(decided["status"], "APPROVED")
        verified = storage.verify_inspector("new.officer@gov.in", "Inspector@2026")
        self.assertIsNotNone(verified)


class TestLmpcValidator(unittest.TestCase):
    def _ocr_from_lines(self, texts: list[str], h: int = 1000) -> OcrResult:
        lines = [OcrLine(text=t, confidence=0.95, bbox=(10, 10 + i * 30, 400, 20)) for i, t in enumerate(texts)]
        return OcrResult(engine="test", image_width_px=1000, image_height_px=h, lines=lines, full_text="\n".join(texts))

    def test_uppercase_country_of_origin_and_pin_code(self):
        ocr = self._ocr_from_lines([
            "Common Name: Pure Ghee",
            "Net Qty: 1 L",
            "MRP: ₹650.00 (Inclusive of all taxes)",
            "Mfg Date: 03/2026",
            "Mfd by: GCMMF Ltd, Anand, Gujarat - 388001",
            "Customer Care: 1800-258-3333 care@amul.coop",
            "MADE IN INDIA",
        ])
        report = validate_lmpc_compliance(ocr, is_imported=True)
        self.assertEqual(report["status"], "COMPLIANT")
        self.assertEqual(report["compliance_score"], 100)

    def test_missing_pin_code_flags_major_violation(self):
        ocr = self._ocr_from_lines([
            "Common Name: Serum",
            "Net Qty: 100 ml",
            "MRP: ₹500.00 (Incl. of all taxes)",
            "USP: ₹5.00/ml",
            "Mfg Date: 03/2026",
            "Imported by: Glow Retail, Mumbai",
            "Customer Care: care@glow.in",
        ])
        report = validate_lmpc_compliance(ocr)
        codes = {v["rule_code"] for v in report["violations"]}
        self.assertIn("RULE_6_1_A_PIN_MISSING", codes)

    def test_nutrition_100g_does_not_spoof_net_quantity(self):
        ocr = self._ocr_from_lines([
            "Common Name: Biscuits",
            "Nutrition Information Per 100 g: Energy 450 kcal",
            "MRP: ₹40.00 (Incl. of all taxes)",
            "Mfg Date: 03/2026",
            "Mfd by: ABC Foods, Delhi - 110001",
            "Customer Care: 1800-111-2222",
        ])
        report = validate_lmpc_compliance(ocr)
        codes = {v["rule_code"] for v in report["violations"]}
        self.assertIn("RULE_6_1_C_NET_QTY", codes)

    def test_multipanel_retains_font_violation_and_normalizes_equivalent_qty(self):
        front = self._ocr_from_lines([
            "Common Name: Hair Oil",
            "Net Qty: 500 g",
            "MRP: ₹100 (Inclusive of all taxes)",
            "USP: ₹0.20/g",
        ], h=1000)
        back = self._ocr_from_lines([
            "Net Qty: 0.5 kg",
            "MRP: Rs. 100.00 (Inclusive of all taxes)",
            "Mfg Date: 02/2026",
            "Mfd by: XYZ Care, Pune - 411001",
            "Customer Care: care@xyz.in",
        ], h=1000)
        # 20px / 1000px * 200mm = 4.0mm; with 20x20cm = 400cm2, min is 2.5mm -> passes;
        # use 100cm height -> 20/1000 * 1000mm = 20mm? No, use panel_height_cm=5.0 -> 20/1000*50mm = 1.0mm < 2.5mm
        report = validate_multi_panel_lmpc(
            [("front_pdp", front), ("back_panel", back)],
            panel_width_cm=30.0,
            panel_height_cm=5.0,
        )
        codes = [v["rule_code"] for v in report["violations"]]
        self.assertIn("RULE_7_FONT_HEIGHT", codes)
        self.assertNotIn("CROSS_PANEL_CONFLICT_MRP", codes)
        self.assertNotIn("CROSS_PANEL_CONFLICT_NET_QUANTITY", codes)

    def test_ocr_noise_cleanup_rupee(self):
        self.assertEqual(_clean_lmpc_ocr_noise("MRP: ¥150.00"), "MRP: ₹150.00")
        self.assertEqual(_clean_lmpc_ocr_noise("N.R.P. F99"), "MRP ₹99")

    def test_ecommerce_mode_and_usp_math_and_reevaluate(self):
        res = re_evaluate_corrected_ocr(
            ReEvaluateRequest(
                raw_text=(
                    "Common Name: Face Cream\n"
                    "Net Qty: 100 g\n"
                    "MRP: ₹200.00 (Inclusive of all taxes)\n"
                    "USP: ₹5.00/g\n"
                    "Mfd by: Glow Labs, Delhi - 110001\n"
                    "Customer Care: care@glowlabs.in\n"
                ),
                inspection_mode="ecommerce",
            ),
            _inspector={"email": "tester101@gmail.com"},
        )
        codes = {v["rule_code"] for v in res["violations"]}
        self.assertNotIn("RULE_6_1_D_MFG_DATE", codes)
        self.assertIn("RULE_6_1_AA_ORIGIN", codes)
        self.assertIn("RULE_6_11_USP_MISMATCH", codes)


if __name__ == "__main__":
    unittest.main()
