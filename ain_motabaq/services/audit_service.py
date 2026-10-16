import json
import frappe
from frappe.utils import now_datetime

def log_event(event_type: str, user: str = None, reference_doctype: str = None, reference_name: str = None, details: dict = None):
    """
    Log audit trail event without saving secrets, passwords, OTPs, or private tokens.
    """
    try:
        ip_address = None
        try:
            if getattr(frappe.local, "request", None):
                ip_address = getattr(frappe.local, "request_ip", None)
        except Exception:
            pass
        
        # Redact sensitive fields
        sanitized_details = {}
        if details and isinstance(details, dict):
            for k, v in details.items():
                k_lower = str(k).lower()
                if any(secret_term in k_lower for secret_term in ['password', 'otp', 'secret', 'token', 'key', 'credential']):
                    sanitized_details[k] = "[REDACTED]"
                else:
                    sanitized_details[k] = v

        doc = frappe.get_doc({
            "doctype": "Ain Motabaq Audit Log",
            "event_type": event_type,
            "user": user or frappe.session.user,
            "reference_doctype": reference_doctype,
            "reference_name": reference_name,
            "ip_address": ip_address,
            "timestamp": now_datetime(),
            "details": json.dumps(sanitized_details, ensure_ascii=False) if sanitized_details else None
        })
        doc.flags.ignore_permissions = True
        doc.insert()
    except Exception as e:
        frappe.log_error(f"Failed to record audit log: {str(e)}", "Ain Motabaq Audit Error")
