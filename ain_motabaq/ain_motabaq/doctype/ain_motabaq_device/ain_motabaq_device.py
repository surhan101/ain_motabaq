import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime

class AinMotabaqDevice(Document):
    def validate(self):
        if not self.last_registered_at:
            self.last_registered_at = now_datetime()
