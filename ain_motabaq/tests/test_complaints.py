import frappe
from frappe.tests.utils import FrappeTestCase
from ain_motabaq.services.auth_service import create_or_get_mobile_user
from ain_motabaq.services.complaint_service import create_complaint, get_my_complaints, get_complaint_details

class TestAinMotabaqComplaints(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.phone = "770000003"
        self.profile_name = create_or_get_mobile_user(self.phone, full_name="صاحب شكوى تجريبي")
        self.created_complaints = []

    def tearDown(self):
        for c in self.created_complaints:
            if frappe.db.exists("Ain Motabaq Complaint", c):
                frappe.delete_doc("Ain Motabaq Complaint", c, ignore_permissions=True, force=True)
        # Clean any remaining complaints linked to profile
        for c in frappe.get_all("Ain Motabaq Complaint", filters={"user_profile": self.profile_name}, pluck="name"):
            frappe.delete_doc("Ain Motabaq Complaint", c, ignore_permissions=True, force=True)
        if frappe.db.exists("Ain Motabaq User Profile", self.profile_name):
            frappe.delete_doc("Ain Motabaq User Profile", self.profile_name, ignore_permissions=True, force=True)
        frappe.db.commit()

    def test_create_and_retrieve_complaint(self):
        data = {
            "complaint_category": "DEFECTIVE_PRODUCT",
            "facility_name": "شركة السلام التجارية",
            "description": "شراء جهاز كهربائي غير مطابق وتوقف عن العمل بعد يوم واحد ورفض التاجر الاستبدال"
        }
        res = create_complaint(self.profile_name, data)
        self.assertTrue(res["success"])
        complaint_id = res["complaint_id"]
        self.created_complaints.append(complaint_id)

        # Check reference format
        self.assertTrue(complaint_id.startswith("CMP-"))

        # Verify listing
        my_complaints = get_my_complaints(self.profile_name)
        self.assertGreaterEqual(my_complaints["total_count"], 1)
        self.assertTrue(any(c["name"] == complaint_id for c in my_complaints["complaints"]))

        # Verify details
        details = get_complaint_details(self.profile_name, complaint_id)
        self.assertEqual(details["facility_name"], "شركة السلام التجارية")
        self.assertEqual(details["status"], "SUBMITTED")

    def test_validation_missing_required_fields(self):
        with self.assertRaises(frappe.exceptions.ValidationError):
            create_complaint(self.profile_name, {"complaint_category": "DEFECTIVE_PRODUCT", "facility_name": ""})

    def test_complaint_create_api_response_envelope(self):
        """Verify API HTTP response envelope matches unified contract specification."""
        import json
        from werkzeug.test import EnvironBuilder
        from werkzeug.wrappers import Request
        from ain_motabaq.services.auth_service import issue_session_token
        from ain_motabaq.api.v1.complaints import create

        sess = issue_session_token(self.profile_name)
        payload = {
            "complaint_category": "DEFECTIVE_PRODUCT",
            "facility_name": "معرض الإلكترونيات التجريبي",
            "description": "تجربة فحص هيكل استجابة الشكاوى الموحد"
        }

        builder = EnvironBuilder(
            path="/api/method/ain_motabaq.api.v1.complaints.create",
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
        self.assertEqual(res.get("code"), "COMPLAINT_CREATED")
        self.assertEqual(res.get("message"), "Complaint submitted successfully.")
        self.assertIn("data", res)

        # 2. Verify Inner Data fields
        data = res["data"]
        self.assertIn("complaint_id", data)
        self.assertTrue(data["complaint_id"].startswith("CMP-"))
        self.assertEqual(data.get("status"), "SUBMITTED")
        # Retain backward compatibility field
        self.assertTrue(data.get("success"))
        self.created_complaints.append(data["complaint_id"])

    def test_complaint_lifecycle_smart_defaults(self):
        """Verify before_insert lifecycle hook sets smart defaults for omitted metadata."""
        from frappe.utils import today
        doc = frappe.get_doc({
            "doctype": "Ain Motabaq Complaint",
            "user_profile": self.profile_name,
            "facility_name": "منشأة ذكية بدون ميتاداتا",
            "description": "تجربة القيم الافتراضية الذكية لدورة حياة الشكاوى",
            "status": "Pending",  # should be normalized to SUBMITTED
        })
        doc.complaint_category = ""  # Force empty to test fallback
        doc.flags.ignore_permissions = True
        doc.insert()
        self.created_complaints.append(doc.name)

        self.assertEqual(doc.status, "SUBMITTED")
        self.assertEqual(doc.complaint_category, "OTHER")
        self.assertEqual(str(doc.submission_date), str(today()))
        self.assertEqual(doc.source, "API/Gateway")
