# -*- coding: utf-8 -*-
"""
Ain Motabaq - Authoritative Product Conformity Service
Enforces strict product status classification:
CONFORMING, EXPIRED, NON_CONFORMING, UNDER_INSPECTION, WITHDRAWN, NOT_REGISTERED.
Never manufactures synthetic conformity from barcode digits or fallback data.
"""

import re
import frappe
from frappe.utils import get_datetime, now_datetime


def normalize_barcode(barcode: str) -> tuple[str, bool, str]:
    """
    Normalizes barcode and validates check digits where applicable.
    Returns (cleaned_barcode, is_valid, error_reason).
    """
    if not barcode:
        return "", False, "Barcode is empty or not provided."

    clean = re.sub(r"[\s\-_]", "", str(barcode)).strip()
    if not clean:
        return "", False, "Barcode cannot be empty."

    # Validate standard numeric barcodes (GTIN-8, UPC-12, EAN-13, GTIN-14)
    if clean.isdigit() and len(clean) in (8, 12, 13, 14):
        check_passed = validate_gtin_checksum(clean)
        if not check_passed:
            return clean, False, "Invalid barcode check digit (checksum error)."

    return clean, True, ""


def validate_gtin_checksum(barcode_str: str) -> bool:
    """
    Standard Modulo 10 algorithm for GTIN / EAN / UPC checksum verification.
    """
    try:
        digits = [int(c) for c in barcode_str]
        data, check = digits[:-1], digits[-1]
        # Alternate weights: 3, 1 from right to left
        weights = [3 if i % 2 == 0 else 1 for i in range(len(data))]
        weights.reverse()
        total = sum(d * w for d, w in zip(data, weights))
        calculated = (10 - (total % 10)) % 10
        return calculated == check
    except Exception:
        return False


def determine_conformity_status(prod) -> tuple[str, bool, str]:
    """
    Evaluates definitive product conformity status distinguishing:
    1. WITHDRAWN: Product recalled/banned from circulation.
    2. NON_CONFORMING: Product officially declared non-compliant.
    3. UNDER_INSPECTION: Product registered or undergoing lab testing (never conforming).
    4. EXPIRED: Certificate expired (was conforming, but validity elapsed).
    5. CONFORMING: Currently valid conformity certificate and standard.
    6. NOT_REGISTERED: Unknown product.

    Returns (status_code, is_conforming, status_label_ar).
    """
    raw_status = (getattr(prod, "conformity_status", "") or "UNDER_INSPECTION").upper()

    if raw_status == "WITHDRAWN":
        return "WITHDRAWN", False, "مسحوب / محظور من الأسواق"

    if raw_status == "NON_CONFORMING":
        return "NON_CONFORMING", False, "غير مطابق للمواصفات القياسية"

    if raw_status == "UNDER_INSPECTION":
        return "UNDER_INSPECTION", False, "قيد الفحص والتحقق المخبري"

    if raw_status == "NOT_REGISTERED":
        return "NOT_REGISTERED", False, "غير مسجل في قاعدة البيانات"

    if raw_status == "CONFORMING":
        # Check certificate expiration
        expiry_date = getattr(prod, "certificate_expiry_date", None)
        if expiry_date:
            try:
                exp_dt = get_datetime(expiry_date).date()
                curr_dt = now_datetime().date()
                if exp_dt < curr_dt:
                    return "EXPIRED", False, "شهادة المطابقة منتهية الصلاحية"
            except Exception:
                pass

        return "CONFORMING", True, "مطابق للمواصفات القياسية المعتمدة"

    return "UNDER_INSPECTION", False, "قيد الفحص والتحقق"


