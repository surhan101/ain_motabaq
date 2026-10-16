import frappe
from frappe.tests.utils import FrappeTestCase
from ain_motabaq.services.auth_service import create_or_get_mobile_user
from ain_motabaq.services.report_service import create_report, get_my_reports, get_report_details

class TestAinMotabaqReports(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.phone = "770000002"
        self.profile_name = create_or_get_mobile_user(self.phone, full_name="مبلغ تجريبي")
        self.created_reports = []

    def tearDown(self):
        for r in self.created_reports:
            if frappe.db.exists("Ain Motabaq Report", r):
                frappe.delete_doc("Ain Motabaq Report", r, ignore_permissions=True)
        if frappe.db.exists("Ain Motabaq User Profile", self.profile_name):
            frappe.delete_doc("Ain Motabaq User Profile", self.profile_name, ignore_permissions=True)
        frappe.db.commit()

    def test_create_and_retrieve_report(self):
        data = {
            "report_category": "EXPIRED_PRODUCT",
            "subject": "زبادي منتهي الصلاحية",
            "description": "معروض في ثلاجة العرض بتاريخ منتهي منذ أسبوعين",
            "product_barcode": "6281006560021",
            "store_name": "سوبرماركت المدينة",
            "latitude": 15.3500,
            "longitude": 44.2000
        }
        res = create_report(self.profile_name, data)
        self.assertTrue(res["success"])
        report_id = res["report_id"]
        self.created_reports.append(report_id)

        # Check reference format
        self.assertTrue(report_id.startswith("REP-"))

        # Verify listing
        my_reports = get_my_reports(self.profile_name)
        self.assertGreaterEqual(my_reports["total_count"], 1)
        self.assertTrue(any(r["name"] == report_id for r in my_reports["reports"]))

        # Verify details
        details = get_report_details(self.profile_name, report_id)
        self.assertEqual(details["subject"], "زبادي منتهي الصلاحية")
        self.assertEqual(details["status"], "SUBMITTED")
        self.assertEqual(details["store_name"], "سوبرماركت المدينة")

    def test_validation_missing_required_fields(self):
        with self.assertRaises(frappe.exceptions.ValidationError):
            create_report(self.profile_name, {"report_category": "EXPIRED_PRODUCT", "subject": ""})
