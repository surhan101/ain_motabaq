import sys
import json
import uuid
import requests
import frappe

def run_e2e_tests():
    frappe.init(site="ysmo", sites_path="/home/frappe/frappe-bench/sites")
    frappe.connect()

    # Get client credentials
    client_doc = frappe.get_doc("API Client", "ain_motabaq_mobile_v1")
    client_key = client_doc.client_key
    client_secret = client_doc.get_password("client_secret")

    base_url = "http://127.0.0.1:8000/api/method/integration_hub.api.v1.proxy.forward"
    headers_base = {
        "Host": "ysmo",
        "X-API-CLIENT": client_key,
        "X-API-SECRET": client_secret,
        "Content-Type": "application/json"
    }

    test_results = []

    def get_data(res):
        try:
            body = res.json()
            if "message" in body:
                inner = body["message"]
                if isinstance(inner, dict) and "data" in inner:
                    return inner["data"]
                if isinstance(inner, dict) and "message" in inner and isinstance(inner["message"], dict) and "data" in inner["message"]:
                    return inner["message"]["data"]
            if "data" in body:
                return body["data"]
            return body
        except Exception:
            return {}

    def record_result(name, passed, detail=""):
        status = "PASS" if passed else "FAIL"
        test_results.append({"name": name, "status": status, "detail": detail})
        print(f"[{status}] {name}: {detail}")

    # =========================================================================
    # Test 1: System Health (Unauthenticated guest access)
    # =========================================================================
    try:
        res = requests.get(f"{base_url}?route_key=motabaq-system-health", headers={"Host": "ysmo"})
        data = get_data(res)
        passed = (res.status_code == 200 and data.get("status") == "healthy")
        record_result("1. System Health Unauthenticated", passed, f"HTTP {res.status_code}, Status: {data.get('status')}")
    except Exception as e:
        record_result("1. System Health Unauthenticated", False, str(e))

    # =========================================================================
    # Test 2: Request OTP via Gateway
    # =========================================================================
    test_phone_a = "771122334"
    challenge_id_a = None
    try:
        frappe.db.delete("Ain Motabaq OTP Challenge", {"mobile_number": test_phone_a})
        frappe.db.commit()

        payload = {"mobile_number": test_phone_a, "purpose": "LOGIN"}
        res = requests.post(f"{base_url}?route_key=motabaq-auth-request-otp", headers=headers_base, json=payload)
        data = get_data(res)
        challenge_id_a = data.get("challenge_id")
        passed = (res.status_code == 200 and challenge_id_a is not None)
        record_result("2. Request OTP via Gateway", passed, f"Challenge ID: {challenge_id_a}")
    except Exception as e:
        record_result("2. Request OTP via Gateway", False, str(e))

    # =========================================================================
    # Test 3: Verify OTP via Gateway
    # =========================================================================
    user_token_a = None
    user_profile_a = None
    try:
        from ain_motabaq.services.otp_service import _hash_otp
        ch_doc = frappe.get_doc("Ain Motabaq OTP Challenge", {"challenge_id": challenge_id_a})
        known_otp = "889900"
        ch_doc.otp_hash = _hash_otp(known_otp, test_phone_a)
        ch_doc.save(ignore_permissions=True)
        frappe.db.commit()

        payload = {
            "challenge_id": challenge_id_a,
            "otp_code": known_otp,
            "full_name": "مستخدم تجريبي أ"
        }
        res = requests.post(f"{base_url}?route_key=motabaq-auth-verify-otp", headers=headers_base, json=payload)
        data = get_data(res)
        user_token_a = data.get("token")
        user_profile_a = data.get("profile", {}).get("name")
        passed = (res.status_code == 200 and user_token_a is not None and user_profile_a is not None)
        record_result("3. Verify OTP & Issue Token", passed, f"Profile: {user_profile_a}")
    except Exception as e:
        record_result("3. Verify OTP & Issue Token", False, str(e))

    # =========================================================================
    # Test 4: Get Profile with Bearer Token passed through Gateway
    # =========================================================================
    headers_auth_a = dict(headers_base)
    headers_auth_a["Authorization"] = f"Bearer {user_token_a}"
    try:
        res = requests.get(f"{base_url}?route_key=motabaq-auth-me", headers=headers_auth_a)
        data = get_data(res)
        passed = (res.status_code == 200 and data.get("mobile_number") == test_phone_a)
        record_result("4. Get Profile (Authorized Bearer Pass-through)", passed, f"HTTP {res.status_code}, Mobile: {data.get('mobile_number')}")
    except Exception as e:
        record_result("4. Get Profile (Authorized Bearer Pass-through)", False, str(e))

    # =========================================================================
    # Test 5: Get Profile WITHOUT Bearer Token (Must be rejected 401)
    # =========================================================================
    try:
        res = requests.get(f"{base_url}?route_key=motabaq-auth-me", headers=headers_base)
        passed = (res.status_code in (400, 401))
        record_result("5. Reject Unauthenticated Profile Request", passed, f"HTTP {res.status_code}")
    except Exception as e:
        record_result("5. Reject Unauthenticated Profile Request", False, str(e))

    # =========================================================================
    # Test 6: Product Lookup via Gateway
    # =========================================================================
    sample_barcode = "6281001234567"
    try:
        if not frappe.db.exists("Ain Motabaq Product", {"barcode": sample_barcode}):
            prod = frappe.get_doc({
                "doctype": "Ain Motabaq Product",
                "barcode": sample_barcode,
                "product_name_ar": "عصير تفاح طبيعي مطابق",
                "product_name_en": "Natural Apple Juice",
                "brand": "الواحة",
                "conformity_status": "CONFORMING",
                "is_active": 1
            })
            prod.insert(ignore_permissions=True)
            frappe.db.commit()

        res = requests.get(f"{base_url}?route_key=motabaq-product-lookup&barcode={sample_barcode}", headers=headers_base)
        data = get_data(res)
        prod_data = data.get("product", {})
        passed = (res.status_code == 200 and prod_data.get("barcode") == sample_barcode and prod_data.get("conformity_status") == "CONFORMING")
        record_result("6. Product Lookup (Official Conformity)", passed, f"Status: {prod_data.get('conformity_status')}")
    except Exception as e:
        record_result("6. Product Lookup (Official Conformity)", False, str(e))

    # =========================================================================
    # Test 7: Product Lookup Unregistered Barcode (Must return NOT_FOUND)
    # =========================================================================
    try:
        res = requests.get(f"{base_url}?route_key=motabaq-product-lookup&barcode=9999999999999", headers=headers_base)
        data = get_data(res)
        lookup_status = data.get("status")
        passed = (res.status_code == 200 and lookup_status == "NOT_FOUND")
        record_result("7. Product Lookup Unregistered (NOT_FOUND)", passed, f"Result Status: {lookup_status}")
    except Exception as e:
        record_result("7. Product Lookup Unregistered (NOT_FOUND)", False, str(e))

    # =========================================================================
    # Test 8: Submit Complaint via Gateway with User Token
    # =========================================================================
    complaint_id_a = None
    try:
        complaint_payload = {
            "complaint_category": "COMMERCIAL_FRAUD",
            "facility_name": "متجر الأمل التجاري",
            "description": "منتج مخالف للشروط والمواصفات المعتمدة"
        }
        res = requests.post(f"{base_url}?route_key=motabaq-complaint-submit", headers=headers_auth_a, json=complaint_payload)
        data = get_data(res)
        complaint_id_a = data.get("complaint_id")
        frappe.db.commit()
        db_exists = frappe.db.exists("Ain Motabaq Complaint", complaint_id_a)
        passed = (res.status_code in (200, 201) and complaint_id_a is not None and bool(db_exists))
        record_result("8. Submit Complaint (Persisted in DB)", passed, f"Complaint ID: {complaint_id_a}")
    except Exception as e:
        record_result("8. Submit Complaint (Persisted in DB)", False, str(e))

    # =========================================================================
    # Test 9: List My Complaints via Gateway
    # =========================================================================
    try:
        res = requests.get(f"{base_url}?route_key=motabaq-complaint-list", headers=headers_auth_a)
        data = get_data(res)
        cmps = data.get("complaints", [])
        passed = (res.status_code == 200 and any(c.get("name") == complaint_id_a for c in cmps))
        record_result("9. List My Complaints via Gateway", passed, f"Count: {len(cmps)}")
    except Exception as e:
        record_result("9. List My Complaints via Gateway", False, str(e))

    # =========================================================================
    # Test 10: Submit Report via Gateway
    # =========================================================================
    report_id_a = None
    try:
        report_payload = {
            "report_category": "EXPIRED_PRODUCT",
            "subject": "بلاغ انتهاء صلاحية مادة غذائية",
            "description": "تم العثور على سلع منتهية الصلاحية معروضة للبيع"
        }
        res = requests.post(f"{base_url}?route_key=motabaq-report-submit", headers=headers_auth_a, json=report_payload)
        data = get_data(res)
        report_id_a = data.get("report_id")
        frappe.db.commit()
        db_exists = frappe.db.exists("Ain Motabaq Report", report_id_a)
        passed = (res.status_code in (200, 201) and report_id_a is not None and bool(db_exists))
        record_result("10. Submit Violation Report (Persisted in DB)", passed, f"Report ID: {report_id_a}")
    except Exception as e:
        record_result("10. Submit Violation Report (Persisted in DB)", False, str(e))

    # =========================================================================
    # Test 11: List My Reports via Gateway
    # =========================================================================
    try:
        res = requests.get(f"{base_url}?route_key=motabaq-report-list", headers=headers_auth_a)
        data = get_data(res)
        reps = data.get("reports", [])
        passed = (res.status_code == 200 and any(r.get("name") == report_id_a for r in reps))
        record_result("11. List My Reports via Gateway", passed, f"Count: {len(reps)}")
    except Exception as e:
        record_result("11. List My Reports via Gateway", False, str(e))

    # =========================================================================
    # Test 12: IDOR Prevention (User B cannot access User A's complaint or report)
    # =========================================================================
    try:
        from ain_motabaq.services.auth_service import create_or_get_mobile_user, issue_session_token
        test_phone_b = "775566778"
        p_b = create_or_get_mobile_user(test_phone_b, full_name="مستخدم تجريبي ب")
        s_b = issue_session_token(p_b)
        token_b = s_b["token"]

        headers_auth_b = dict(headers_base)
        headers_auth_b["Authorization"] = f"Bearer {token_b}"

        res_cmp = requests.get(f"{base_url}?route_key=motabaq-complaint-details&complaint_id={complaint_id_a}", headers=headers_auth_b)
        res_rep = requests.get(f"{base_url}?route_key=motabaq-report-details&report_id={report_id_a}", headers=headers_auth_b)

        passed = (res_cmp.status_code in (400, 401, 403, 404) and res_rep.status_code in (400, 401, 403, 404))
        record_result("12. IDOR Prevention (Cross-User Isolation)", passed, f"Complaint HTTP {res_cmp.status_code}, Report HTTP {res_rep.status_code}")
    except Exception as e:
        record_result("12. IDOR Prevention (Cross-User Isolation)", False, str(e))

    # =========================================================================
    # Test 13: Saved Products Add & List via Gateway
    # =========================================================================
    try:
        add_payload = {
            "barcode": sample_barcode,
            "user_notes": "عصير مفضل للاستخدام اليومي"
        }
        res_add = requests.post(f"{base_url}?route_key=motabaq-saved-add", headers=headers_auth_a, json=add_payload)
        res_list = requests.get(f"{base_url}?route_key=motabaq-saved-list", headers=headers_auth_a)
        data_list = get_data(res_list)
        saved_items = data_list.get("saved_products", [])
        passed = (res_add.status_code in (200, 201) and any(s.get("barcode") == sample_barcode for s in saved_items))
        record_result("13. Saved Products (Add & List via Gateway)", passed, f"Saved items count: {len(saved_items)}")
    except Exception as e:
        record_result("13. Saved Products (Add & List via Gateway)", False, str(e))

    # =========================================================================
    # Test 14: Gateway Audit Log Verification
    # =========================================================================
    try:
        audit_count = frappe.db.count("API Request Audit", {"api_client": "ain_motabaq_mobile_v1"})
        passed = (audit_count > 5)
        record_result("14. Integration Hub Audit Log Recording", passed, f"Logged Requests for Mobile Client: {audit_count}")
    except Exception as e:
        record_result("14. Integration Hub Audit Log Recording", False, str(e))

    # Summary
    all_passed = all(t["status"] == "PASS" for t in test_results)
    print("\n================== SUMMARY ==================")
    print(f"Total Tests: {len(test_results)}")
    print(f"Passed: {sum(1 for t in test_results if t['status'] == 'PASS')}")
    print(f"Failed: {sum(1 for t in test_results if t['status'] == 'FAIL')}")
    print(f"Overall Result: {'ALL TESTS PASSED' if all_passed else 'SOME TESTS FAILED'}")

    return all_passed

if __name__ == "__main__":
    success = run_e2e_tests()
    sys.exit(0 if success else 1)
