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
