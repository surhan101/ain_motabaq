import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime

class AinMotabaqNotification(Document):
    def mark_as_read(self):
        if not self.is_read:
            self.db_set({"is_read": 1, "read_at": now_datetime()})
