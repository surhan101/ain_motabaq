import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime

class AinMotabaqAuditLog(Document):
    def validate(self):
        if not self.timestamp:
            self.timestamp = now_datetime()
