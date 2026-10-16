import frappe
from frappe.model.document import Document

class AinMotabaqReport(Document):
    def validate(self):
        if not self.subject:
            frappe.throw(frappe._("Subject is required."))
        if not self.description:
            frappe.throw(frappe._("Description is required."))
