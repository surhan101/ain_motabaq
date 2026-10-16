import frappe

ROLES = [
    {"role_name": "Ain Motabaq Administrator", "desk_access": 1},
    {"role_name": "Ain Motabaq Officer", "desk_access": 1},
    {"role_name": "Ain Motabaq Mobile User", "desk_access": 0}
]

def after_install():
    setup_roles()
    setup_default_settings()

def after_migrate():
    setup_roles()
    setup_default_settings()

def setup_roles():
    for r in ROLES:
        if not frappe.db.exists("Role", r["role_name"]):
            doc = frappe.get_doc({
                "doctype": "Role",
                "role_name": r["role_name"],
                "desk_access": r["desk_access"]
            })
            doc.flags.ignore_permissions = True
            doc.insert()

def setup_default_settings():
    if frappe.db.exists("DocType", "Ain Motabaq Settings"):
        settings = frappe.get_single("Ain Motabaq Settings")
        if not settings.app_display_name:
            settings.app_display_name = "عين مطابق"
            settings.current_version = "1.0.0"
            settings.min_supported_version = "1.0.0"
            settings.support_phone = "175"
            settings.support_email = "support@ysmo.gov.ye"
            settings.privacy_policy_url = "https://ysmo.gov.ye/privacy"
            settings.terms_of_service_url = "https://ysmo.gov.ye/terms"
            settings.max_upload_size_mb = 10
            settings.allowed_file_types = "jpg,jpeg,png,pdf"
            settings.flags.ignore_permissions = True
            settings.save()
