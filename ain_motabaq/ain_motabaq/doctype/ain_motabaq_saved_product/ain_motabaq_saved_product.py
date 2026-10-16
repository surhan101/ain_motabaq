import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime

class AinMotabaqSavedProduct(Document):
    def validate(self):
        if not self.saved_at:
            self.saved_at = now_datetime()
        # Enforce uniqueness per user and product
        existing = frappe.db.exists(
            "Ain Motabaq Saved Product",
            {"user_profile": self.user_profile, "product": self.product, "name": ["!=", self.name or ""]}
        )
        if existing:
            frappe.throw(frappe._("This product is already saved in your favorites."))
