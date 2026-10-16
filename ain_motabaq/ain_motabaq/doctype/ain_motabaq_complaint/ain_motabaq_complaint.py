import frappe
from frappe.model.document import Document

class AinMotabaqComplaint(Document):
    def validate(self):
        if not self.facility_name:
            frappe.throw(frappe._("Facility name is required."))
        if not self.description:
            frappe.throw(frappe._("Description is required."))
