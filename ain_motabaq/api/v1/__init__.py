import frappe

def response(data=None, message="Operation completed successfully", code="OK", success=True, status_code=200):
    if hasattr(frappe, "response"):
        frappe.response["http_status_code"] = status_code
    return {
        "success": success,
        "code": code,
        "message": message,
        "data": data if data is not None else {}
    }

def error_response(message="An error occurred", code="ERROR", error_details=None, status_code=400):
    if hasattr(frappe, "response"):
        frappe.response["http_status_code"] = status_code
    return {
        "success": False,
        "code": code,
        "message": message,
        "error_details": error_details or {}
    }

def extract_param(name, *alternatives):
    """Safely extracts parameter from form_dict, request.args, request.json or request_body."""
    if getattr(frappe, "form_dict", None) and frappe.form_dict.get(name) is not None:
        return frappe.form_dict.get(name)
    req = getattr(frappe.local, "request", None)
    if req:
        if getattr(req, "args", None) and req.args.get(name) is not None:
            return req.args.get(name)
        if getattr(req, "is_json", False):
            try:
                body = req.get_json()
                if isinstance(body, dict) and body.get(name) is not None:
                    return body.get(name)
            except Exception:
                pass
    for alt in alternatives:
        val = extract_param(alt)
        if val is not None:
            return val
    return None
