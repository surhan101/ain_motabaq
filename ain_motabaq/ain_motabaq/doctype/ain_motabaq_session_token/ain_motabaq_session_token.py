import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime

class AinMotabaqSessionToken(Document):
    def is_valid(self):
        if self.is_revoked:
            return False
        if self.expires_at and now_datetime() > self.expires_at:
            return False
        return True

    def revoke(self):
        self.db_set("is_revoked", 1)
