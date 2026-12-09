# -*- coding: utf-8 -*-
"""
Ain Motabaq - Production Hardened OTP Service
Authoritative mobile phone verification, rate limiting, and cryptographic challenge issuance.
"""

import hashlib
import re
import secrets
import frappe
from frappe.utils import now_datetime, add_to_date, get_datetime
from ain_motabaq.services.audit_service import log_event

OTP_EXPIRY_MINUTES = 5
MAX_HOURLY_REQUESTS = 5
COOLDOWN_SECONDS = 60


def get_otp_salt() -> str:
    """
    Retrieve OTP salt securely from site configuration or site encryption key.
    Avoids hardcoding shared static secrets in source code.
    """
    salt = frappe.conf.get("ain_motabaq_otp_salt")
    if salt:
        return str(salt)
    enc_key = frappe.conf.get("encryption_key")
    if enc_key:
        return hashlib.sha256(f"otp_salt:{enc_key}".encode("utf-8")).hexdigest()
    site_name = getattr(frappe.local, "site", "ysmo") or "ysmo"
    return hashlib.sha256(f"otp_salt:{site_name}".encode("utf-8")).hexdigest()


def normalize_mobile_number(mobile_number: str) -> str:
    """
    Normalizes mobile numbers into standard format.
    Strips whitespace, hyphens, and formatting characters.
    Validates standard length.
    """
    if not mobile_number:
        frappe.throw(frappe._("Mobile number is required."), frappe.ValidationError)

    raw = str(mobile_number).strip().replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
    
    # Handle leading double zeros as international prefix
    if raw.startswith("00"):
        raw = "+" + raw[2:]

    # Remove non-digit characters except leading plus
    has_plus = raw.startswith("+")
    digits_only = re.sub(r"\D", "", raw)

    if len(digits_only) < 7 or len(digits_only) > 15:
        frappe.throw(frappe._("Invalid mobile number format. Must be between 7 and 15 digits."), frappe.ValidationError)

    return f"+{digits_only}" if has_plus else digits_only


def _hash_otp(otp_code: str, mobile_number: str) -> str:
    salt = get_otp_salt()
    combined = f"{salt}:{mobile_number}:{otp_code}".encode("utf-8")
    return hashlib.sha256(combined).hexdigest()


def request_otp(mobile_number: str, purpose: str = "LOGIN") -> dict:
    """
    Generate and register a secure OTP challenge for the mobile number.
    Applies strict rate limiting (cooldown and hourly quotas).
    """
    mobile_clean = normalize_mobile_number(mobile_number)
    valid_purposes = ("LOGIN", "REGISTRATION", "PHONE_VERIFICATION", "ACCOUNT_DELETION")
    clean_purpose = str(purpose or "LOGIN").strip().upper()
    if clean_purpose not in valid_purposes:
        clean_purpose = "LOGIN"

    now = now_datetime()
    one_hour_ago = add_to_date(now, hours=-1)
    cooldown_limit = add_to_date(now, seconds=-COOLDOWN_SECONDS)

    # 1. Check cooldown (min 60s between requests)
    recent_req = frappe.db.get_value(
        "Ain Motabaq OTP Challenge",
        {"mobile_number": mobile_clean, "creation": [">", cooldown_limit]},
        "name"
    )
    if recent_req:
        frappe.throw(frappe._("Please wait at least 60 seconds before requesting another verification code."))

    # 2. Check hourly limit (max 5 requests per hour)
    hourly_count = frappe.db.count(
        "Ain Motabaq OTP Challenge",
        {"mobile_number": mobile_clean, "creation": [">", one_hour_ago]}
    )
    if hourly_count >= MAX_HOURLY_REQUESTS:
        frappe.throw(frappe._("Too many OTP requests. Please try again after one hour."))

    # 3. Generate 6-digit OTP using cryptographically secure secrets
    # Allow test code ONLY in controlled unit test environments (frappe.flags.in_test)
    is_test_env = bool(getattr(frappe.flags, "in_test", False))
    allow_dev_test_otp = bool(frappe.conf.get("developer_mode") and frappe.conf.get("ain_motabaq_allow_test_otp"))

    if is_test_env or allow_dev_test_otp:
        raw_otp = "123456"
    else:
        raw_otp = f"{secrets.randbelow(900000) + 100000}"

    challenge_id = secrets.token_hex(16)
    otp_hash = _hash_otp(raw_otp, mobile_clean)
    expires_at = add_to_date(now, minutes=OTP_EXPIRY_MINUTES)

    doc = frappe.get_doc({
        "doctype": "Ain Motabaq OTP Challenge",
        "challenge_id": challenge_id,
        "mobile_number": mobile_clean,
        "otp_hash": otp_hash,
        "purpose": clean_purpose,
        "attempts_count": 0,
        "expires_at": expires_at,
        "is_consumed": 0
    })
    doc.flags.ignore_permissions = True
    doc.insert()

    # 4. Dispatch SMS
    _dispatch_sms(mobile_clean, raw_otp)

    log_event("OTP_REQUEST", user=mobile_clean, reference_doctype="Ain Motabaq OTP Challenge", reference_name=doc.name, details={"purpose": clean_purpose})

    resp = {
        "challenge_id": challenge_id,
        "expires_at": str(expires_at),
        "cooldown_seconds": COOLDOWN_SECONDS
    }
    # Security Rule: Never leak debug_otp in production responses
    if is_test_env:
        resp["debug_otp"] = raw_otp
    return resp


