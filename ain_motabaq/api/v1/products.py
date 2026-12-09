import frappe
from ain_motabaq.api.v1 import response, error_response
from ain_motabaq.services.product_service import lookup_by_barcode, search_products

def _extract_param(name, *alternatives):
    val = frappe.form_dict.get(name) if getattr(frappe, "form_dict", None) else None
    if val:
        return val
    req = getattr(frappe.local, "request", None)
    if req:
        if getattr(req, "args", None) and req.args.get(name):
            return req.args.get(name)
        if getattr(req, "is_json", False):
            try:
                body = req.get_json()
                if isinstance(body, dict) and body.get(name):
                    return body.get(name)
            except Exception:
                pass
    for alt in alternatives:
        alt_val = _extract_param(alt)
        if alt_val:
            return alt_val
    return None

@frappe.whitelist(allow_guest=True)
def lookup(barcode: str = None):
    """
    Authoritative barcode lookup for product conformity.
    Route: /api/method/ain_motabaq.api.v1.products.lookup
    """
    try:
        code = barcode or _extract_param("barcode", "code", "barcode_number", "product_id", "id")
        if not code:
            return error_response(message="Barcode parameter is required.", code="MISSING_BARCODE")

        clean_code = str(code).strip()
        # If passed an internal document ID rather than raw barcode, resolve barcode
        if frappe.db.exists("Ain Motabaq Product", clean_code):
            resolved_barcode = frappe.db.get_value("Ain Motabaq Product", clean_code, "barcode")
            if resolved_barcode:
                clean_code = resolved_barcode

        result = lookup_by_barcode(clean_code)
        return response(data=result, message="Lookup completed.")
    except Exception as e:
        return error_response(message=str(e), code="LOOKUP_ERROR")

@frappe.whitelist(allow_guest=True)
def search(query: str = None, page: int = 1, page_length: int = 20):
    """
    Search registered products by keyword or barcode.
    Route: /api/method/ain_motabaq.api.v1.products.search
    """
    try:
        q = query or _extract_param("query", "q", "search") or ""
        p = page or _extract_param("page") or 1
        pl = page_length or _extract_param("page_length", "limit") or 20

        result = search_products(query=str(q).strip(), page=int(p), page_length=int(pl))
        return response(data=result, message="Search completed.")
    except Exception as e:
        return error_response(message=str(e), code="SEARCH_ERROR")

@frappe.whitelist(allow_guest=True)
def get_details(barcode: str = None):
    """
    Retrieve full details for a product by barcode.
    Route: /api/method/ain_motabaq.api.v1.products.get_details
    """
    return lookup(barcode=barcode)

@frappe.whitelist(allow_guest=True)
def get_alerts(page: int = 1, page_length: int = 20):
    """
    Retrieve official product recalls, withdrawals, and critical conformity alerts.
    Route: /api/method/ain_motabaq.api.v1.products.get_alerts
    """
    try:
        from ain_motabaq.services.product_service import get_product_alerts
        p = page or _extract_param("page") or 1
        pl = page_length or _extract_param("page_length", "limit") or 20
        result = get_product_alerts(page=int(p), page_length=int(pl))
        return response(data=result, message="Product alerts retrieved successfully.")
    except Exception as e:
        return error_response(message=str(e), code="ALERTS_FETCH_FAILED")
