import frappe
from frappe.tests.utils import FrappeTestCase
from ain_motabaq.services.auth_service import create_or_get_mobile_user, issue_session_token, revoke_session
from ain_motabaq.services.report_service import create_report, get_my_reports
from ain_motabaq.services.complaint_service import create_complaint, get_my_complaints

class TestAinMotabaqPersistence(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.phone = "770000099"
        self.cleanup()

    def tearDown(self):
        self.cleanup()

    def cleanup(self):
        profile_name = frappe.db.get_value("Ain Motabaq User Profile", {"mobile_number": self.phone}, "name")
        if profile_name:
            frappe.db.delete("Ain Motabaq Session Token", {"user_profile": profile_name})
            reps = frappe.get_all("Ain Motabaq Report", filters={"user_profile": profile_name}, pluck="name")
            for r in reps:
                frappe.delete_doc("Ain Motabaq Report", r, ignore_permissions=True, force=True)
            cmps = frappe.get_all("Ain Motabaq Complaint", filters={"user_profile": profile_name}, pluck="name")
            for c in cmps:
                frappe.delete_doc("Ain Motabaq Complaint", c, ignore_permissions=True, force=True)
            savs = frappe.get_all("Ain Motabaq Saved Product", filters={"user_profile": profile_name}, pluck="name")
            for s in savs:
                frappe.delete_doc("Ain Motabaq Saved Product", s, ignore_permissions=True, force=True)
            frappe.delete_doc("Ain Motabaq User Profile", profile_name, ignore_permissions=True, force=True)
        frappe.db.commit()

    def test_reinstallation_and_data_persistence(self):
        """
        Simulate user device reinstallation:
        1. User creates account and submits report and complaint.
        2. User logs out (app uninstalled / session revoked).
        3. User logs back in (reinstall): Previous reports and complaints must persist completely.
        """
        # Session 1: Initial install & submission
        p1 = create_or_get_mobile_user(self.phone, full_name="سعيد عبد الله")
        s1 = issue_session_token(p1)
        token1 = s1["token"]

        rep = create_report(p1, {
            "report_category": "EXPIRED_PRODUCT",
            "subject": "بلاغ قبل إعادة التثبيت",
            "description": "بيانات هامة تم إرسالها قبل حذف التطبيق"
        })
        rep_id = rep["report_id"]

        cmp = create_complaint(p1, {
            "complaint_category": "COMMERCIAL_FRAUD",
            "facility_name": "سوبرماركت الواحة",
            "description": "شكوى تم تسجيلها قبل حذف التطبيق"
        })
        cmp_id = cmp["complaint_id"]

        # Simulate App Uninstall: Token is revoked
        revoke_session(token1)

        # Session 2: User reinstalls app on new or reset device
        # Authenticates via phone OTP
        p2 = create_or_get_mobile_user(self.phone)
        self.assertEqual(p1, p2, "Profile identity must persist across reinstalls.")

        s2 = issue_session_token(p2)
        self.assertNotEqual(token1, s2["token"], "New session token must be distinct.")

        # Sync from server: retrieve existing user records
        my_reports = get_my_reports(p2)
        self.assertGreaterEqual(my_reports["total_count"], 1)
        self.assertTrue(any(r["name"] == rep_id for r in my_reports["reports"]))

        my_complaints = get_my_complaints(p2)
        self.assertGreaterEqual(my_complaints["total_count"], 1)
        self.assertTrue(any(c["name"] == cmp_id for c in my_complaints["complaints"]))