def lookup_by_barcode(barcode: str) -> dict:
    """
    Authoritative barcode lookup for product conformity.
    Enforces Rule 11: Never manufacture a conformity status from barcode digits
    or fallback sample data. Returns explicit FOUND or NOT_FOUND states.
    """
    clean_barcode, is_valid, error_msg = normalize_barcode(barcode)
    if not clean_barcode:
        return {
            "status": "INSUFFICIENT_DATA",
            "found": False,
            "message": error_msg or "Barcode is required for verification."
        }

    try:
        # 1. Check primary authoritative table: Ain Motabaq Product
        prod_name = frappe.db.get_value("Ain Motabaq Product", {"barcode": clean_barcode, "is_active": 1}, "name")
        if prod_name:
            prod = frappe.get_doc("Ain Motabaq Product", prod_name)
            status_code, is_conforming, label_ar = determine_conformity_status(prod)

            return {
                "status": "FOUND",
                "found": True,
                "product": {
                    "barcode": prod.barcode,
                    "product_name_ar": prod.product_name_ar,
                    "product_name_en": prod.product_name_en or "",
                    "brand": prod.brand or "",
                    "manufacturer_name": prod.manufacturer_name or "",
                    "country_of_origin": prod.country_of_origin or "",
                    "conformity_status": status_code,
                    "is_conforming": is_conforming,
                    "status_label_ar": label_ar,
                    "standard_specification": prod.standard_specification or "",
                    "certificate_number": prod.certificate_number or "",
                    "certificate_issue_date": str(prod.certificate_issue_date) if prod.certificate_issue_date else None,
                    "certificate_expiry_date": str(prod.certificate_expiry_date) if prod.certificate_expiry_date else None,
                    "organization_notes": prod.organization_notes or "",
                    "description": prod.description or "",
                    "image": prod.image or ""
                }
            }

        # 2. Check ERPNext Item Barcode integration if ERPNext is installed
        if frappe.db.exists("DocType", "Item Barcode") and frappe.db.exists("DocType", "Item"):
            item_barcode = frappe.db.get_value("Item Barcode", {"barcode": clean_barcode}, "parent")
            if item_barcode:
                item = frappe.get_doc("Item", item_barcode)
                return {
                    "status": "FOUND",
                    "found": True,
                    "product": {
                        "barcode": clean_barcode,
                        "product_name_ar": item.item_name,
                        "product_name_en": item.item_code,
                        "brand": getattr(item, "brand", "") or "",
                        "manufacturer_name": getattr(item, "manufacturer", "") or "",
                        "country_of_origin": getattr(item, "country_of_origin", "") or "",
                        "conformity_status": "UNDER_INSPECTION",
                        "is_conforming": False,
                        "status_label_ar": "قيد الفحص واستكمال المطابقة",
                        "standard_specification": "",
                        "certificate_number": "",
                        "certificate_issue_date": None,
                        "certificate_expiry_date": None,
                        "organization_notes": "مسجل في قاعدة بيانات السلع، جاري استكمال توثيق شهادة المطابقة.",
                        "description": item.description or "",
                        "image": item.image or ""
                    }
                }

        # Explicit NOT_FOUND response
        return {
            "status": "NOT_FOUND",
            "found": False,
            "message": "المنتج غير مسجل في قاعدة بيانات هيئة المواصفات والمقاييس وضبط الجودة.",
            "barcode": clean_barcode,
            "conformity_status": "NOT_REGISTERED",
            "is_conforming": False
        }

    except Exception as e:
        frappe.log_error(f"Error during barcode lookup: {str(e)}", "Ain Motabaq Lookup Error")
        return {
            "status": "VERIFICATION_UNAVAILABLE",
            "found": False,
            "message": "خدمة التحقق غير متاحة مؤقتاً، يرجى المحاولة لاحقاً."
        }


def search_products(query: str, page: int = 1, page_length: int = 20) -> dict:
    """
    Search registered products by name, brand, or barcode with pagination.
    """
    query = (query or "").strip()
    page = max(1, int(page))
    page_length = min(50, max(1, int(page_length)))
    start = (page - 1) * page_length

    filters = [["is_active", "=", 1]]
    or_filters = []
    if query:
        or_filters = [
            ["product_name_ar", "like", f"%{query}%"],
            ["product_name_en", "like", f"%{query}%"],
            ["brand", "like", f"%{query}%"],
            ["barcode", "like", f"%{query}%"]
        ]

    matching_items = frappe.get_all("Ain Motabaq Product", filters=filters, or_filters=or_filters if or_filters else None, pluck="name")
    total_count = len(matching_items)
    products = frappe.get_all(
        "Ain Motabaq Product",
        filters=filters,
        or_filters=or_filters if or_filters else None,
        fields=[
            "barcode", "product_name_ar", "product_name_en", "brand",
            "conformity_status", "certificate_expiry_date", "standard_specification", "image"
        ],
        start=start,
        page_length=page_length,
        order_by="modified desc"
    )

    # Decorate items with calculated status (e.g. EXPIRED if certificate date has passed)
    for p in products:
        status_code, is_conforming, label_ar = determine_conformity_status(frappe._dict(p))
        p["conformity_status"] = status_code
        p["is_conforming"] = is_conforming
        p["status_label_ar"] = label_ar

    return {
        "products": products,
        "total_count": total_count,
        "page": page,
        "page_length": page_length,
        "has_next": (start + len(products)) < total_count
    }


def get_product_alerts(page: int = 1, page_length: int = 20) -> dict:
    """
    Retrieve active product warnings, bans, and recalls for consumer protection.
    """
    page = max(1, int(page))
    page_length = min(50, max(1, int(page_length)))
    start = (page - 1) * page_length

    # Retrieve products officially withdrawn or non-conforming
    filters = [
        ["is_active", "=", 1],
        ["conformity_status", "in", ["WITHDRAWN", "NON_CONFORMING"]]
    ]

    total_count = frappe.db.count("Ain Motabaq Product", filters=filters)
    alerts = frappe.get_all(
        "Ain Motabaq Product",
        filters=filters,
        fields=[
            "barcode", "product_name_ar", "product_name_en", "brand",
            "conformity_status", "organization_notes", "image", "modified"
        ],
        start=start,
        page_length=page_length,
        order_by="modified desc"
    )

    for a in alerts:
        a["alert_type"] = "PRODUCT_RECALL" if a["conformity_status"] == "WITHDRAWN" else "NON_COMPLIANT_WARNING"
        a["severity"] = "CRITICAL" if a["conformity_status"] == "WITHDRAWN" else "HIGH"

    return {
        "alerts": alerts,
        "total_count": total_count,
        "page": page,
        "page_length": page_length,
        "has_next": (start + len(alerts)) < total_count
    }
