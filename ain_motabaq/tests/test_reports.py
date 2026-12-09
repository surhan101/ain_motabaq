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
                frappe.delete_doc("Ain Motabaq Report", r, ignore_permissions=True, force=True)
        # Clean any remaining reports linked to profile
        for r in frappe.get_all("Ain Motabaq Report", filters={"user_profile": self.profile_name}, pluck="name"):
            frappe.delete_doc("Ain Motabaq Report", r, ignore_permissions=True, force=True)
        if frappe.db.exists("Ain Motabaq User Profile", self.profile_name):
            frappe.delete_doc("Ain Motabaq User Profile", self.profile_name, ignore_permissions=True, force=True)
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

    def test_report_create_api_response_envelope(self):
        """Verify API HTTP response envelope matches unified contract specification."""
        import json
        from werkzeug.test import EnvironBuilder
        from werkzeug.wrappers import Request
        from ain_motabaq.services.auth_service import issue_session_token
        from ain_motabaq.api.v1.reports import create

        sess = issue_session_token(self.profile_name)
        payload = {
            "report_category": "OTHER",
            "subject": "مخالفة عامة للتجربة",
            "description": "تجربة فحص هيكل استجابة API الموحد",
            "store_name": "متجر الاختبار التجريبي"
        }

        builder = EnvironBuilder(
            path="/api/method/ain_motabaq.api.v1.reports.create",
            method="POST",
            headers={"Authorization": f"Bearer {sess['token']}"},
            data=json.dumps(payload),
            content_type="application/json"
        )
        frappe.local.request = Request(builder.get_environ())
        frappe.local.form_dict = frappe._dict(payload)

        res = create()
        # 1. Verify Top-Level Canonical Envelope
        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("code"), "REPORT_CREATED")
        self.assertEqual(res.get("message"), "Report submitted successfully.")
        self.assertIn("data", res)

        # 2. Verify Inner Data fields
        data = res["data"]
        self.assertIn("report_id", data)
        self.assertTrue(data["report_id"].startswith("REP-"))
        self.assertEqual(data.get("status"), "SUBMITTED")
        # Retain backward compatibility field
        self.assertTrue(data.get("success"))
        self.created_reports.append(data["report_id"])

    def test_report_lifecycle_smart_defaults(self):
        """Verify before_insert lifecycle hook sets smart defaults for omitted metadata."""
        from frappe.utils import today
        doc = frappe.get_doc({
            "doctype": "Ain Motabaq Report",
            "user_profile": self.profile_name,
            "description": "تجربة القيم الافتراضية الذكية للبلاغات",
            "status": "Pending",  # should be normalized to SUBMITTED
        })
        doc.report_category = ""  # Force empty to test fallback
        doc.flags.ignore_permissions = True
        doc.insert()
        self.created_reports.append(doc.name)

        self.assertEqual(doc.status, "SUBMITTED")
        self.assertEqual(doc.report_category, "OTHER")
        self.assertEqual(doc.subject, "بلاغ مخالفة / Violation Report")
        self.assertEqual(str(doc.submission_date), str(today()))
        self.assertEqual(doc.source, "API/Gateway")
