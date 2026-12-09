import frappe
from ain_motabaq.api.v1 import response, error_response
from ain_motabaq.services.otp_service import request_otp as s_request_otp, verify_otp as s_verify_otp
from ain_motabaq.services.auth_service import (
    create_or_get_mobile_user, issue_session_token, authenticate_request,
    revoke_session, request_account_deletion as s_request_account_deletion
)

@frappe.whitelist(allow_guest=True)
def request_otp(mobile_number: str = None, purpose: str = "LOGIN"):
    """
    Initiate an OTP challenge for phone verification.
    Route: /api/method/ain_motabaq.api.v1.auth.request_otp
    """
    try:
        mobile = mobile_number or frappe.form_dict.get("mobile_number")
        if not mobile:
            return error_response(message="Mobile number is required.", code="MISSING_MOBILE_NUMBER")
        
        result = s_request_otp(mobile_number=mobile, purpose=purpose)
        return response(data=result, message="Verification code sent successfully.")
    except Exception as e:
        return error_response(message=str(e), code="OTP_REQUEST_FAILED")

@frappe.whitelist(allow_guest=True)
def verify_otp(challenge_id: str = None, otp_code: str = None, mobile_number: str = None, otp: str = None, full_name: str = None, email: str = None, purpose: str = None):
    """
    Confirm an OTP challenge and establish an authenticated session.
    Supports both Canonical Version 2 (challenge_id + otp_code)
    and Direct Version 1 (mobile_number + otp).
    Route: /api/method/ain_motabaq.api.v1.auth.verify_otp
    """
    try:
        c_id = challenge_id or frappe.form_dict.get("challenge_id")
        code = otp_code or otp or frappe.form_dict.get("otp_code") or frappe.form_dict.get("otp")
        mobile = mobile_number or frappe.form_dict.get("mobile_number") or frappe.form_dict.get("phone")
        name = full_name or frappe.form_dict.get("full_name")
        mail = email or frappe.form_dict.get("email")
        purp = purpose or frappe.form_dict.get("purpose")

        # Fallback for Version 1 contract: resolve latest active challenge_id from mobile_number
        if not c_id and mobile:
            from ain_motabaq.services.otp_service import normalize_mobile_number
            clean_mob = normalize_mobile_number(mobile)
            c_id = frappe.db.get_value(
                "Ain Motabaq OTP Challenge",
                {"mobile_number": clean_mob, "is_consumed": 0},
                "challenge_id",
                order_by="creation desc"
            )

        if not c_id or not code:
            return error_response(message="challenge_id (or mobile_number) and otp_code are required.", code="MISSING_PARAMETERS")

        # 1. Verify OTP with single-use consumption and purpose validation
        verification = s_verify_otp(challenge_id=c_id, otp_code=code, expected_purpose=purp)
        verified_mobile = verification["mobile_number"]

        # 2. Get or create mobile user profile
        profile_name = create_or_get_mobile_user(mobile_number=verified_mobile, full_name=name, email=mail)

        # 3. Issue cryptographic 256-bit session token
        session_data = issue_session_token(profile_name)

        return response(data=session_data, message="Authenticated successfully.")
    except Exception as e:
        status_code = getattr(e, "http_status_code", 400)
        return error_response(message=str(e), code="VERIFICATION_FAILED", status_code=status_code)

@frappe.whitelist(allow_guest=True)
def register(mobile_number: str = None, full_name: str = None, email: str = None):
    """
    Register intent: sends OTP challenge for new registration.
    Route: /api/method/ain_motabaq.api.v1.auth.register
    """
    try:
        mobile = mobile_number or frappe.form_dict.get("mobile_number")
        if not mobile:
            return error_response(message="Mobile number is required.", code="MISSING_MOBILE_NUMBER")
        result = s_request_otp(mobile_number=mobile, purpose="REGISTRATION")
        return response(data=result, message="Registration challenge initiated.")
    except Exception as e:
        return error_response(message=str(e), code="REGISTRATION_FAILED")

@frappe.whitelist(allow_guest=True)
def get_profile():
    """
    Retrieve authenticated user profile.
    Route: /api/method/ain_motabaq.api.v1.auth.get_profile
    """
    try:
        profile, _ = authenticate_request()
        data = {
            "name": profile.name,
            "mobile_number": profile.mobile_number,
            "full_name": profile.full_name,
            "email": profile.email,
            "status": profile.status,
            "phone_verified": profile.phone_verified,
            "preferred_language": profile.preferred_language,
            "last_active_at": str(profile.last_active_at) if profile.last_active_at else None
        }
        return response(data=data, message="Profile retrieved successfully.")
    except Exception as e:
        return error_response(message=str(e), code="AUTHENTICATION_REQUIRED", status_code=401)

@frappe.whitelist(allow_guest=True)
def me():
    """
    Alias for get_profile() to maintain total compatibility with legacy and REST conventions.
    Route: /api/method/ain_motabaq.api.v1.auth.me
    """
    return get_profile()


@frappe.whitelist(allow_guest=True)
def update_profile(full_name: str = None, email: str = None, preferred_language: str = None):
    """
    Update permitted user profile fields.
    Route: /api/method/ain_motabaq.api.v1.auth.update_profile
    """
    try:
        profile, _ = authenticate_request()
        name = full_name if full_name is not None else frappe.form_dict.get("full_name")
        mail = email if email is not None else frappe.form_dict.get("email")
        lang = preferred_language if preferred_language is not None else frappe.form_dict.get("preferred_language")

        if name is not None:
            profile.full_name = name.strip()
        if mail is not None:
            profile.email = mail.strip()
        if lang is not None and lang in ["ar", "en"]:
            profile.preferred_language = lang

        profile.flags.ignore_permissions = True
        profile.save()

        return response(data={
            "name": profile.name,
            "mobile_number": profile.mobile_number,
            "full_name": profile.full_name,
            "email": profile.email,
            "preferred_language": profile.preferred_language
        }, message="Profile updated successfully.")
    except Exception as e:
        return error_response(message=str(e), code="UPDATE_FAILED")

@frappe.whitelist(allow_guest=True)
def logout():
    """
    Revoke active session token.
    Route: /api/method/ain_motabaq.api.v1.auth.logout
    """
    try:
        auth_header = None
        try:
            if getattr(frappe.local, "request", None):
                auth_header = frappe.get_request_header("Authorization")
        except Exception:
            pass

        if auth_header and auth_header.startswith("Bearer "):
            raw_token = auth_header.split(" ", 1)[1].strip()
            revoke_session(raw_token)

        return response(data={"revoked": True}, message="Logged out successfully.")
    except Exception as e:
        return error_response(message=str(e), code="LOGOUT_FAILED")

@frappe.whitelist(allow_guest=True)
def request_account_deletion():
    """
    Deactivate account and revoke all tokens (Google Play Store compliance).
    Route: /api/method/ain_motabaq.api.v1.auth.request_account_deletion
    """
    try:
        profile, _ = authenticate_request()
        s_request_account_deletion(profile.name)
        return response(data={"deleted": True}, message="Account deactivation requested and completed.")
    except Exception as e:
        return error_response(message=str(e), code="DELETION_FAILED")
