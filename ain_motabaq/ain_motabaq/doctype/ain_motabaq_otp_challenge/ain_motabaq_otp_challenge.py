import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime

class AinMotabaqOTPChallenge(Document):
    def is_valid(self):
        if self.is_consumed:
            return False
        if self.attempts_count >= 3:
            return False
        if self.expires_at and now_datetime() > self.expires_at:
            return False
        return True

    def mark_consumed(self):
        self.db_set("is_consumed", 1)

    def record_attempt(self):
        self.db_set("attempts_count", self.attempts_count + 1)
