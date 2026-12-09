# -*- coding: utf-8 -*-
import uuid
import frappe
from frappe.tests.utils import FrappeTestCase
from ain_motabaq.services.auth_service import create_or_get_mobile_user
from ain_motabaq.services.idempotency_service import (
    execute_idempotent_operation,
    IdempotencyPayloadMismatchError,
    IdempotencyConflictError
)
from ain_motabaq.services.report_service import create_report
from ain_motabaq.services.complaint_service import create_complaint


class TestAinMotabaqIdempotency(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.phone1 = "771112233"
        self.phone2 = "772223344"
        self.profile1 = create_or_get_mobile_user(self.phone1, full_name="User One")
        self.profile2 = create_or_get_mobile_user(self.phone2, full_name="User Two")
        self.keys_to_clean = []

    def tearDown(self):
        for k in self.keys_to_clean:
            frappe.db.delete("Ain Motabaq Idempotency Record", {"idempotency_key": k})
        for r in frappe.get_all("Ain Motabaq Report", filters={"user_profile": ["in", [self.profile1, self.profile2]]}, pluck="name"):
            frappe.delete_doc("Ain Motabaq Report", r, ignore_permissions=True, force=True)
        for c in frappe.get_all("Ain Motabaq Complaint", filters={"user_profile": ["in", [self.profile1, self.profile2]]}, pluck="name"):
            frappe.delete_doc("Ain Motabaq Complaint", c, ignore_permissions=True, force=True)
        for f in frappe.get_all("File", filters={"attached_to_name": ["in", [self.profile1, self.profile2]]}, pluck="name"):
            frappe.delete_doc("File", f, ignore_permissions=True, force=True)
        if frappe.db.exists("Ain Motabaq User Profile", self.profile1):
            frappe.delete_doc("Ain Motabaq User Profile", self.profile1, ignore_permissions=True, force=True)
        if frappe.db.exists("Ain Motabaq User Profile", self.profile2):
            frappe.delete_doc("Ain Motabaq User Profile", self.profile2, ignore_permissions=True, force=True)
        frappe.db.commit()

    def test_idempotent_report_replay(self):
        """Replaying identical report request with same key returns authoritative original record."""
        key = str(uuid.uuid4())
        self.keys_to_clean.append(key)
        frappe.local.request = frappe._dict({"headers": {"Idempotency-Key": key}})

        payload = {
            "report_category": "EXPIRED_PRODUCT",
            "subject": "Expired milk in fridge",
            "description": "Milk expired yesterday",
            "product_barcode": "6281001234567"
        }

        # First execution
        res1 = execute_idempotent_operation(
            endpoint="reports.create",
            user_profile=self.profile1,
            payload=payload,
            operation_fn=lambda: create_report(self.profile1, payload)
        )
        self.assertTrue(res1.get("success"))
        report_id_1 = res1.get("report_id")
        self.assertTrue(report_id_1.startswith("REP-"))

        # Replay execution
        res2 = execute_idempotent_operation(
            endpoint="reports.create",
            user_profile=self.profile1,
            payload=payload,
            operation_fn=lambda: create_report(self.profile1, payload)
        )
        self.assertTrue(res2.get("is_idempotent_replay"))
        self.assertEqual(res2.get("report_id"), report_id_1)

        # Verify only 1 record exists in DB
        total_reports = frappe.db.count("Ain Motabaq Report", {"user_profile": self.profile1})
        self.assertEqual(total_reports, 1)

    def test_idempotent_complaint_replay(self):
        """Replaying identical complaint request with same key returns authoritative original record."""
        key = str(uuid.uuid4())
        self.keys_to_clean.append(key)
        frappe.local.request = frappe._dict({"headers": {"Idempotency-Key": key}})

        payload = {
            "complaint_type": "OVERCHARGING",
            "subject": "Overcharging on canned soda",
            "description": "Charged 5 SAR instead of 3 SAR",
            "establishment_name": "Corner Shop"
        }

        # First execution
        res1 = execute_idempotent_operation(
            endpoint="complaints.create",
            user_profile=self.profile1,
            payload=payload,
            operation_fn=lambda: create_complaint(self.profile1, payload)
        )
        self.assertTrue(res1.get("success"))
        complaint_id_1 = res1.get("complaint_id")
        self.assertTrue(complaint_id_1.startswith("CMP-"))

        # Replay execution
        res2 = execute_idempotent_operation(
            endpoint="complaints.create",
            user_profile=self.profile1,
            payload=payload,
            operation_fn=lambda: create_complaint(self.profile1, payload)
        )
        self.assertTrue(res2.get("is_idempotent_replay"))
        self.assertEqual(res2.get("complaint_id"), complaint_id_1)

        # Verify only 1 record exists in DB
        total_complaints = frappe.db.count("Ain Motabaq Complaint", {"user_profile": self.profile1})
        self.assertEqual(total_complaints, 1)

    def test_idempotency_payload_mismatch_rejected(self):
        """Reusing same Idempotency-Key with different payload is rejected with 422."""
        key = str(uuid.uuid4())
        self.keys_to_clean.append(key)
        frappe.local.request = frappe._dict({"headers": {"Idempotency-Key": key}})

        payload1 = {
            "report_category": "EXPIRED_PRODUCT",
            "subject": "Expired bread",
            "description": "Bread is molding"
        }
        res1 = execute_idempotent_operation(
            endpoint="reports.create",
            user_profile=self.profile1,
            payload=payload1,
            operation_fn=lambda: create_report(self.profile1, payload1)
        )
        self.assertTrue(res1.get("success"))

        payload2 = {
            "report_category": "COUNTERFEIT",
            "subject": "Completely different subject",
            "description": "Fake shoes"
        }
        with self.assertRaises(IdempotencyPayloadMismatchError):
            execute_idempotent_operation(
                endpoint="reports.create",
                user_profile=self.profile1,
                payload=payload2,
                operation_fn=lambda: create_report(self.profile1, payload2)
            )

    def test_idempotency_cross_user_isolation(self):
        """User B cannot access or reuse User A's Idempotency-Key."""
        key = str(uuid.uuid4())
        self.keys_to_clean.append(key)
        frappe.local.request = frappe._dict({"headers": {"Idempotency-Key": key}})

        payload = {
            "report_category": "EXPIRED_PRODUCT",
            "subject": "Expired cheese",
            "description": "Moldy cheese"
        }
        execute_idempotent_operation(
            endpoint="reports.create",
            user_profile=self.profile1,
            payload=payload,
            operation_fn=lambda: create_report(self.profile1, payload)
        )

        # User 2 tries to use the same key
        with self.assertRaises(frappe.PermissionError):
            execute_idempotent_operation(
                endpoint="reports.create",
                user_profile=self.profile2,
                payload=payload,
                operation_fn=lambda: create_report(self.profile2, payload)
            )

    def test_backwards_compatible_without_header(self):
        """When client sends no Idempotency-Key, operation executes normally."""
        frappe.local.request = frappe._dict({"headers": {}})
        payload = {
            "report_category": "OTHER",
            "subject": "Normal report without idempotency header",
            "description": "Standard flow"
        }
        res = execute_idempotent_operation(
            endpoint="reports.create",
            user_profile=self.profile1,
            payload=payload,
            operation_fn=lambda: create_report(self.profile1, payload)
        )
        self.assertTrue(res.get("success"))

    def test_idempotent_file_upload_replay(self):
        """Replaying identical file upload with same key returns original file URL without duplicating File doc."""
        import base64
        from ain_motabaq.services.auth_service import issue_session_token
        from ain_motabaq.api.v1.files import upload
        from werkzeug.test import EnvironBuilder
        from werkzeug.wrappers import Request

        sess = issue_session_token(self.profile1)
        key = str(uuid.uuid4())
        self.keys_to_clean.append(key)

        file_bytes = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj 3 0 obj<</Type/Page/MediaBox[0 0 3 3]>>endobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000052 00000 n \n0000000101 00000 n \ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n149\n%%EOF\n"
        b64_str = base64.b64encode(file_bytes).decode("utf-8")

        # 1. First upload
        builder = EnvironBuilder(
            path="/api/method/ain_motabaq.api.v1.files.upload",
            method="POST",
            headers={
                "Authorization": f"Bearer {sess['token']}",
                "Idempotency-Key": key
            },
            data={"file_name": "test_evidence.pdf", "content": b64_str}
        )
        frappe.local.request = Request(builder.get_environ())
        frappe.local.form_dict = frappe._dict({"file_name": "test_evidence.pdf", "content": b64_str})

        res1 = upload()
        self.assertTrue(res1.get("success"), f"Upload 1 failed: {res1}")
        self.assertEqual(res1.get("code"), "FILE_UPLOADED")
        file_url_1 = res1["data"]["file_url"]
        self.assertFalse(res1["data"].get("is_idempotent_replay", False))

        # 2. Replay upload with same key and same content
        builder2 = EnvironBuilder(
            path="/api/method/ain_motabaq.api.v1.files.upload",
            method="POST",
            headers={
                "Authorization": f"Bearer {sess['token']}",
                "Idempotency-Key": key
            },
            data={"file_name": "test_evidence.pdf", "content": b64_str}
        )
        frappe.local.request = Request(builder2.get_environ())
        frappe.local.form_dict = frappe._dict({"file_name": "test_evidence.pdf", "content": b64_str})

        res2 = upload()
        self.assertTrue(res2.get("success"), f"Upload 2 failed: {res2}")
        self.assertEqual(res2["data"]["file_url"], file_url_1)
        self.assertTrue(res2["data"].get("is_idempotent_replay"))

        # Verify no duplicate File document was created in MariaDB
        files_count = frappe.db.count("File", {"file_url": file_url_1})
        self.assertEqual(files_count, 1)

    def test_idempotent_file_upload_payload_mismatch(self):
        """Reusing same Idempotency-Key with different file content is rejected with 422."""
        import base64
        from ain_motabaq.services.auth_service import issue_session_token
        from ain_motabaq.api.v1.files import upload
        from werkzeug.test import EnvironBuilder
        from werkzeug.wrappers import Request

        sess = issue_session_token(self.profile1)
        key = str(uuid.uuid4())
        self.keys_to_clean.append(key)

        file_bytes1 = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj 3 0 obj<</Type/Page/MediaBox[0 0 3 3]>>endobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000052 00000 n \n0000000101 00000 n \ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n149\n%%EOF\n"
        file_bytes2 = b"%PDF-1.4\n% Different Content\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj 3 0 obj<</Type/Page/MediaBox[0 0 3 3]>>endobj\nxref\n0 4\n0000000000 65535 f \n0000000030 00000 n \n0000000073 00000 n \n0000000122 00000 n \ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n170\n%%EOF\n"

        # First upload
        builder1 = EnvironBuilder(
            path="/api/method/ain_motabaq.api.v1.files.upload",
            method="POST",
            headers={
                "Authorization": f"Bearer {sess['token']}",
                "Idempotency-Key": key
            },
            data={"file_name": "file_a.pdf", "content": base64.b64encode(file_bytes1).decode("utf-8")}
        )
        frappe.local.request = Request(builder1.get_environ())
        frappe.local.form_dict = frappe._dict({"file_name": "file_a.pdf", "content": base64.b64encode(file_bytes1).decode("utf-8")})
        res1 = upload()
        self.assertTrue(res1.get("success"), f"First upload failed: {res1}")

        # Second upload with different content
        builder2 = EnvironBuilder(
            path="/api/method/ain_motabaq.api.v1.files.upload",
            method="POST",
            headers={
                "Authorization": f"Bearer {sess['token']}",
                "Idempotency-Key": key
            },
            data={"file_name": "file_a.pdf", "content": base64.b64encode(file_bytes2).decode("utf-8")}
        )
        frappe.local.request = Request(builder2.get_environ())
        frappe.local.form_dict = frappe._dict({"file_name": "file_a.pdf", "content": base64.b64encode(file_bytes2).decode("utf-8")})
        res2 = upload()
        self.assertFalse(res2.get("success"))
        self.assertEqual(res2.get("code"), "UPLOAD_FAILED")
        self.assertEqual(frappe.response.get("http_status_code"), 422)

    def test_offline_reconciliation_check_operation_status(self):
        """Verifies that an offline client can reconcile operation status before retrying."""
        from ain_motabaq.services.auth_service import issue_session_token
        from ain_motabaq.api.v1.system import check_operation_status
        from werkzeug.test import EnvironBuilder
        from werkzeug.wrappers import Request

        sess1 = issue_session_token(self.profile1)
        sess2 = issue_session_token(self.profile2)
        key = str(uuid.uuid4())
        self.keys_to_clean.append(key)

        # 1. Execute an operation with this key
        frappe.local.request = frappe._dict({"headers": {"Idempotency-Key": key}})
        payload = {"report_category": "OTHER", "subject": "Reconciliation Test Subject", "description": "Test Desc"}
        res = execute_idempotent_operation(
            endpoint="reports.create",
            user_profile=self.profile1,
            payload=payload,
            operation_fn=lambda: create_report(self.profile1, payload)
        )
        report_id = res["report_id"]

        # 2. Check operation status as User 1
        builder = EnvironBuilder(
            path="/api/method/ain_motabaq.api.v1.system.check_operation_status",
            method="GET",
            headers={"Authorization": f"Bearer {sess1['token']}"},
            query_string={"idempotency_key": key}
        )
        frappe.local.request = Request(builder.get_environ())
        frappe.local.form_dict = frappe._dict({"idempotency_key": key})
        status_res = check_operation_status(idempotency_key=key)

        self.assertTrue(status_res.get("success"))
        self.assertEqual(status_res["data"]["status"], "COMPLETED")
        self.assertEqual(status_res["data"]["document_id"], report_id)

        # 3. Check non-existent key
        builder_nf = EnvironBuilder(
            path="/api/method/ain_motabaq.api.v1.system.check_operation_status",
            method="GET",
            headers={"Authorization": f"Bearer {sess1['token']}"},
            query_string={"idempotency_key": "NON_EXISTENT_KEY"}
        )
        frappe.local.request = Request(builder_nf.get_environ())
        frappe.local.form_dict = frappe._dict({"idempotency_key": "NON_EXISTENT_KEY"})
        status_nf = check_operation_status(idempotency_key="NON_EXISTENT_KEY")
        self.assertTrue(status_nf.get("success"))
        self.assertEqual(status_nf["data"]["status"], "NOT_FOUND")

        # 4. User 2 checks User 1's key -> rejected 403
        builder_u2 = EnvironBuilder(
            path="/api/method/ain_motabaq.api.v1.system.check_operation_status",
            method="GET",
            headers={"Authorization": f"Bearer {sess2['token']}"},
            query_string={"idempotency_key": key}
        )
        frappe.local.request = Request(builder_u2.get_environ())
        frappe.local.form_dict = frappe._dict({"idempotency_key": key})
        status_u2 = check_operation_status(idempotency_key=key)
        self.assertFalse(status_u2.get("success"))
        self.assertEqual(status_u2.get("code"), "FORBIDDEN")
