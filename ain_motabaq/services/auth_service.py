import hashlib
import secrets
import frappe
from frappe.utils import now_datetime, add_to_date
from ain_motabaq.services.audit_service import log_event

TOKEN_EXPIRY_DAYS = 30
ROLE_MOBILE_USER = "Ain Motabaq Mobile User"

def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()

def create_or_get_mobile_user(mobile_number: str, full_name: str = None, email: str = None) -> str:
    """
    Ensure a Frappe User and linked Ain Motabaq User Profile exist.
    Guarantees least privilege: desk_access is strictly disabled.
    """
    from ain_motabaq.services.otp_service import normalize_mobile_number
    mobile_clean = normalize_mobile_number(mobile_number)
    
    # 1. Determine user email / username
    user_email = email.strip() if email else f"mob_{mobile_clean.replace('+', '')}@ainmotabaq.ysmo.local"

    # Check if Frappe User exists
    user_name = frappe.db.get_value("User", {"email": user_email}, "name")
    if not user_name:
        # Check by mobile_no field in User
        user_name = frappe.db.get_value("User", {"mobile_no": mobile_clean}, "name")

    if not user_name:
        # Create standard restricted user
        user = frappe.get_doc({
            "doctype": "User",
            "email": user_email,
            "first_name": full_name or f"مستخدم {mobile_clean[-4:]}",
            "mobile_no": mobile_clean,
            "send_welcome_email": 0,
            "user_type": "Website User",
            "desk_theme": "Light"
        })
        user.flags.ignore_permissions = True
        user.flags.ignore_password_policy = True
        user.insert()
        user_name = user.name

        # Ensure role is assigned
        if ROLE_MOBILE_USER not in frappe.get_roles(user_name):
            user.add_roles(ROLE_MOBILE_USER)
    else:
        user = frappe.get_doc("User", user_name)
        if ROLE_MOBILE_USER not in frappe.get_roles(user_name):
            user.add_roles(ROLE_MOBILE_USER)

    # 2. Find or create Ain Motabaq User Profile
    profile_name = frappe.db.get_value("Ain Motabaq User Profile", {"mobile_number": mobile_clean}, "name")
    if not profile_name:
        profile = frappe.get_doc({
            "doctype": "Ain Motabaq User Profile",
            "user": user_name,
            "mobile_number": mobile_clean,
            "full_name": full_name or user.first_name,
            "email": email or "",
            "status": "Active",
            "phone_verified": 1,
            "phone_verified_at": now_datetime(),
            "preferred_language": "ar",
            "privacy_policy_accepted": 1,
            "privacy_policy_version": "1.0",
            "last_active_at": now_datetime()
        })
        profile.flags.ignore_permissions = True
        profile.insert()
        profile_name = profile.name
    else:
        profile = frappe.get_doc("Ain Motabaq User Profile", profile_name)
        profile.phone_verified = 1
        profile.phone_verified_at = now_datetime()
        profile.status = "Active"
        if full_name:
            profile.full_name = full_name
        if email:
            profile.email = email
        profile.last_active_at = now_datetime()
        profile.flags.ignore_permissions = True
        profile.save()

    return profile_name

def issue_session_token(profile_name: str) -> dict:
    """
    Generate a cryptographic 256-bit session token, hash it, and store only the hash.
    Returns raw token to client.
    """
    profile = frappe.get_doc("Ain Motabaq User Profile", profile_name)
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    expires_at = add_to_date(now_datetime(), days=TOKEN_EXPIRY_DAYS)

    ip_address = None
    user_agent = None
    try:
        if getattr(frappe.local, "request", None):
            ip_address = getattr(frappe.local, "request_ip", None)
            user_agent = frappe.get_request_header("User-Agent")
    except Exception:
        pass

    token_doc = frappe.get_doc({
        "doctype": "Ain Motabaq Session Token",
        "token_hash": token_hash,
        "user_profile": profile.name,
        "user": profile.user,
        "expires_at": expires_at,
        "is_revoked": 0,
        "last_used_at": now_datetime(),
        "ip_address": ip_address,
        "user_agent": str(user_agent)[:140] if user_agent else None
    })
    token_doc.flags.ignore_permissions = True
    token_doc.insert()

    log_event("AUTH_SUCCESS", user=profile.mobile_number, reference_doctype="Ain Motabaq User Profile", reference_name=profile.name)

    return {
        "token": raw_token,
        "expires_at": str(expires_at),
        "profile": {
            "name": profile.name,
            "mobile_number": profile.mobile_number,
            "full_name": profile.full_name,
            "email": profile.email,
            "status": profile.status,
            "preferred_language": profile.preferred_language
        }
    }

