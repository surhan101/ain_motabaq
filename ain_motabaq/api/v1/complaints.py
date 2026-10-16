import frappe
from ain_motabaq.api.v1 import response, error_response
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
        data = frappe.local.form_dict
        result = create_complaint(user_profile_name=profile.name, data=data)
        return response(data=result, message="Complaint submitted successfully.", status_code=201)
    except Exception as e:
        return error_response(message=str(e), code="COMPLAINT_SUBMISSION_FAILED")

@frappe.whitelist(allow_guest=True)
def get_my_complaints_list(page: int = 1, page_length: int = 20, status: str = None):
    """
    List complaints submitted by the authenticated user.
    Route: /api/method/ain_motabaq.api.v1.complaints.get_my_complaints_list
    """
    try:
        profile, _ = authenticate_request()
        p = page or frappe.form_dict.get("page") or 1
        pl = page_length or frappe.form_dict.get("page_length") or 20
        st = status or frappe.form_dict.get("status")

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
        c_id = complaint_id or frappe.form_dict.get("complaint_id")
        if not c_id:
            return error_response(message="complaint_id is required.", code="MISSING_COMPLAINT_ID")

        result = get_complaint_details(user_profile_name=profile.name, complaint_id=c_id)
        return response(data=result, message="Complaint details retrieved.")
    except Exception as e:
        return error_response(message=str(e), code="COMPLAINT_NOT_FOUND")
