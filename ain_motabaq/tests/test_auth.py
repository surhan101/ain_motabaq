import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_to_date, now_datetime
from ain_motabaq.services.otp_service import request_otp, verify_otp, _hash_otp
from ain_motabaq.services.auth_service import (
    create_or_get_mobile_user, issue_session_token, revoke_session,
    _hash_token, request_account_deletion
)

class TestAinMotabaqAuth(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.test_phone = "770000001"
        self.cleanup()

    def tearDown(self):
        self.cleanup()

    def cleanup(self):
        frappe.db.delete("Ain Motabaq OTP Challenge", {"mobile_number": self.test_phone})
        frappe.db.delete("Ain Motabaq User Profile", {"mobile_number": self.test_phone})
        # Delete session tokens
        tokens = frappe.get_all("Ain Motabaq Session Token", filters={"user": f"mob_{self.test_phone}@ainmotabaq.ysmo.local"}, pluck="name")
        for t in tokens:
            frappe.db.delete("Ain Motabaq Session Token", t)
        frappe.db.commit()

    def test_request_and_verify_otp_success(self):
        """Test standard OTP generation, single-use verification, and session token issuance."""
        otp_req = request_otp(self.test_phone, purpose="LOGIN")
        self.assertIn("challenge_id", otp_req)
        c_id = otp_req["challenge_id"]

        # Simulate user entering correct OTP by reading test challenge
        challenge_doc = frappe.get_doc("Ain Motabaq OTP Challenge", {"challenge_id": c_id})
        self.assertEqual(challenge_doc.is_consumed, 0)
        self.assertEqual(challenge_doc.attempts_count, 0)

        # Inject known code for deterministic verification test
        test_code = "654321"
        challenge_doc.otp_hash = _hash_otp(test_code, self.test_phone)
        challenge_doc.save(ignore_permissions=True)

        # Verify OTP
        res = verify_otp(c_id, test_code)
        self.assertTrue(res["success"])
        self.assertEqual(res["mobile_number"], self.test_phone)

        # Check challenge is now consumed (single-use)
        challenge_doc.reload()
        self.assertEqual(challenge_doc.is_consumed, 1)

        # Verify that trying to reuse the same OTP fails
        with self.assertRaises(frappe.exceptions.ValidationError):
            verify_otp(c_id, test_code)

    def test_invalid_otp_attempts_limit(self):
        """Test that 3 invalid attempts lock out the OTP challenge."""
        otp_req = request_otp(self.test_phone, purpose="LOGIN")
        c_id = otp_req["challenge_id"]

        # Attempt with wrong code 3 times
        for i in range(3):
            with self.assertRaises(frappe.exceptions.ValidationError):
                verify_otp(c_id, "000000")

        # 4th attempt must be rejected because max attempts reached
        with self.assertRaises(frappe.exceptions.ValidationError):
            verify_otp(c_id, "000000")

    def test_otp_rate_limiting_cooldown(self):
        """Test cooldown restriction of 60s between OTP requests."""
        request_otp(self.test_phone, purpose="LOGIN")
        # Immediate second request must trigger cooldown ValidationError
        with self.assertRaises(frappe.exceptions.ValidationError):
            request_otp(self.test_phone, purpose="LOGIN")

    def test_user_creation_and_session_lifecycle(self):
        """Test restricted user creation, session token issuance, and revocation."""
        profile_name = create_or_get_mobile_user(self.test_phone, full_name="مستخدم تجريبي")
        profile = frappe.get_doc("Ain Motabaq User Profile", profile_name)
        
        # Verify desk_access is strictly 0 for mobile role
        self.assertIn("Ain Motabaq Mobile User", frappe.get_roles(profile.user))
        role_desk_access = frappe.db.get_value("Role", "Ain Motabaq Mobile User", "desk_access")
        self.assertEqual(role_desk_access, 0)

        # Issue session token
        session_info = issue_session_token(profile_name)
        raw_token = session_info["token"]
        token_hash = _hash_token(raw_token)

        token_doc = frappe.get_doc("Ain Motabaq Session Token", {"token_hash": token_hash})
        self.assertTrue(token_doc.is_valid())

        # Revoke session
        self.assertTrue(revoke_session(raw_token))
        token_doc.reload()
        self.assertFalse(token_doc.is_valid())
        self.assertEqual(token_doc.is_revoked, 1)

    def test_expired_otp_rejected(self):
        """Test that an expired OTP challenge is strictly rejected."""
        otp_req = request_otp(self.test_phone, purpose="LOGIN")
        c_id = otp_req["challenge_id"]
        challenge_doc = frappe.get_doc("Ain Motabaq OTP Challenge", {"challenge_id": c_id})
        challenge_doc.expires_at = add_to_date(now_datetime(), minutes=-10)
        challenge_doc.save(ignore_permissions=True)
        with self.assertRaises(frappe.exceptions.ValidationError):
            verify_otp(c_id, "123456")

    def test_get_profile_and_me_alias(self):
        """Test retrieving profile via auth.get_profile and auth.me alias."""
        profile_name = create_or_get_mobile_user(self.test_phone, full_name="User Profile Test")
        session_info = issue_session_token(profile_name)
        raw_token = session_info["token"]
        frappe.local.request = frappe._dict({"headers": {"Authorization": f"Bearer {raw_token}"}})

        from ain_motabaq.api.v1.auth import get_profile, me
        res1 = get_profile()
        self.assertTrue(res1.get("success"))
        self.assertEqual(res1.get("code"), "OK")
        self.assertIn("message", res1)
        self.assertIn("data", res1)

        # Verify exact shape: profile fields are direct keys under data (Contract A), NOT under data.profile
        self.assertNotIn("profile", res1["data"], "data should not contain nested 'profile' object")
        expected_keys = {"name", "mobile_number", "full_name", "email", "status", "phone_verified", "preferred_language", "last_active_at"}
        self.assertTrue(expected_keys.issubset(set(res1["data"].keys())))
        self.assertEqual(res1["data"]["mobile_number"], self.test_phone)
        self.assertEqual(res1["data"]["name"], profile_name)

        res2 = me()
        self.assertTrue(res2.get("success"))
        self.assertEqual(res2["data"]["name"], profile_name)
        self.assertEqual(res2["data"]["mobile_number"], self.test_phone)

