import frappe
from frappe.utils import now_datetime
from ain_motabaq.api.v1 import response, error_response
from ain_motabaq.services.auth_service import authenticate_request

@frappe.whitelist(allow_guest=True)
def list_saved(page: int = 1, page_length: int = 20):
    """
    List saved products belonging to the authenticated mobile user.
    Route: /api/method/ain_motabaq.api.v1.saved_products.list_saved
    """
    try:
        profile, _ = authenticate_request()
        p = page or frappe.form_dict.get("page") or 1
        pl = page_length or frappe.form_dict.get("page_length") or 20
        start = (int(p) - 1) * int(pl)

        filters = {"user_profile": profile.name}
        total_count = frappe.db.count("Ain Motabaq Saved Product", filters=filters)

        saved_records = frappe.get_all(
            "Ain Motabaq Saved Product",
            filters=filters,
            fields=["name", "product", "barcode", "user_notes", "saved_at"],
            start=start,
            page_length=int(pl),
            order_by="saved_at desc"
        )

        # Enrich with product details
        items = []
        for s in saved_records:
            prod_info = None
            if s.product and frappe.db.exists("Ain Motabaq Product", s.product):
                prod = frappe.get_doc("Ain Motabaq Product", s.product)
                prod_info = {
                    "product_name_ar": prod.product_name_ar,
                    "brand": prod.brand,
                    "conformity_status": prod.conformity_status,
                    "image": prod.image
                }
            items.append({
                "saved_id": s.name,
                "barcode": s.barcode,
                "user_notes": s.user_notes,
                "saved_at": str(s.saved_at),
                "product_details": prod_info
            })

        return response(data={
            "saved_products": items,
            "total_count": total_count,
            "page": int(p),
            "page_length": int(pl),
            "has_next": (start + len(items)) < total_count
        }, message="Saved products retrieved successfully.")
    except Exception as e:
        return error_response(message=str(e), code="SAVED_PRODUCTS_ERROR")

@frappe.whitelist(allow_guest=True)
def add(barcode: str = None, user_notes: str = None):
    """
    Save a product to the user's favorites.
    Route: /api/method/ain_motabaq.api.v1.saved_products.add
    """
    try:
        profile, _ = authenticate_request()
        bcode = barcode or frappe.form_dict.get("barcode") or frappe.form_dict.get("product_barcode")
        notes = user_notes or frappe.form_dict.get("user_notes") or frappe.form_dict.get("notes")

        if not bcode and getattr(frappe.local, "request", None) and frappe.local.request.is_json:
            try:
                body = frappe.local.request.get_json() or {}
                bcode = body.get("barcode") or body.get("product_barcode")
                notes = notes or body.get("user_notes") or body.get("notes")
            except Exception:
                pass

        if not bcode:
            return error_response(message="Barcode is required.", code="MISSING_BARCODE")

        clean_bcode = str(bcode).strip()
        prod_name = frappe.db.get_value("Ain Motabaq Product", {"barcode": clean_bcode}, "name")
        if not prod_name:
            return error_response(message="Product not found in registry.", code="PRODUCT_NOT_FOUND")

        # Check existing
        existing = frappe.db.get_value("Ain Motabaq Saved Product", {"user_profile": profile.name, "product": prod_name}, "name")
        if existing:
            return response(data={"saved_id": existing}, message="Product is already in your favorites.")

        doc = frappe.get_doc({
            "doctype": "Ain Motabaq Saved Product",
            "user_profile": profile.name,
            "product": prod_name,
            "barcode": clean_bcode,
            "user_notes": (notes or "").strip(),
            "saved_at": now_datetime()
        })
        doc.flags.ignore_permissions = True
        doc.insert()

        return response(data={"saved_id": doc.name, "saved_at": str(doc.saved_at)}, message="Product saved successfully.", status_code=201)
    except Exception as e:
        return error_response(message=str(e), code="SAVE_FAILED")

@frappe.whitelist(allow_guest=True)
def remove(barcode: str = None):
    """
    Remove a product from the user's favorites.
    Route: /api/method/ain_motabaq.api.v1.saved_products.remove
    """
    try:
        profile, _ = authenticate_request()
        bcode = barcode or frappe.form_dict.get("barcode") or frappe.form_dict.get("product_barcode")

        if not bcode and getattr(frappe.local, "request", None) and frappe.local.request.is_json:
            try:
                body = frappe.local.request.get_json() or {}
                bcode = body.get("barcode") or body.get("product_barcode")
            except Exception:
                pass
        if not bcode:
            return error_response(message="Barcode is required.", code="MISSING_BARCODE")

        clean_bcode = str(bcode).strip()
        saved_name = frappe.db.get_value("Ain Motabaq Saved Product", {"user_profile": profile.name, "barcode": clean_bcode}, "name")
        if not saved_name:
            # Check by product reference
            prod_name = frappe.db.get_value("Ain Motabaq Product", {"barcode": clean_bcode}, "name")
            if prod_name:
                saved_name = frappe.db.get_value("Ain Motabaq Saved Product", {"user_profile": profile.name, "product": prod_name}, "name")

        if not saved_name:
            return error_response(message="Product not found in favorites.", code="NOT_FOUND_IN_FAVORITES")

        frappe.delete_doc("Ain Motabaq Saved Product", saved_name, ignore_permissions=True)
        return response(data={"removed": True}, message="Product removed from favorites.")
    except Exception as e:
        return error_response(message=str(e), code="REMOVE_FAILED")


# Aliases for backwards and flexible client compatibility
save = add