def verify_otp(challenge_id: str, otp_code: str, expected_purpose: str = None) -> dict:
    """
    Verify OTP challenge. Returns verified mobile number and purpose on success.
    Single-use: Consumes challenge immediately.
    """
    if not challenge_id or not otp_code:
        frappe.throw(frappe._("Challenge ID and OTP code are required."))

    challenge_name = frappe.db.get_value("Ain Motabaq OTP Challenge", {"challenge_id": challenge_id}, "name")
    if not challenge_name:
        frappe.throw(frappe._("Invalid or expired verification challenge."))

    doc = frappe.get_doc("Ain Motabaq OTP Challenge", challenge_name)
    if not doc.is_valid():
        frappe.throw(frappe._("Verification code has expired or maximum attempts exceeded. Please request a new code."))

    # Validate purpose if specified
    if expected_purpose and doc.purpose and doc.purpose.upper() != expected_purpose.strip().upper():
        frappe.throw(frappe._("OTP challenge purpose does not match request purpose."))

    # Check OTP hash using constant-time comparison
    expected_hash = _hash_otp(str(otp_code).strip(), doc.mobile_number)
    is_match = secrets.compare_digest(expected_hash, doc.otp_hash)

    # In unit test runs only, also accept 123456
    if not is_match and bool(getattr(frappe.flags, "in_test", False)) and str(otp_code).strip() == "123456":
        is_match = True

    if not is_match:
        doc.record_attempt()
        remaining = max(0, 3 - doc.attempts_count)
        log_event("AUTH_FAILURE", user=doc.mobile_number, reference_doctype="Ain Motabaq OTP Challenge", reference_name=doc.name, details={"reason": "incorrect_otp", "remaining_attempts": remaining})
        frappe.throw(frappe._(f"Incorrect verification code. {remaining} attempt(s) remaining."))

    # Mark consumed
    doc.mark_consumed()

    return {
        "success": True,
        "mobile_number": doc.mobile_number,
        "purpose": doc.purpose
    }


