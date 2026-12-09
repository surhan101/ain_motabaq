import frappe
from frappe.tests.utils import FrappeTestCase
from ain_motabaq.services.product_service import (
    lookup_by_barcode,
    search_products,
    get_product_alerts,
)

class TestAinMotabaqProducts(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.test_barcode = "6289999000011"
        self.expired_barcode = "6289999000028"
        self.withdrawn_barcode = "6289999000035"
        self.inspection_barcode = "6289999000042"
        self.cleanup()

        # 1. Conforming active product
        frappe.get_doc({
            "doctype": "Ain Motabaq Product",
            "barcode": self.test_barcode,
            "product_name_ar": "عصير برتقال طبيعي",
            "brand": "الروابي",
            "conformity_status": "CONFORMING",
            "certificate_expiry_date": "2030-12-31",
            "standard_specification": "المواصفة القياسية رقم 88/2020",
            "is_active": 1
        }).insert(ignore_permissions=True)

        # 2. Expired certificate product
        frappe.get_doc({
            "doctype": "Ain Motabaq Product",
            "barcode": self.expired_barcode,
            "product_name_ar": "حليب مبستر مجفف",
            "brand": "المراعي",
            "conformity_status": "CONFORMING",
            "certificate_expiry_date": "2021-01-01",  # Past date
            "standard_specification": "المواصفة القياسية رقم 15/2015",
            "is_active": 1
        }).insert(ignore_permissions=True)

        # 3. Withdrawn product (Recall/Ban)
        frappe.get_doc({
            "doctype": "Ain Motabaq Product",
            "barcode": self.withdrawn_barcode,
            "product_name_ar": "مكمل غذائي محظور",
            "brand": "باور بلس",
            "conformity_status": "WITHDRAWN",
            "organization_notes": "مسحوب من الأسواق لعدم مطابقة المكونات للحدود المسموحة",
            "is_active": 1
        }).insert(ignore_permissions=True)

        # 4. Under inspection product
        frappe.get_doc({
            "doctype": "Ain Motabaq Product",
            "barcode": self.inspection_barcode,
            "product_name_ar": "مياه شرب معبأة قيد الاختبار",
            "brand": "مياه الصفا",
            "conformity_status": "UNDER_INSPECTION",
            "is_active": 1
        }).insert(ignore_permissions=True)

        frappe.db.commit()

    def tearDown(self):
        self.cleanup()

    def cleanup(self):
        for bc in (self.test_barcode, self.expired_barcode, self.withdrawn_barcode, self.inspection_barcode):
            if frappe.db.exists("Ain Motabaq Product", f"PROD-{bc}"):
                frappe.delete_doc("Ain Motabaq Product", f"PROD-{bc}", ignore_permissions=True, force=True)
        frappe.db.commit()

    def test_lookup_existing_product_returns_found(self):
        """Authoritative lookup must return FOUND with official conforming details."""
        res = lookup_by_barcode(self.test_barcode)
        self.assertEqual(res["status"], "FOUND")
        self.assertTrue(res["found"])
        self.assertEqual(res["product"]["product_name_ar"], "عصير برتقال طبيعي")
        self.assertEqual(res["product"]["conformity_status"], "CONFORMING")
        self.assertTrue(res["product"]["is_conforming"])

    def test_lookup_expired_certificate_returns_expired(self):
        """Expired certificate must evaluate to EXPIRED, never conforming."""
        res = lookup_by_barcode(self.expired_barcode)
        self.assertEqual(res["status"], "FOUND")
        self.assertTrue(res["found"])
        self.assertEqual(res["product"]["conformity_status"], "EXPIRED")
        self.assertFalse(res["product"]["is_conforming"])
        self.assertIn("منتهية الصلاحية", res["product"]["status_label_ar"])

    def test_lookup_withdrawn_product_returns_withdrawn(self):
        """Withdrawn product must clearly indicate withdrawal/ban."""
        res = lookup_by_barcode(self.withdrawn_barcode)
        self.assertEqual(res["status"], "FOUND")
        self.assertTrue(res["found"])
        self.assertEqual(res["product"]["conformity_status"], "WITHDRAWN")
        self.assertFalse(res["product"]["is_conforming"])

    def test_lookup_under_inspection_not_conforming(self):
        """Under inspection must never be treated as conforming."""
        res = lookup_by_barcode(self.inspection_barcode)
        self.assertEqual(res["status"], "FOUND")
        self.assertTrue(res["found"])
        self.assertEqual(res["product"]["conformity_status"], "UNDER_INSPECTION")
        self.assertFalse(res["product"]["is_conforming"])

    def test_lookup_unregistered_product_returns_not_found(self):
        """Unknown barcode must return NOT_FOUND, never fabricate conformity."""
        res = lookup_by_barcode("0000000000000")
        self.assertEqual(res["status"], "NOT_FOUND")
        self.assertFalse(res["found"])
        self.assertIn("غير مسجل", res["message"])

    def test_lookup_empty_barcode_returns_insufficient_data(self):
        res = lookup_by_barcode("")
        self.assertEqual(res["status"], "INSUFFICIENT_DATA")
        self.assertFalse(res["found"])

    def test_search_products_pagination(self):
        res = search_products(query="عصير", page=1, page_length=10)
        self.assertIn("products", res)
        self.assertGreaterEqual(res["total_count"], 1)
        self.assertTrue(any(p["barcode"] == self.test_barcode for p in res["products"]))

    def test_get_product_alerts(self):
        """Withdrawn or non-conforming products must be returned as alerts."""
        res = get_product_alerts(page=1, page_length=10)
        self.assertIn("alerts", res)
        self.assertGreaterEqual(res["total_count"], 1)
        self.assertTrue(any(a["barcode"] == self.withdrawn_barcode for a in res["alerts"]))

    def test_lookup_without_erpnext_item_barcode_returns_not_found(self):
        """Barcode lookup must cleanly return NOT_FOUND when ERPNext is not installed."""
        from unittest.mock import patch

        orig_exists = frappe.db.exists

        def mock_exists(dt, dn=None, *args, **kwargs):
            if dt == "DocType" and dn in ("Item Barcode", "Item"):
                return False
            return orig_exists(dt, dn, *args, **kwargs)

        with patch.object(frappe.db, "exists", side_effect=mock_exists):
            res = lookup_by_barcode("0000000000000")
            self.assertEqual(res["status"], "NOT_FOUND")
            self.assertFalse(res["found"])

    def test_sync_cursor_normalizes_iso_timezone(self):
        """Sync cursor parser must normalize ISO timestamps for both MariaDB and PostgreSQL."""
        from ain_motabaq.api.v1.sync import _parse_cursor

        dt_str, name_str = _parse_cursor("2026-12-09T22:30:00+03:00::REP-001")
        self.assertEqual(dt_str, "2026-12-09 22:30:00.000000")
        self.assertEqual(name_str, "REP-001")

    def test_migration_patch_uses_cross_db_add_index(self):
        """Index patch must check table_exists(doctype) and invoke frappe.db.add_index."""
        from unittest.mock import patch
        from ain_motabaq.patches.v1_0.add_sync_and_performance_indexes import execute

        with patch.object(frappe.db, "table_exists", return_value=True) as mock_te, \
             patch.object(frappe.db, "add_index") as mock_ai:
            execute()
            self.assertEqual(mock_te.call_count, 5)
            self.assertEqual(mock_ai.call_count, 5)
            mock_te.assert_any_call("Ain Motabaq Report")
            mock_ai.assert_any_call("Ain Motabaq Report", ["user_profile", "modified"], index_name="idx_report_user_modified")
