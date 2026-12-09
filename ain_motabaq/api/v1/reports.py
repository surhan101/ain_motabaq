import frappe
from ain_motabaq.api.v1 import response, error_response, extract_param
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
            endpoint="reports.create",
            user_profile=profile.name,
            payload=data,
            operation_fn=lambda: create_report(user_profile_name=profile.name, data=data)
        )
        return response(data=result, message="Report submitted successfully.", code="REPORT_CREATED", status_code=201)
    except Exception as e:
        status_code = getattr(e, "http_status_code", 400)
        return error_response(message=str(e), code="REPORT_SUBMISSION_FAILED", status_code=status_code)

@frappe.whitelist(allow_guest=True)
def submit():
    """
    Alias for create() to support standard REST and gateway conventions.
    Route: /api/method/ain_motabaq.api.v1.reports.submit
    """
    return create()

@frappe.whitelist(allow_guest=True)
def get_my_reports_list(page: int = 1, page_length: int = 20, status: str = None):
    """
    List reports submitted by the authenticated user.
    Route: /api/method/ain_motabaq.api.v1.reports.get_my_reports_list
    """
    try:
        profile, _ = authenticate_request()
        p = page or extract_param("page") or 1
        pl = page_length or extract_param("page_length") or 20
        st = status or extract_param("status")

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
        r_id = report_id or extract_param("report_id", "id", "name")
        if not r_id:
            return error_response(message="report_id is required.", code="MISSING_REPORT_ID")

        result = get_report_details(user_profile_name=profile.name, report_id=r_id)
        return response(data=result, message="Report details retrieved.")
    except Exception as e:
        return error_response(message=str(e), code="REPORT_NOT_FOUND")


# Aliases for backwards and flexible client compatibility
list_reports = get_my_reports_list
