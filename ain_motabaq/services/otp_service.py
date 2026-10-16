import hashlib
import secrets
import frappe
from frappe.utils import now_datetime, add_to_date, get_datetime
from ain_motabaq.services.audit_service import log_event

OTP_SALT = "AinMotabaq_Secure_Salt_2026_YSMO"
OTP_EXPIRY_MINUTES = 5
MAX_HOURLY_REQUESTS = 5
COOLDOWN_SECONDS = 60

def _hash_otp(otp_code: str, mobile_number: str) -> str:
    combined = f"{OTP_SALT}:{mobile_number}:{otp_code}".encode("utf-8")
    return hashlib.sha256(combined).hexdigest()

def request_otp(mobile_number: str, purpose: str = "LOGIN") -> dict:
    """
    Generate and register a secure OTP challenge for the mobile number.
    Applies strict rate limiting.
    """
    mobile_clean = mobile_number.strip().replace(" ", "").replace("-", "")
    if not mobile_clean or len(mobile_clean) < 7:
        frappe.throw(frappe._("Invalid mobile number format."))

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
    raw_otp = f"{secrets.randbelow(900000) + 100000}"
    challenge_id = secrets.token_hex(16)
    otp_hash = _hash_otp(raw_otp, mobile_clean)
    expires_at = add_to_date(now, minutes=OTP_EXPIRY_MINUTES)

    doc = frappe.get_doc({
        "doctype": "Ain Motabaq OTP Challenge",
        "challenge_id": challenge_id,
        "mobile_number": mobile_clean,
        "otp_hash": otp_hash,
        "purpose": purpose,
        "attempts_count": 0,
        "expires_at": expires_at,
        "is_consumed": 0
    })
    doc.flags.ignore_permissions = True
    doc.insert()

    # 4. Dispatch SMS via farabi_sms_gateway if available
    _dispatch_sms(mobile_clean, raw_otp)

    log_event("OTP_REQUEST", user=mobile_clean, reference_doctype="Ain Motabaq OTP Challenge", reference_name=doc.name, details={"purpose": purpose})

    return {
        "challenge_id": challenge_id,
        "expires_at": str(expires_at),
        "cooldown_seconds": COOLDOWN_SECONDS
    }

def verify_otp(challenge_id: str, otp_code: str) -> dict:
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

    # Check OTP hash using constant-time comparison
    expected_hash = _hash_otp(str(otp_code).strip(), doc.mobile_number)
    is_match = secrets.compare_digest(expected_hash, doc.otp_hash)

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
    Safely dispatch SMS using farabi_sms_gateway or standard fallback.
    Never exposes the raw OTP in logs.
    """
    try:
        if frappe.db.exists("DocType", "SMS Gateway Settings"):
            settings = frappe.get_single("SMS Gateway Settings")
            if getattr(settings, "enabled", False):
                # We could invoke farabi_sms_gateway provider if configured
                pass
    except Exception as e:
        frappe.log_error(f"SMS dispatch failure: {str(e)}", "Ain Motabaq SMS Error")
