import frappe
from frappe.model.document import Document

class AinMotabaqProduct(Document):
    def validate(self):
        if self.barcode:
            self.barcode = self.barcode.strip()
            if not self.barcode:
                frappe.throw(frappe._("Barcode cannot be empty."))
        if self.certificate_issue_date and self.certificate_expiry_date:
            if self.certificate_expiry_date < self.certificate_issue_date:
                frappe.throw(frappe._("Certificate expiry date cannot be before issue date."))
