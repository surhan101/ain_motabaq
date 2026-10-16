import frappe
from frappe.model.document import Document

class AinMotabaqSettings(Document):
    def validate(self):
        if self.max_upload_size_mb and self.max_upload_size_mb < 1:
            frappe.throw(frappe._("Max upload size must be at least 1 MB."))
