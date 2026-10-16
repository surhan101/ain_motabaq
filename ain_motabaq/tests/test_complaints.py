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
                frappe.delete_doc("Ain Motabaq Complaint", c, ignore_permissions=True)
        if frappe.db.exists("Ain Motabaq User Profile", self.profile_name):
            frappe.delete_doc("Ain Motabaq User Profile", self.profile_name, ignore_permissions=True)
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
