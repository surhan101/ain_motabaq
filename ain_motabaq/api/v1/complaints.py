import frappe
from ain_motabaq.api.v1 import response, error_response, extract_param
from ain_motabaq.services.auth_service import authenticate_request
from ain_motabaq.services.complaint_service import create_complaint, get_my_complaints, get_complaint_details

@frappe.whitelist(allow_guest=True)
def create():
    """
    Submit a consumer complaint.
    Route: /api/method/ain_motabaq.api.v1.complaints.create
    """
    try:
        profile, _ = authenticate_request()
        data = dict(frappe.local.form_dict or {})
        if getattr(frappe.local, "request", None) and frappe.local.request.is_json:
            try:
                body = frappe.local.request.get_json()
                if isinstance(body, dict):
                    data.update(body)
            except Exception:
                pass
        from ain_motabaq.services.idempotency_service import execute_idempotent_operation
        result = execute_idempotent_operation(
            endpoint="complaints.create",
            user_profile=profile.name,
            payload=data,
            operation_fn=lambda: create_complaint(user_profile_name=profile.name, data=data)
        )
        return response(data=result, message="Complaint submitted successfully.", code="COMPLAINT_CREATED", status_code=201)
    except Exception as e:
        status_code = getattr(e, "http_status_code", 400)
        return error_response(message=str(e), code="COMPLAINT_SUBMISSION_FAILED", status_code=status_code)

@frappe.whitelist(allow_guest=True)
def submit():
    """
    Alias for create() to support standard REST and gateway conventions.
    Route: /api/method/ain_motabaq.api.v1.complaints.submit
    """
    return create()

@frappe.whitelist(allow_guest=True)
def get_my_complaints_list(page: int = 1, page_length: int = 20, status: str = None):
    """
    List complaints submitted by the authenticated user.
    Route: /api/method/ain_motabaq.api.v1.complaints.get_my_complaints_list
    """
    try:
        profile, _ = authenticate_request()
        p = page or extract_param("page") or 1
        pl = page_length or extract_param("page_length") or 20
        st = status or extract_param("status")

        result = get_my_complaints(user_profile_name=profile.name, page=int(p), page_length=int(pl), status=st)
        return response(data=result, message="Complaints retrieved successfully.")
    except Exception as e:
        return error_response(message=str(e), code="COMPLAINTS_RETRIEVAL_FAILED")

@frappe.whitelist(allow_guest=True)
def get_details(complaint_id: str = None):
    """
    Retrieve details of a complaint after ownership verification.
    Route: /api/method/ain_motabaq.api.v1.complaints.get_details
    """
    try:
        profile, _ = authenticate_request()
        c_id = complaint_id or extract_param("complaint_id", "id", "name")
        if not c_id:
            return error_response(message="complaint_id is required.", code="MISSING_COMPLAINT_ID")

        result = get_complaint_details(user_profile_name=profile.name, complaint_id=c_id)
        return response(data=result, message="Complaint details retrieved.")
    except Exception as e:
        return error_response(message=str(e), code="COMPLAINT_NOT_FOUND")


# Aliases for backwards and flexible client compatibility
list_complaints = get_my_complaints_list
