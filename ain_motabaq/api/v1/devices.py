import frappe
from frappe.utils import now_datetime
from ain_motabaq.api.v1 import response, error_response, extract_param
from ain_motabaq.services.auth_service import authenticate_request

@frappe.whitelist(allow_guest=True)
def register(push_token: str = None, platform: str = "android", device_model: str = None, os_version: str = None, app_version: str = None):
    """
    Register or update device push token for authenticated mobile user.
    Route: /api/method/ain_motabaq.api.v1.devices.register
    """
    try:
        profile, _ = authenticate_request()
        token = push_token or extract_param("push_token", "fcm_token", "device_token", "token")
        plat = platform or extract_param("platform", "device_type") or "android"
        model = device_model or extract_param("device_model", "device_name", "model")
        os_v = os_version or extract_param("os_version", "os")
        app_v = app_version or extract_param("app_version", "version")

        if not token:
            return error_response(message="push_token is required.", code="MISSING_PUSH_TOKEN")

        token_clean = str(token).strip()
        # Find if device exists for this user and token
        existing = frappe.db.get_value("Ain Motabaq Device", {"push_token": token_clean}, "name")
        if existing:
            doc = frappe.get_doc("Ain Motabaq Device", existing)
            doc.user_profile = profile.name
            doc.platform = plat
            doc.device_model = model or doc.device_model
            doc.os_version = os_v or doc.os_version
            doc.app_version = app_v or doc.app_version
            doc.is_active = 1
            doc.last_registered_at = now_datetime()
            doc.flags.ignore_permissions = True
            doc.save()
            return response(data={"device_id": doc.name, "updated": True}, message="Device token updated.")

        doc = frappe.get_doc({
            "doctype": "Ain Motabaq Device",
            "user_profile": profile.name,
            "platform": plat,
            "push_token": token_clean,
            "device_model": model,
            "os_version": os_v,
            "app_version": app_v,
            "is_active": 1,
            "last_registered_at": now_datetime()
        })
        doc.flags.ignore_permissions = True
        doc.insert()

        return response(data={"device_id": doc.name, "registered": True}, message="Device registered successfully.", status_code=201)
    except Exception as e:
        return error_response(message=str(e), code="DEVICE_REGISTRATION_FAILED")
