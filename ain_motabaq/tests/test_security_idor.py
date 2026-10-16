import frappe
from frappe.tests.utils import FrappeTestCase
from ain_motabaq.services.auth_service import create_or_get_mobile_user, issue_session_token
from ain_motabaq.services.report_service import create_report, get_report_details
from ain_motabaq.services.complaint_service import create_complaint, get_complaint_details

class TestAinMotabaqSecurityIDOR(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.user_a_phone = "770000010"
        self.user_b_phone = "770000020"
        self.profile_a = create_or_get_mobile_user(self.user_a_phone, full_name="المستخدم أ")
        self.profile_b = create_or_get_mobile_user(self.user_b_phone, full_name="المستخدم ب")
        self.cleanup_records = []

        # Create Report for User A
        rep_res = create_report(self.profile_a, {
            "report_category": "COUNTERFEIT",
            "subject": "تقرير المستخدم أ السري",
            "description": "تفاصيل خاصة بالمستخدم أ"
        })
        self.report_a_id = rep_res["report_id"]
        self.cleanup_records.append(("Ain Motabaq Report", self.report_a_id))

        # Create Complaint for User A
        cmp_res = create_complaint(self.profile_a, {
            "complaint_category": "COMMERCIAL_FRAUD",
            "facility_name": "متجر ألف",
            "description": "شكوى خاصة بالمستخدم أ"
        })
        self.complaint_a_id = cmp_res["complaint_id"]
        self.cleanup_records.append(("Ain Motabaq Complaint", self.complaint_a_id))

    def tearDown(self):
        frappe.set_user("Administrator")
        for dt, dn in self.cleanup_records:
            if frappe.db.exists(dt, dn):
                frappe.delete_doc(dt, dn, ignore_permissions=True, force=True)
        for prof in [getattr(self, "profile_a", None), getattr(self, "profile_b", None)]:
            if prof and frappe.db.exists("Ain Motabaq User Profile", prof):
                frappe.db.delete("Ain Motabaq Session Token", {"user_profile": prof})
                frappe.delete_doc("Ain Motabaq User Profile", prof, ignore_permissions=True, force=True)
        frappe.db.commit()

    def test_user_b_cannot_access_user_a_report(self):
        """User B must be strictly forbidden from accessing User A's report (IDOR Protection)."""
        # User A can access own report
        doc = get_report_details(self.profile_a, self.report_a_id)
        self.assertEqual(doc["name"], self.report_a_id)

        # Switch context to non-admin: User B attempting to access User A's report must raise PermissionError
        user_b = frappe.db.get_value("Ain Motabaq User Profile", self.profile_b, "user")
        frappe.set_user(user_b)
        with self.assertRaises(frappe.exceptions.PermissionError):
            get_report_details(self.profile_b, self.report_a_id)

    def test_user_b_cannot_access_user_a_complaint(self):
        """User B must be strictly forbidden from accessing User A's complaint (IDOR Protection)."""
        # User A can access own complaint
        doc = get_complaint_details(self.profile_a, self.complaint_a_id)
        self.assertEqual(doc["name"], self.complaint_a_id)

        # User B attempting to access User A's complaint must raise PermissionError
        user_b = frappe.db.get_value("Ain Motabaq User Profile", self.profile_b, "user")
        frappe.set_user(user_b)
        with self.assertRaises(frappe.exceptions.PermissionError):
            get_complaint_details(self.profile_b, self.complaint_a_id)

    def test_token_hash_stored_not_plaintext(self):
        """Plaintext session tokens must never be persisted in MariaDB."""
        session_info = issue_session_token(self.profile_a)
        raw_token = session_info["token"]

        # Search DB for raw_token text
        match_raw = frappe.db.get_value("Ain Motabaq Session Token", {"token_hash": raw_token})
        self.assertIsNone(match_raw)

    def test_mobile_role_desk_access_disabled(self):
        """Public mobile user role must strictly have desk_access = 0."""
        desk_access = frappe.db.get_value("Role", "Ain Motabaq Mobile User", "desk_access")
        self.assertEqual(desk_access, 0)
