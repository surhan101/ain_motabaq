import frappe
from frappe.tests.utils import FrappeTestCase
from ain_motabaq.services.product_service import lookup_by_barcode, search_products

class TestAinMotabaqProducts(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.test_barcode = "6289999000011"
        self.cleanup()
        
        # Create authoritative test product
        doc = frappe.get_doc({
            "doctype": "Ain Motabaq Product",
            "barcode": self.test_barcode,
            "product_name_ar": "عصير برتقال طبيعي",
            "brand": "الروابي",
            "conformity_status": "CONFORMING",
            "standard_specification": "المواصفة القياسية رقم 88/2020",
            "is_active": 1
        })
        doc.insert(ignore_permissions=True)
        frappe.db.commit()

    def tearDown(self):
        self.cleanup()

    def cleanup(self):
        if frappe.db.exists("Ain Motabaq Product", f"PROD-{self.test_barcode}"):
            frappe.delete_doc("Ain Motabaq Product", f"PROD-{self.test_barcode}", ignore_permissions=True)
            frappe.db.commit()

    def test_lookup_existing_product_returns_found(self):
        """Authoritative lookup must return FOUND with official details."""
        res = lookup_by_barcode(self.test_barcode)
        self.assertEqual(res["status"], "FOUND")
        self.assertTrue(res["found"])
        self.assertEqual(res["product"]["product_name_ar"], "عصير برتقال طبيعي")
        self.assertEqual(res["product"]["conformity_status"], "CONFORMING")

    def test_lookup_unregistered_product_returns_not_found(self):
        """Rule 11: Unknown barcode must return NOT_FOUND, never fabricate conformity."""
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
