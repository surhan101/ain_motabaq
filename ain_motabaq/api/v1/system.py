import frappe
from ain_motabaq.api.v1 import response, error_response

@frappe.whitelist(allow_guest=True)
def get_settings():
    """
    Public mobile application settings and version requirements.
    Route: /api/method/ain_motabaq.api.v1.system.get_settings
    """
    try:
        settings = frappe.get_single("Ain Motabaq Settings")
        data = {
            "app_display_name": settings.app_display_name or "عين مطابق",
            "current_version": settings.current_version or "1.0.0",
            "min_supported_version": settings.min_supported_version or "1.0.0",
            "maintenance_mode": bool(settings.maintenance_mode),
            "maintenance_message": settings.maintenance_message or "",
            "privacy_policy_url": settings.privacy_policy_url or "",
            "terms_of_service_url": settings.terms_of_service_url or "",
            "support_phone": settings.support_phone or "175",
            "support_email": settings.support_email or "support@ysmo.gov.ye",
            "announcement": {
                "enabled": bool(settings.announcement_enabled),
                "title": settings.announcement_title or "",
                "body": settings.announcement_body or ""
            },
            "upload_limits": {
                "max_size_mb": settings.max_upload_size_mb or 10,
                "allowed_extensions": [ext.strip() for ext in (settings.allowed_file_types or "jpg,jpeg,png,pdf").split(",")]
            }
        }
        return response(data=data, message="System settings retrieved successfully.")
    except Exception as e:
        return error_response(message=str(e), code="SETTINGS_ERROR")

@frappe.whitelist(allow_guest=True)
def health():
    """
    Operational health check for mobile API.
    Route: /api/method/ain_motabaq.api.v1.system.health
    """
    return response(
        data={"status": "healthy", "service": "ain_motabaq", "version": "1.0.0"},
        message="Ain Motabaq API is healthy and operational."
    )

@frappe.whitelist(allow_guest=True)
def sync_status():
    """
    Returns latest timestamps and version hashes for mobile offline cache synchronization.
    Route: /api/method/ain_motabaq.api.v1.system.sync_status
    """
    try:
        from frappe.utils import now_datetime
        latest_product = frappe.db.sql("SELECT MAX(modified) FROM `tabAin Motabaq Product`")
        latest_settings = frappe.db.get_single_value("Ain Motabaq Settings", "modified")

        data = {
            "server_time": now_datetime().isoformat(),
            "api_version": "v1",
            "products_last_modified": str(latest_product[0][0]) if latest_product and latest_product[0][0] else None,
            "settings_last_modified": str(latest_settings) if latest_settings else None,
            "status": "synchronized"
        }
        return response(data=data, message="Sync status retrieved successfully.")
    except Exception as e:
        return error_response(message=str(e), code="SYNC_STATUS_FAILED")

@frappe.whitelist(allow_guest=True)
def check_operation_status(idempotency_key: str = None):
    """
    Reconciles an offline client operation status by idempotency key.
    Enforces user authorization and IDOR protection.
    Route: /api/method/ain_motabaq.api.v1.system.check_operation_status
    """
    import json
    try:
        from ain_motabaq.services.auth_service import authenticate_request
        profile, _ = authenticate_request()
        key = idempotency_key or frappe.form_dict.get("idempotency_key")
        if not key:
            return error_response(message="idempotency_key is required", code="MISSING_KEY", status_code=400)

        record = frappe.db.get_value(
            "Ain Motabaq Idempotency Record",
            {"idempotency_key": key},
            ["user_profile", "status", "endpoint", "response_code", "response_doc_id", "response_data", "creation"],
            as_dict=True
        )
        if not record:
            return response(
                data={"status": "NOT_FOUND", "idempotency_key": key},
                message="No idempotency record found for this key."
            )

        if record.user_profile != profile.name:
            return error_response(message="Unauthorized access to operation key.", code="FORBIDDEN", status_code=403)

        cached_data = json.loads(record.response_data) if record.response_data else {}
        return response(
            data={
                "status": record.status,
                "idempotency_key": key,
                "endpoint": record.endpoint,
                "document_id": record.response_doc_id,
                "created_at": str(record.creation),
                "cached_response": cached_data
            },
            message="Operation status retrieved successfully."
        )
    except Exception as e:
        return error_response(message=str(e), code="OPERATION_STATUS_ERROR", status_code=401)
