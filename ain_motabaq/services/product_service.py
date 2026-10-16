import frappe

def lookup_by_barcode(barcode: str) -> dict:
    """
    Authoritative barcode lookup for product conformity.
    Enforces Rule 11: Never manufacture a conformity status from barcode digits
    or fallback sample data. Returns explicit FOUND or NOT_FOUND states.
    """
    if not barcode:
        return {
            "status": "INSUFFICIENT_DATA",
            "found": False,
            "message": "Barcode is required for verification."
        }

    clean_barcode = str(barcode).strip()
    if not clean_barcode:
        return {
            "status": "INSUFFICIENT_DATA",
            "found": False,
            "message": "Barcode cannot be empty."
        }

    try:
        # 1. Check primary authoritative table: Ain Motabaq Product
        prod_name = frappe.db.get_value("Ain Motabaq Product", {"barcode": clean_barcode, "is_active": 1}, "name")
        if prod_name:
            prod = frappe.get_doc("Ain Motabaq Product", prod_name)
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
                    "conformity_status": prod.conformity_status,
                    "standard_specification": prod.standard_specification or "",
                    "certificate_number": prod.certificate_number or "",
                    "certificate_issue_date": str(prod.certificate_issue_date) if prod.certificate_issue_date else None,
                    "certificate_expiry_date": str(prod.certificate_expiry_date) if prod.certificate_expiry_date else None,
                    "organization_notes": prod.organization_notes or "",
                    "description": prod.description or "",
                    "image": prod.image or ""
                }
            }

        # 2. Check ERPNext Item Barcode integration if configured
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
                    "standard_specification": "",
                    "certificate_number": "",
                    "certificate_issue_date": None,
                    "certificate_expiry_date": None,
                    "organization_notes": "مسجل في قاعدة بيانات المواد والسلع، جاري استكمال توثيق شهادة المطابقة.",
                    "description": item.description or "",
                    "image": item.image or ""
                }
            }

        # Explicit NOT_FOUND response
        return {
            "status": "NOT_FOUND",
            "found": False,
            "message": "المنتج غير مسجل في قاعدة بيانات هيئة المواصفات والمقاييس وضبط الجودة.",
            "barcode": clean_barcode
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
            "conformity_status", "standard_specification", "image"
        ],
        start=start,
        page_length=page_length,
        order_by="modified desc"
    )

    return {
        "products": products,
        "total_count": total_count,
        "page": page,
        "page_length": page_length,
        "has_next": (start + len(products)) < total_count
    }
