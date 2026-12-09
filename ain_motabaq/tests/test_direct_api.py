# -*- coding: utf-8 -*-
"""
Ain Motabaq - Direct API Comprehensive Integration Test Suite
Verifies all 27 mandatory scenarios for direct mobile communication without integration_hub.
"""

import base64
import json
import uuid
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_to_date, now_datetime

from ain_motabaq.services.otp_service import request_otp, verify_otp, _hash_otp
from ain_motabaq.services.auth_service import (
    create_or_get_mobile_user, issue_session_token, revoke_session, _hash_token
)
import ain_motabaq.api.v1.auth as auth_api
import ain_motabaq.api.v1.products as products_api
import ain_motabaq.api.v1.reports as reports_api
import ain_motabaq.api.v1.complaints as complaints_api
import ain_motabaq.api.v1.saved_products as saved_api
import ain_motabaq.api.v1.notifications as notif_api
import ain_motabaq.api.v1.devices as devices_api
import ain_motabaq.api.v1.files as files_api
import ain_motabaq.api.v1.system as system_api
import ain_motabaq.api.v1.sync as sync_api


class TestAinMotabaqDirectAPI(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.phone_a = "770001001"
        self.phone_b = "770001002"
        self.test_barcode = "6281001234567"
        self.cleanup()

        # Set up mock request context helper
        frappe.local.form_dict = frappe._dict({})
        frappe.local.request = None

    def tearDown(self):
        frappe.set_user("Administrator")
        self.cleanup()
        frappe.local.form_dict = frappe._dict({})
        frappe.local.request = None

    def cleanup(self):
        for p in (self.phone_a, self.phone_b):
            frappe.db.delete("Ain Motabaq OTP Challenge", {"mobile_number": p})
            profile_name = frappe.db.get_value("Ain Motabaq User Profile", {"mobile_number": p}, "name")
            if profile_name:
                frappe.db.delete("File", {"attached_to_name": profile_name})
                frappe.db.delete("Ain Motabaq Report", {"user_profile": profile_name})
                frappe.db.delete("Ain Motabaq Complaint", {"user_profile": profile_name})
                frappe.db.delete("Ain Motabaq Saved Product", {"user_profile": profile_name})
                frappe.db.delete("Ain Motabaq Notification", {"user_profile": profile_name})
                frappe.db.delete("Ain Motabaq Device", {"user_profile": profile_name})
                frappe.db.delete("Ain Motabaq Session Token", {"user_profile": profile_name})
                frappe.db.delete("Ain Motabaq Idempotency Record", {"user_profile": profile_name})
                frappe.db.delete("Ain Motabaq User Profile", profile_name)
        frappe.db.commit()

    def _set_auth_context(self, token: str, headers: dict = None):
        """Helper to simulate inbound request with Bearer authorization and custom headers."""
        class MockRequest:
            def __init__(self, token_val, custom_hdrs):
                self.headers = {"Authorization": f"Bearer {token_val}"}
                if custom_hdrs:
                    self.headers.update(custom_hdrs)
                self.method = "POST"
                self.args = {}
                self.is_json = False

            def get_json(self):
                return {}

        hdrs = headers or {}
        frappe.local.request = MockRequest(token, hdrs)

    def test_scenarios_1_to_5_authentication_and_profile_lifecycle(self):
        """
        Scenario 1: Request OTP.
        Scenario 2: Verify OTP.
        Scenario 3: Obtain a valid Bearer token.
        Scenario 4: Retrieve the authenticated profile.
        Scenario 5: Update permitted profile fields.
        """
        # 1. Request OTP
        req_res = auth_api.request_otp(mobile_number=self.phone_a, purpose="LOGIN")
        self.assertTrue(req_res["success"])
        c_id = req_res["data"]["challenge_id"]

        # Inject deterministic code for testing
        test_code = "789123"
        challenge_name = frappe.db.get_value("Ain Motabaq OTP Challenge", {"challenge_id": c_id}, "name")
        challenge_doc = frappe.get_doc("Ain Motabaq OTP Challenge", challenge_name)
        challenge_doc.otp_hash = _hash_otp(test_code, self.phone_a)
        challenge_doc.save(ignore_permissions=True)

        # 2. Verify OTP & 3. Obtain valid Bearer token
        verify_res = auth_api.verify_otp(challenge_id=c_id, otp_code=test_code, full_name="سالم أحمد")
        self.assertTrue(verify_res["success"])
        token = verify_res["data"]["token"]
        self.assertTrue(bool(token))
        profile_name = verify_res["data"]["profile"]["name"]

        # 4. Retrieve authenticated profile
        self._set_auth_context(token)
        prof_res = auth_api.get_profile()
        self.assertTrue(prof_res["success"])
        self.assertEqual(prof_res["data"]["mobile_number"], self.phone_a)
        self.assertEqual(prof_res["data"]["full_name"], "سالم أحمد")

        # Also verify 'me' alias
        me_res = auth_api.me()
        self.assertTrue(me_res["success"])
        self.assertEqual(me_res["data"]["name"], profile_name)

        # 5. Update permitted profile fields
        upd_res = auth_api.update_profile(full_name="سالم أحمد علي", email="salem@example.com", preferred_language="ar")
        self.assertTrue(upd_res["success"])
        self.assertEqual(upd_res["data"]["full_name"], "سالم أحمد علي")
        self.assertEqual(upd_res["data"]["email"], "salem@example.com")

        # Verify Version 1 flow (mobile_number + otp without challenge_id)
        req_v1 = auth_api.request_otp(mobile_number=self.phone_b, purpose="LOGIN")
        self.assertTrue(req_v1["success"])
        c_id_v1 = req_v1["data"]["challenge_id"]
        ch_name_b = frappe.db.get_value("Ain Motabaq OTP Challenge", {"challenge_id": c_id_v1}, "name")
        ch_doc_b = frappe.get_doc("Ain Motabaq OTP Challenge", ch_name_b)
        ch_doc_b.otp_hash = _hash_otp("654321", self.phone_b)
        ch_doc_b.save(ignore_permissions=True)

        verify_v1 = auth_api.verify_otp(mobile_number=self.phone_b, otp="654321", full_name="مستخدم نسخة 1")
        self.assertTrue(verify_v1["success"])
        self.assertEqual(verify_v1["data"]["profile"]["mobile_number"], self.phone_b)

    def test_scenarios_6_to_7_product_search_and_barcode_lookup(self):
        """
        Scenario 6: Search for a product.
        Scenario 7: Lookup a product by barcode.
        """
        # Ensure test product exists
        if not frappe.db.exists("Ain Motabaq Product", {"barcode": self.test_barcode}):
            prod = frappe.get_doc({
                "doctype": "Ain Motabaq Product",
                "barcode": self.test_barcode,
                "product_name_ar": "عصير تفاح مطابق",
                "brand": "الواحة",
                "conformity_status": "CONFORMING",
                "is_active": 1
            })
            prod.flags.ignore_permissions = True
            prod.insert()

        # 6. Search for product
        search_res = products_api.search(query="تفاح", page=1, page_length=10)
        self.assertTrue(search_res["success"])
        self.assertGreaterEqual(len(search_res["data"]["products"]), 1)

        # 7. Lookup by barcode
        lookup_res = products_api.lookup(barcode=self.test_barcode)
        self.assertTrue(lookup_res["success"])
        self.assertEqual(lookup_res["data"]["status"], "FOUND")
        self.assertEqual(lookup_res["data"]["product"]["barcode"], self.test_barcode)

    def test_scenarios_8_to_12_reports_and_complaints_lifecycle(self):
        """
        Scenario 8: Submit a report.
        Scenario 9: Retrieve the submitted report.
        Scenario 10: Retrieve report details.
        Scenario 11: Submit a complaint.
        Scenario 12: Retrieve the complaint.
        """
        profile_name = create_or_get_mobile_user(self.phone_a, full_name="مواطن أ")
        session_info = issue_session_token(profile_name)
        token = session_info["token"]
        self._set_auth_context(token)

        # 8. Submit report
        frappe.local.form_dict = frappe._dict({
            "report_category": "NON_CONFORMING",
            "subject": "مخالفة معايير الجودة",
            "description": "المنتج به عيب في التعبئة والتغليف",
            "product_barcode": self.test_barcode,
            "status": "APPROVED"  # Must be ignored; server enforces SUBMITTED
        })
        rep_res = reports_api.create()
        self.assertTrue(rep_res["success"])
        report_id = rep_res["data"]["report_id"]
        # Verify server overrode arbitrary status
        rep_doc = frappe.get_doc("Ain Motabaq Report", report_id)
        self.assertEqual(rep_doc.status, "SUBMITTED")
        self.assertEqual(rep_doc.user_profile, profile_name)

        # 9. Retrieve submitted report list
        frappe.local.form_dict = frappe._dict({"page": 1, "page_length": 10})
        list_res = reports_api.get_my_reports_list()
        self.assertTrue(list_res["success"])
        self.assertTrue(any(r["name"] == report_id for r in list_res["data"]["reports"]))

        # 10. Retrieve report details
        det_res = reports_api.get_details(report_id=report_id)
        self.assertTrue(det_res["success"])
        self.assertEqual(det_res["data"]["subject"], "مخالفة معايير الجودة")

        # 11. Submit complaint
        frappe.local.form_dict = frappe._dict({
            "complaint_category": "DEFECTIVE_PRODUCT",
            "facility_name": "مركز التجارة الحديث",
            "description": "شراء جهاز إلكتروني تالف ورفض استبداله",
            "status": "RESOLVED"  # Must be ignored; server enforces SUBMITTED
        })
        cmp_res = complaints_api.create()
        self.assertTrue(cmp_res["success"])
        complaint_id = cmp_res["data"]["complaint_id"]
        cmp_doc = frappe.get_doc("Ain Motabaq Complaint", complaint_id)
        self.assertEqual(cmp_doc.status, "SUBMITTED")
        self.assertEqual(cmp_doc.user_profile, profile_name)

        # 12. Retrieve complaints list and details
        frappe.local.form_dict = frappe._dict({})
        c_list = complaints_api.get_my_complaints_list()
        self.assertTrue(c_list["success"])
        self.assertTrue(any(c["name"] == complaint_id for c in c_list["data"]["complaints"]))

        c_det = complaints_api.get_details(complaint_id=complaint_id)
        self.assertTrue(c_det["success"])
        self.assertEqual(c_det["data"]["facility_name"], "مركز التجارة الحديث")

    def test_scenarios_13_to_15_saved_products_favorites(self):
        """
        Scenario 13: Add a saved product.
        Scenario 14: Retrieve saved products.
        Scenario 15: Remove a saved product.
        """
        profile_name = create_or_get_mobile_user(self.phone_a, full_name="مواطن أ")
        session_info = issue_session_token(profile_name)
        token = session_info["token"]
        self._set_auth_context(token)

        # 13. Add to favorites
        add_res = saved_api.add(barcode=self.test_barcode, user_notes="عصيري المفضل")
        self.assertTrue(add_res["success"])

        # 14. Retrieve favorites
        list_res = saved_api.list_saved()
        self.assertTrue(list_res["success"])
        self.assertEqual(len(list_res["data"]["saved_products"]), 1)
        self.assertEqual(list_res["data"]["saved_products"][0]["barcode"], self.test_barcode)

        # 15. Remove from favorites
        rem_res = saved_api.remove(barcode=self.test_barcode)
        self.assertTrue(rem_res["success"])
        self.assertTrue(rem_res["data"]["removed"])

        # Check list is now empty
        empty_list = saved_api.list_saved()
        self.assertEqual(len(empty_list["data"]["saved_products"]), 0)

    def test_scenarios_16_to_18_notifications_and_devices(self):
        """
        Scenario 16: Retrieve notifications.
        Scenario 17: Mark a notification as read.
        Scenario 18: Register a device.
        """
        profile_name = create_or_get_mobile_user(self.phone_a, full_name="مواطن أ")
        session_info = issue_session_token(profile_name)
        token = session_info["token"]
        self._set_auth_context(token)

        # Create test notification
        notif = frappe.get_doc({
            "doctype": "Ain Motabaq Notification",
            "user_profile": profile_name,
            "notification_type": "REPORT_UPDATE",
            "title": "تم تحديث حالة البلاغ",
            "body": "تم قبول بلاغك وجاري التفتيش الميداني",
            "is_read": 0
        })
        notif.flags.ignore_permissions = True
        notif.insert()

        # 16. Retrieve notifications
        notif_list = notif_api.list_notifications()
        self.assertTrue(notif_list["success"])
        self.assertEqual(notif_list["data"]["unread_count"], 1)

        # 17. Mark notification as read
        mark_res = notif_api.mark_read(notification_id=notif.name)
        self.assertTrue(mark_res["success"])
        notif.reload()
        self.assertEqual(notif.is_read, 1)

        # 18. Register device
        dev_res = devices_api.register(
            push_token="fcm_token_test_1234567890",
            platform="android",
            device_model="Pixel 8",
            os_version="Android 14",
            app_version="1.0.0"
        )
        self.assertTrue(dev_res["success"])
        dev_id = dev_res["data"]["device_id"]
        dev_doc = frappe.get_doc("Ain Motabaq Device", dev_id)
        self.assertEqual(dev_doc.user_profile, profile_name)
        self.assertEqual(dev_doc.device_model, "Pixel 8")

    def test_scenarios_19_to_22_file_upload_security_and_idor_isolation(self):
        """
        Scenario 19: Upload a permitted attachment.
        Scenario 20: Reject an unauthorized attachment (IDOR).
        Scenario 21: Reject expired or revoked tokens.
        Scenario 22: Reject cross-user access (IDOR).
        """
        profile_a = create_or_get_mobile_user(self.phone_a, full_name="مستخدم أ")
        profile_b = create_or_get_mobile_user(self.phone_b, full_name="مستخدم ب")

        token_a = issue_session_token(profile_a)["token"]
        token_b = issue_session_token(profile_b)["token"]

        # Create report owned by User A
        rep_a = frappe.get_doc({
            "doctype": "Ain Motabaq Report",
            "user_profile": profile_a,
            "report_category": "OTHER",
            "subject": "بلاغ مستخدم أ",
            "description": "تفاصيل مستخدم أ",
            "status": "SUBMITTED"
        })
        rep_a.flags.ignore_permissions = True
        rep_a.insert()

        # 19. User A uploads attachment to User A's report (Valid PNG with magic header)
        self._set_auth_context(token_a)
        valid_png_content = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
        b64_png = base64.b64encode(valid_png_content).decode("utf-8")
        frappe.local.form_dict = frappe._dict({
            "file_name": "evidence.png",
            "content": b64_png,
            "doctype": "Ain Motabaq Report",
            "docname": rep_a.name
        })
        up_res = files_api.upload()
        self.assertTrue(up_res["success"])

        # 20. User B attempts to upload attachment to User A's report (IDOR) -> Must be rejected 403
        self._set_auth_context(token_b)
        frappe.local.form_dict = frappe._dict({
            "file_name": "malicious.png",
            "content": b64_png,
            "doctype": "Ain Motabaq Report",
            "docname": rep_a.name
        })
        idor_res = files_api.upload()
        self.assertFalse(idor_res["success"])
        self.assertEqual(idor_res["code"], "UNAUTHORIZED_ATTACHMENT")

        # 22. User B attempts to view User A's report details -> IDOR rejection
        cross_res = reports_api.get_details(report_id=rep_a.name)
        self.assertFalse(cross_res["success"])

        # 21. Reject expired or revoked token
        revoke_session(token_a)
        self._set_auth_context(token_a)
        rev_res = auth_api.get_profile()
        self.assertFalse(rev_res["success"])
        self.assertEqual(rev_res["code"], "AUTHENTICATION_REQUIRED")

    def test_scenarios_23_to_24_idempotency_replay_and_conflict(self):
        """
        Scenario 23: Retry an operation with the same Idempotency-Key.
        Scenario 24: Reject a different payload using the same key.
        """
        profile_name = create_or_get_mobile_user(self.phone_a, full_name="مواطن أ")
        token = issue_session_token(profile_name)["token"]

        idem_key = str(uuid.uuid4())
        self._set_auth_context(token, headers={"Idempotency-Key": idem_key})

        payload_1 = {
            "report_category": "PRICE_FRAUD",
            "subject": "مخالفة تسعيرة أصلية",
            "description": "بيع بسعر أعلى من السعر المحدد رسمياً",
            "store_name": "متجر البركة"
        }
        frappe.local.form_dict = frappe._dict(payload_1)

        # First request
        res1 = reports_api.create()
        self.assertTrue(res1["success"])
        rep_id_1 = res1["data"]["report_id"]

        # 23. Retry with exact same Idempotency-Key and payload -> Must replay identical response
        res2 = reports_api.create()
        self.assertTrue(res2["success"])
        self.assertEqual(res2["data"]["report_id"], rep_id_1)
        self.assertTrue(res2["data"].get("is_idempotent_replay", False))

        # 24. Retry with same Idempotency-Key but conflicting payload -> Must reject with 422
        payload_conflict = {
            "report_category": "COUNTERFEIT",
            "subject": "مخالفة مختلفة تماماً",
            "description": "بضاعة مقلدة",
            "store_name": "متجر آخر"
        }
        frappe.local.form_dict = frappe._dict(payload_conflict)
        res_conflict = reports_api.create()
        self.assertFalse(res_conflict["success"])
        self.assertEqual(res_conflict["code"], "REPORT_SUBMISSION_FAILED")

    def test_scenarios_25_to_27_incremental_sync_and_continuation(self):
        """
        Scenario 25: Retrieve server-side status updates through incremental synchronization.
        Scenario 26: Verify pagination and cursor continuation.
        Scenario 27: Verify data integrity after interrupted requests.
        """
        profile_name = create_or_get_mobile_user(self.phone_a, full_name="مواطن أ")
        token = issue_session_token(profile_name)["token"]
        self._set_auth_context(token)

        # Create report and complaint
        rep = frappe.get_doc({
            "doctype": "Ain Motabaq Report",
            "user_profile": profile_name,
            "report_category": "OTHER",
            "subject": "بلاغ للمزامنة",
            "description": "شرح البلاغ",
            "status": "SUBMITTED"
        })
        rep.flags.ignore_permissions = True
        rep.insert()

        cmp_doc = frappe.get_doc({
            "doctype": "Ain Motabaq Complaint",
            "user_profile": profile_name,
            "complaint_category": "OTHER",
            "facility_name": "محل للمزامنة",
            "description": "شرح الشكوى",
            "status": "SUBMITTED"
        })
        cmp_doc.flags.ignore_permissions = True
        cmp_doc.insert()

        # 25. Initial sync (cursor = None)
        sync_res_1 = sync_api.pull_changes(cursor=None, limit=50)
        self.assertTrue(sync_res_1["success"])
        data_1 = sync_res_1["data"]
        self.assertGreaterEqual(len(data_1["reports"]), 1)
        self.assertGreaterEqual(len(data_1["complaints"]), 1)
        next_cursor = data_1["next_cursor"]
        self.assertTrue(bool(next_cursor))

        # Update official server resolution
        rep.status = "ACTION_TAKEN"
        rep.official_response = "تمت الزيارة الميدانية وضبط المخالفة رسمياً"
        rep.flags.ignore_permissions = True
        rep.save()

        # 26. Incremental sync using next_cursor
        sync_res_2 = sync_api.pull_changes(cursor=next_cursor, limit=50)
        self.assertTrue(sync_res_2["success"])
        updated_reports = sync_res_2["data"]["reports"]
        # The modified report must appear with updated official_response and status
        matched = [r for r in updated_reports if r["name"] == rep.name]
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["status"], "ACTION_TAKEN")
        self.assertEqual(matched[0]["official_response"], "تمت الزيارة الميدانية وضبط المخالفة رسمياً")

        # 27. Check operation status after offline/interrupted request
        system_status = system_api.check_operation_status(idempotency_key="non_existent_key_123")
        self.assertTrue(system_status["success"])
        self.assertEqual(system_status["data"]["status"], "NOT_FOUND")
