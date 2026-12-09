import frappe
from ain_motabaq.services.audit_service import log_event

VALID_COMPLAINT_CATEGORIES = [
    "DEFECTIVE_PRODUCT", "COMMERCIAL_FRAUD", "WARRANTY_DENIAL",
    "POOR_SERVICE", "UNSAFE_PRODUCT", "OTHER"
]

def create_complaint(user_profile_name: str, data: dict) -> dict:
    """
    Submit a consumer complaint on behalf of an authenticated mobile user.
    Server enforces ownership and validation.
    """
    if not user_profile_name:
        frappe.throw(frappe._("User profile is required."), frappe.PermissionError)

    raw_cat = (data.get("complaint_category") or data.get("category") or data.get("complaint_type") or "").strip()
    category_map = {
        "مخالفة مواصفات": "COMMERCIAL_FRAUD",
        "غش تجاري": "COMMERCIAL_FRAUD",
        "منتج معيب": "DEFECTIVE_PRODUCT",
        "رفض الضمان": "WARRANTY_DENIAL",
        "خدمة سيئة": "POOR_SERVICE",
        "منتج غير آمن": "UNSAFE_PRODUCT",
        "أخرى": "OTHER",
        "اخرى": "OTHER",
    }
    category = category_map.get(raw_cat, raw_cat)
    if not category or category not in VALID_COMPLAINT_CATEGORIES:
        category = "OTHER"

    facility_name = (
        data.get("facility_name")
        or data.get("establishment_name")
        or data.get("establishmentName")
        or data.get("store_name")
        or data.get("facility")
        or ""
    ).strip()
    if not facility_name:
        barcode = (data.get("barcode") or data.get("product_barcode") or "").strip()
        if barcode:
            facility_name = f"منشأة باركود {barcode}"
        else:
            frappe.throw(frappe._("Facility or Merchant name is required."), frappe.ValidationError)

    description = (
        data.get("description")
        or data.get("incident_details")
        or data.get("details")
        or data.get("notes")
        or ""
    ).strip()
    if not description:
        frappe.throw(frappe._("Complaint description is required."), frappe.ValidationError)

    # Capture supplementary Version 2 fields without discarding them
    extra_parts = []
    if data.get("invoice_number"):
        extra_parts.append(f"رقم الفاتورة: {str(data.get('invoice_number')).strip()}")
    if data.get("transaction_amount"):
        extra_parts.append(f"مبلغ المعاملة: {str(data.get('transaction_amount')).strip()}")
    if data.get("preferred_resolution"):
        extra_parts.append(f"الحل المفضل للمستهلك: {str(data.get('preferred_resolution')).strip()}")
    if extra_parts:
        description = f"{description}\n\n--- بيانات إضافية للشكوى ---\n" + "\n".join(extra_parts)

    # Duplicate submission prevention (5-minute cooldown on identical submissions)
    from frappe.utils import add_to_date, now_datetime
    five_min_ago = add_to_date(now_datetime(), minutes=-5)
    existing_duplicate = frappe.db.get_value(
        "Ain Motabaq Complaint",
        {
            "user_profile": user_profile_name,
            "complaint_category": category,
            "facility_name": facility_name,
            "creation": [">", five_min_ago],
        },
        "name",
    )
    if existing_duplicate:
        return {
            "success": True,
            "complaint_id": existing_duplicate,
            "status": "SUBMITTED",
            "message": "Complaint already received and pending review.",
            "is_duplicate": True,
        }

    doc = frappe.get_doc({
        "doctype": "Ain Motabaq Complaint",
        "user_profile": user_profile_name,
        "complaint_category": category,
        "facility_name": facility_name,
        "description": description,
        "status": "SUBMITTED",
        "submission_date": frappe.utils.today(),
        "source": "Mobile App",
        "attachment_1": data.get("attachment_1"),
        "attachment_2": data.get("attachment_2")
    })
    doc.flags.ignore_permissions = True
    doc.insert()

    log_event("COMPLAINT_CREATED", user=user_profile_name, reference_doctype="Ain Motabaq Complaint", reference_name=doc.name, details={"category": category, "facility": facility_name})

    return {
        "success": True,
        "complaint_id": doc.name,
        "status": doc.status,
        "creation": str(doc.creation)
    }

def get_my_complaints(user_profile_name: str, page: int = 1, page_length: int = 20, status: str = None) -> dict:
    """
    Retrieve complaints belonging strictly to the authenticated user.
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

    total_count = frappe.db.count("Ain Motabaq Complaint", filters=filters)
    complaints = frappe.get_all(
        "Ain Motabaq Complaint",
        filters=filters,
        fields=[
            "name", "complaint_category", "facility_name",
            "status", "creation", "modified"
        ],
        start=start,
        page_length=page_length,
        order_by="creation desc"
    )

    return {
        "complaints": complaints,
        "total_count": total_count,
        "page": page,
        "page_length": page_length,
        "has_next": (start + len(complaints)) < total_count
    }

def get_complaint_details(user_profile_name: str, complaint_id: str) -> dict:
    """
    Retrieve full details of a specific complaint.
    Enforces strict ownership check (IDOR protection).
    """
    if not complaint_id:
        frappe.throw(frappe._("Complaint ID is required."))

    doc_data = frappe.db.get_value(
        "Ain Motabaq Complaint",
        {"name": complaint_id},
        ["name", "user_profile", "complaint_category", "facility_name", "description",
         "status", "official_resolution", "attachment_1", "attachment_2",
         "creation", "modified"],
        as_dict=True
    )
    if not doc_data:
        frappe.throw(frappe._("Complaint not found."), frappe.DoesNotExistError)

    # Ownership enforcement (Strict IDOR protection)
    if user_profile_name and doc_data["user_profile"] != user_profile_name:
        frappe.throw(frappe._("You are not authorized to view this complaint."), frappe.PermissionError)
    elif not user_profile_name and not (frappe.session.user and ("Ain Motabaq Administrator" in frappe.get_roles() or "System Manager" in frappe.get_roles())):
        frappe.throw(frappe._("You are not authorized to view this complaint."), frappe.PermissionError)

    return doc_data
