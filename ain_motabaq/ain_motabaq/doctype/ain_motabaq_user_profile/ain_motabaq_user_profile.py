import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime

class AinMotabaqUserProfile(Document):
    def validate(self):
        if self.mobile_number:
            self.mobile_number = self.mobile_number.strip().replace(" ", "").replace("-", "")
            if not self.mobile_number:
                frappe.throw(frappe._("Mobile number cannot be empty."))
        
        if self.phone_verified and not self.phone_verified_at:
            self.phone_verified_at = now_datetime()
            
    def update_last_active(self):
        self.db_set("last_active_at", now_datetime(), update_modified=False)
