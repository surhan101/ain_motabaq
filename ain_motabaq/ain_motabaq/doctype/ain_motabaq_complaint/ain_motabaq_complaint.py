import frappe
from frappe.model.document import Document
from frappe.utils import today

class AinMotabaqComplaint(Document):
    def before_insert(self):
        """
        Lifecycle hook providing smart defaults and hardening for incoming client DTOs.
        Prevents unhandled MandatoryError rejections when client DTOs omit metadata.
        """
        # Normalize status to standard valid value
        if not self.status or self.status in ("Pending", "PENDING", "Pending Review"):
            self.status = "SUBMITTED"

        if not self.complaint_category:
            self.complaint_category = "OTHER"

        if not self.facility_name:
            self.facility_name = "منشأة عامة / متجر غير محدد"

        if self.meta.has_field("submission_date") and not self.get("submission_date"):
            self.submission_date = today()

        if self.meta.has_field("source") and not self.get("source"):
            self.source = "API/Gateway"

    def validate(self):
        if not self.facility_name:
            self.facility_name = "منشأة عامة / متجر غير محدد"
        if not self.description:
            self.description = "شكوى استهلاكية عبر التطبيق"
