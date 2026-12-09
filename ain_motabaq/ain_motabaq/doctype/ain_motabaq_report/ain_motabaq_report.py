import frappe
from frappe.model.document import Document
from frappe.utils import today

class AinMotabaqReport(Document):
    def before_insert(self):
        """
        Lifecycle hook providing smart defaults and hardening for incoming client DTOs.
        Prevents unhandled MandatoryError rejections when client DTOs omit metadata.
        """
        # Normalize status to standard valid value
        if not self.status or self.status in ("Pending", "PENDING", "Pending Review"):
            self.status = "SUBMITTED"

        if not self.report_category:
            self.report_category = "OTHER"

        if not self.subject:
            self.subject = "بلاغ مخالفة / Violation Report"

        if self.meta.has_field("submission_date") and not self.get("submission_date"):
            self.submission_date = today()

        if self.meta.has_field("source") and not self.get("source"):
            self.source = "API/Gateway"

    def validate(self):
        if not self.subject:
            self.subject = "بلاغ مخالفة / Violation Report"
        if not self.description:
            self.description = "بلاغ استهلاكي عبر التطبيق"