def authenticate_request() -> tuple:
    """
    Authenticate inbound mobile request via Authorization Bearer header.
    Returns (profile_doc, user_name).
    Raises AuthenticationError if invalid or expired.
    """
    auth_header = None
    try:
        if getattr(frappe.local, "request", None):
            auth_header = (
                frappe.get_request_header("X-User-Authorization")
                or frappe.get_request_header("Authorization")
                or frappe.local.request.headers.get("X-User-Authorization")
                or frappe.local.request.headers.get("Authorization")
            )
    except Exception:
        pass

    if not auth_header or not auth_header.startswith("Bearer "):
        # Check standard Frappe session fallback if logged in as mobile user
        if frappe.session.user and frappe.session.user != "Guest":
            profile_name = frappe.db.get_value("Ain Motabaq User Profile", {"user": frappe.session.user}, "name")
            if profile_name:
                profile = frappe.get_doc("Ain Motabaq User Profile", profile_name)
                if profile.status != "Active":
                    frappe.throw(frappe._("Your account is currently suspended or inactive."), frappe.AuthenticationError)
                profile.update_last_active()
                return profile, frappe.session.user

        frappe.throw(frappe._("Authentication token missing or invalid."), frappe.AuthenticationError)

    raw_token = auth_header.split(" ", 1)[1].strip()
    token_hash = _hash_token(raw_token)

    token_name = frappe.db.get_value("Ain Motabaq Session Token", {"token_hash": token_hash}, "name")
    if not token_name:
        frappe.throw(frappe._("Invalid session token."), frappe.AuthenticationError)

    token_doc = frappe.get_doc("Ain Motabaq Session Token", token_name)
    if not token_doc.is_valid():
        frappe.throw(frappe._("Session token has expired or been revoked."), frappe.AuthenticationError)

    profile = frappe.get_doc("Ain Motabaq User Profile", token_doc.user_profile)
    if profile.status != "Active":
        frappe.throw(frappe._("Your account is currently suspended or inactive."), frappe.AuthenticationError)

    # Touch token and profile
    token_doc.db_set("last_used_at", now_datetime(), update_modified=False)
    profile.update_last_active()

    return profile, token_doc.user

def revoke_session(raw_token: str) -> bool:
    """
    Revoke a specific session token on logout.
    """
    if not raw_token:
        return False
    token_hash = _hash_token(raw_token)
    token_name = frappe.db.get_value("Ain Motabaq Session Token", {"token_hash": token_hash}, "name")
    if token_name:
        token_doc = frappe.get_doc("Ain Motabaq Session Token", token_name)
        token_doc.revoke()
        log_event("AUTH_REVOKED", user=token_doc.user, reference_doctype="Ain Motabaq Session Token", reference_name=token_name)
        return True
    return False

def request_account_deletion(profile_name: str) -> bool:
    """
    Deactivate account and revoke all tokens (Google Play compliance).
    Preserves audit trail.
    """
    profile = frappe.get_doc("Ain Motabaq User Profile", profile_name)
    profile.status = "Deactivated"
    profile.flags.ignore_permissions = True
    profile.save()

    # Revoke all tokens
    tokens = frappe.get_all("Ain Motabaq Session Token", filters={"user_profile": profile_name, "is_revoked": 0}, pluck="name")
    for t in tokens:
        frappe.db.set_value("Ain Motabaq Session Token", t, "is_revoked", 1)

    log_event("ACCOUNT_DELETED", user=profile.mobile_number, reference_doctype="Ain Motabaq User Profile", reference_name=profile_name)
    return True

def validate_bearer_token():
    """
    Frappe auth_hooks handler to authenticate requests using Ain Motabaq bearer tokens.
    Sets frappe.session.user if a valid token is provided.
    """
    auth_header = frappe.get_request_header("Authorization")
    if not auth_header:
        return

    raw_token = auth_header.split(" ", 1)[-1].strip() if " " in auth_header else auth_header.strip()
    if not raw_token:
        return

    token_hash = _hash_token(raw_token)
    token_data = frappe.db.get_value(
        "Ain Motabaq Session Token",
        {"token_hash": token_hash, "is_revoked": 0},
        ["name", "user", "user_profile", "expires_at"],
        as_dict=True
    )
    if not token_data:
        return

    from frappe.utils import get_datetime, now_datetime
    if token_data.expires_at and get_datetime(token_data.expires_at) < now_datetime():
        return

    profile_status = frappe.db.get_value("Ain Motabaq User Profile", token_data.user_profile, "status")
    if profile_status != "Active":
        return

    frappe.set_user(token_data.user)


def clean_expired_sessions():
    """
    Scheduled maintenance task to clean up expired tokens, stale OTP challenges,
    and expired idempotency records. Runs daily via Frappe scheduler.
    """
    from frappe.utils import add_to_date, now_datetime
    now = now_datetime()

    # 1. Clean revoked or expired session tokens older than 30 days
    thirty_days_ago = add_to_date(now, days=-30)
    frappe.db.sql("""
        DELETE FROM `tabAin Motabaq Session Token`
        WHERE (`expires_at` < %s OR `is_revoked` = 1) AND `modified` < %s
    """, (now, thirty_days_ago))

    # 2. Clean stale OTP challenges older than 3 days
    three_days_ago = add_to_date(now, days=-3)
    frappe.db.sql("""
        DELETE FROM `tabAin Motabaq OTP Challenge`
        WHERE `creation` < %s
    """, (three_days_ago,))

    # 3. Clean expired idempotency records
    frappe.db.sql("""
        DELETE FROM `tabAin Motabaq Idempotency Record`
        WHERE `expires_at` < %s
    """, (now,))

    frappe.db.commit()


