import frappe
from ain_motabaq.services.audit_service import log_event

VALID_REPORT_CATEGORIES = [
    "EXPIRED_PRODUCT", "COUNTERFEIT", "NON_CONFORMING",
    "DAMAGED_PACKAGING", "UNAUTHORIZED_FACILITY", "PRICE_FRAUD", "OTHER"
]

def create_report(user_profile_name: str, data: dict) -> dict:
    """
    Submit a violation report on behalf of an authenticated mobile user.
    Server enforces ownership and data integrity.
    """
    if not user_profile_name:
        frappe.throw(frappe._("User profile is required."), frappe.PermissionError)

    raw_cat = (data.get("report_category") or data.get("category") or data.get("report_type") or "").strip()
    report_category_map = {
        "مخالفة مواصفات": "NON_CONFORMING",
        "منتج منتهي الصلاحية": "EXPIRED_PRODUCT",
        "منتج مقلد": "COUNTERFEIT",
        "تغليف تالف": "DAMAGED_PACKAGING",
        "منشأة غير مرخصة": "UNAUTHORIZED_FACILITY",
        "غش في الأسعار": "PRICE_FRAUD",
        "أخرى": "OTHER",
        "اخرى": "OTHER",
    }
    category = report_category_map.get(raw_cat, raw_cat)
    if not category or category not in VALID_REPORT_CATEGORIES:
        category = "OTHER"

    barcode = (data.get("product_barcode") or data.get("barcode") or "").strip()
    subject = (
        data.get("subject")
        or data.get("title")
        or data.get("report_title")
        or (f"بلاغ عن منتج {barcode}" if barcode else "")
        or ""
    ).strip()
    if not subject:
        frappe.throw(frappe._("Report subject is required."), frappe.ValidationError)

    description = (data.get("description") or data.get("details") or data.get("notes") or "").strip()
    if not description:
        frappe.throw(frappe._("Report description is required."), frappe.ValidationError)

    # Duplicate submission prevention (5-minute cooldown on identical reports)
    from frappe.utils import add_to_date, now_datetime
    five_min_ago = add_to_date(now_datetime(), minutes=-5)
    existing_duplicate = frappe.db.get_value(
        "Ain Motabaq Report",
        {
            "user_profile": user_profile_name,
            "report_category": category,
            "subject": subject,
            "creation": [">", five_min_ago],
        },
        "name",
    )
    if existing_duplicate:
        return {
            "success": True,
            "report_id": existing_duplicate,
            "status": "SUBMITTED",
            "submission_date": frappe.utils.today(),
            "source": "Mobile App",
            "message": "Report already received and pending review.",
            "is_duplicate": True,
        }

    doc = frappe.get_doc({
        "doctype": "Ain Motabaq Report",
        "user_profile": user_profile_name,
        "report_category": category,
        "subject": subject,
        "description": description,
        "product_barcode": (data.get("product_barcode") or data.get("barcode") or "").strip(),
        "product_name": (data.get("product_name") or data.get("productName") or "").strip(),
        "store_name": (data.get("store_name") or data.get("establishmentName") or "").strip(),
        "location_address": (data.get("location_address") or data.get("locationAddress") or "").strip(),
        "latitude": float(data.get("latitude")) if data.get("latitude") is not None else None,
        "longitude": float(data.get("longitude")) if data.get("longitude") is not None else None,
        "status": "SUBMITTED",
        "submission_date": frappe.utils.today(),
        "source": "Mobile App",
        "attachment_1": data.get("attachment_1"),
        "attachment_2": data.get("attachment_2"),
        "attachment_3": data.get("attachment_3")
    })
    doc.flags.ignore_permissions = True
    doc.insert()

    log_event("REPORT_CREATED", user=user_profile_name, reference_doctype="Ain Motabaq Report", reference_name=doc.name, details={"category": category, "subject": subject})

    return {
        "success": True,
        "report_id": doc.name,
        "status": doc.status,
        "creation": str(doc.creation)
    }

def get_my_reports(user_profile_name: str, page: int = 1, page_length: int = 20, status: str = None) -> dict:
    """
    Retrieve reports belonging strictly to the authenticated user.
    Protects against IDOR.
    """
    if not user_profile_name:
        frappe.throw(frappe._("Authentication required."), frappe.AuthenticationError)

    page = max(1, int(page))
    page_length = min(50, max(1, int(page_length)))
    start = (page - 1) * page_length

    filters = [["user_profile", "=", user_profile_name]]
    if status:
        filters.append(["status", "=", status])

    total_count = frappe.db.count("Ain Motabaq Report", filters=filters)
    reports = frappe.get_all(
        "Ain Motabaq Report",
        filters=filters,
        fields=[
            "name", "report_category", "subject", "product_name",
            "store_name", "status", "creation", "modified"
        ],
        start=start,
        page_length=page_length,
        order_by="creation desc"
    )

    return {
        "reports": reports,
        "total_count": total_count,
        "page": page,
        "page_length": page_length,
        "has_next": (start + len(reports)) < total_count
    }

def get_report_details(user_profile_name: str, report_id: str) -> dict:
    """
    Retrieve complete details of a specific report.
    Enforces strict ownership check: User A cannot read User B's report.
    """
    if not report_id:
        frappe.throw(frappe._("Report ID is required."))

    doc_data = frappe.db.get_value(
        "Ain Motabaq Report",
        {"name": report_id},
        ["name", "user_profile", "report_category", "subject", "description",
         "product_barcode", "product_name", "store_name", "location_address",
         "latitude", "longitude", "status", "official_response",
         "attachment_1", "attachment_2", "attachment_3", "creation", "modified"],
        as_dict=True
    )
    if not doc_data:
        frappe.throw(frappe._("Report not found."), frappe.DoesNotExistError)

    # Ownership enforcement (Strict IDOR protection)
    if user_profile_name and doc_data["user_profile"] != user_profile_name:
        frappe.throw(frappe._("You are not authorized to view this report."), frappe.PermissionError)
    elif not user_profile_name and not (frappe.session.user and ("Ain Motabaq Administrator" in frappe.get_roles() or "System Manager" in frappe.get_roles())):
        frappe.throw(frappe._("You are not authorized to view this report."), frappe.PermissionError)

    return doc_data
