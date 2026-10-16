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