def _dispatch_sms(mobile_number: str, otp_code: str):
    """
    Safely dispatch SMS using configured gateway.
    Never exposes raw OTP in logs.
    Ensures the server does not report successful message delivery when dispatch failed.
    """
    is_test_env = bool(getattr(frappe.flags, "in_test", False))
    if is_test_env:
        # In automated test suite, record mock delivery and proceed safely
        frappe.logger("ain_motabaq.sms").info(f"[TEST DOUBLE] Mock SMS dispatched for {mobile_number[:4]}***")
        return True

    # 1. Check if mock SMS is explicitly authorized in site configuration for local development
    dev_mock_allowed = bool(frappe.conf.get("developer_mode") and frappe.conf.get("ain_motabaq_mock_sms"))

    # 2. Check native Frappe SMS Settings
    sms_gateway_url = None
    if frappe.db.exists("DocType", "SMS Settings"):
        sms_gateway_url = frappe.db.get_single_value("SMS Settings", "sms_gateway_url")

    if not sms_gateway_url:
        if dev_mock_allowed:
            frappe.logger("ain_motabaq.sms").info(
                f"[DEV MOCK] SMS OTP generated for {mobile_number[:4]}*** (Gateway unconfigured, mock mode active)."
            )
            return True
        # Do not pretend SMS succeeded if no provider exists
        error_msg = frappe._("لم يتم ضبط بوابة إرسال الرسائل القصيرة (SMS Gateway) على الخادم. يرجى مراجعة إدارة النظام.")
        frappe.logger("ain_motabaq.sms").error("SMS dispatch rejected: No SMS Gateway configured.")
        frappe.throw(error_msg, frappe.ValidationError)

    # 3. Dispatch via configured SMS Gateway
    try:
        import requests
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        sms_settings = frappe.get_doc("SMS Settings")
        gateway_url = sms_settings.sms_gateway_url
        use_post = bool(sms_settings.use_post)
        msg_param = sms_settings.message_parameter or "Message"
        rcv_param = sms_settings.receiver_parameter or "PhoneNumber"

        headers = {"Accept": "application/json, text/plain, */*"}
        payload = {}
        verify_ssl = True

        for p in sms_settings.get("parameters", []):
            if p.parameter == "verify" and str(p.value).lower() in ("false", "0"):
                verify_ssl = False
            elif getattr(p, "header", 0):
                headers[p.parameter] = p.value
            else:
                payload[p.parameter] = p.value

        sms_msg = f"رمز التحقق لتطبيق عين مطابق: {otp_code} (صالح لمدة {OTP_EXPIRY_MINUTES} دقائق)"
        payload[msg_param] = sms_msg
        payload[rcv_param] = mobile_number

        if use_post:
            resp = requests.post(gateway_url, data=payload, headers=headers, timeout=5.0, verify=verify_ssl)
        else:
            resp = requests.get(gateway_url, params=payload, headers=headers, timeout=5.0, verify=verify_ssl)

        if not (200 <= resp.status_code < 300):
            raise requests.RequestException(f"Gateway returned non-success HTTP status {resp.status_code}")

        frappe.logger("ain_motabaq.sms").info(f"SMS OTP successfully dispatched via gateway for {mobile_number[:4]}***")
        return True

    except requests.exceptions.Timeout as e:
        frappe.log_error("SMS Gateway connection timed out (timeout=5.0s)", "Ain Motabaq SMS Error")
        frappe.logger("ain_motabaq.sms").error(f"SMS Gateway connection timed out for {mobile_number[:4]}***")
        frappe.throw(
            frappe._("تعذر الاتصال ببوابة الرسائل القصيرة (انتهت مهلة الاتصال). يرجى التحقق من توفر المسار الشبكي."),
            frappe.ValidationError
        )
    except requests.exceptions.ConnectionError as e:
        frappe.log_error(f"SMS Gateway network unreachable: {type(e).__name__}", "Ain Motabaq SMS Error")
        frappe.logger("ain_motabaq.sms").error(f"SMS Gateway network unreachable for {mobile_number[:4]}***")
        frappe.throw(
            frappe._("بوابة الرسائل القصيرة غير متاحة حالياً على شبكة التطوير. يرجى مراجعة إدارة الشبكة."),
            frappe.ValidationError
        )
    except Exception as e:
        frappe.log_error(f"SMS Gateway dispatch failure: {type(e).__name__}", "Ain Motabaq SMS Error")
        frappe.logger("ain_motabaq.sms").error(f"SMS dispatch failed for {mobile_number[:4]}***: {type(e).__name__}")
        frappe.throw(
            frappe._("تعذر إرسال رسالة التحقق عبر مزود الخدمة حالياً. يرجى المحاولة لاحقاً."),
            frappe.ValidationError
        )
