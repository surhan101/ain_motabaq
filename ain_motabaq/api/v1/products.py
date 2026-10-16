import frappe
from ain_motabaq.api.v1 import response, error_response
from ain_motabaq.services.product_service import lookup_by_barcode, search_products

@frappe.whitelist(allow_guest=True)
def lookup(barcode: str = None):
    """
    Authoritative barcode lookup for product conformity.
    Route: /api/method/ain_motabaq.api.v1.products.lookup
    """
    try:
        code = barcode or frappe.form_dict.get("barcode")
        if not code:
            return error_response(message="Barcode parameter is required.", code="MISSING_BARCODE")

        result = lookup_by_barcode(code)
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
        q = query or frappe.form_dict.get("query") or ""
        p = page or frappe.form_dict.get("page") or 1
        pl = page_length or frappe.form_dict.get("page_length") or 20

        result = search_products(query=q, page=int(p), page_length=int(pl))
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
