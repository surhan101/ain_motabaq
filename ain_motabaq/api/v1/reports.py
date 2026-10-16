import frappe
from ain_motabaq.api.v1 import response, error_response
from ain_motabaq.services.auth_service import authenticate_request
from ain_motabaq.services.report_service import create_report, get_my_reports, get_report_details

@frappe.whitelist(allow_guest=True)
def create():
    """
    Submit a violation report.
    Route: /api/method/ain_motabaq.api.v1.reports.create
    """
    try:
        profile, _ = authenticate_request()
        data = frappe.local.form_dict
        result = create_report(user_profile_name=profile.name, data=data)
        return response(data=result, message="Report submitted successfully.", status_code=201)
    except Exception as e:
        return error_response(message=str(e), code="REPORT_SUBMISSION_FAILED")

@frappe.whitelist(allow_guest=True)
def get_my_reports_list(page: int = 1, page_length: int = 20, status: str = None):
    """
    List reports submitted by the authenticated user.
    Route: /api/method/ain_motabaq.api.v1.reports.get_my_reports_list
    """
    try:
        profile, _ = authenticate_request()
        p = page or frappe.form_dict.get("page") or 1
        pl = page_length or frappe.form_dict.get("page_length") or 20
        st = status or frappe.form_dict.get("status")

        result = get_my_reports(user_profile_name=profile.name, page=int(p), page_length=int(pl), status=st)
        return response(data=result, message="Reports retrieved successfully.")
    except Exception as e:
        return error_response(message=str(e), code="REPORTS_RETRIEVAL_FAILED")

@frappe.whitelist(allow_guest=True)
def get_details(report_id: str = None):
    """
    Retrieve details of a report after ownership verification.
    Route: /api/method/ain_motabaq.api.v1.reports.get_details
    """
    try:
        profile, _ = authenticate_request()
        r_id = report_id or frappe.form_dict.get("report_id")
        if not r_id:
            return error_response(message="report_id is required.", code="MISSING_REPORT_ID")

        result = get_report_details(user_profile_name=profile.name, report_id=r_id)
        return response(data=result, message="Report details retrieved.")
    except Exception as e:
        return error_response(message=str(e), code="REPORT_NOT_FOUND")
