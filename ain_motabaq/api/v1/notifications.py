import frappe
from frappe.utils import now_datetime
from ain_motabaq.api.v1 import response, error_response
from ain_motabaq.services.auth_service import authenticate_request

@frappe.whitelist(allow_guest=True)
def list_notifications(page: int = 1, page_length: int = 20):
    """
    List notifications directed to the authenticated user.
    Route: /api/method/ain_motabaq.api.v1.notifications.list_notifications
    """
    try:
        profile, _ = authenticate_request()
        p = page or frappe.form_dict.get("page") or 1
        pl = page_length or frappe.form_dict.get("page_length") or 20
        start = (int(p) - 1) * int(pl)

        filters = {"user_profile": profile.name}
        total_count = frappe.db.count("Ain Motabaq Notification", filters=filters)
        unread_count = frappe.db.count("Ain Motabaq Notification", filters={"user_profile": profile.name, "is_read": 0})

        notifications = frappe.get_all(
            "Ain Motabaq Notification",
            filters=filters,
            fields=["name", "notification_type", "title", "body", "reference_doctype", "reference_name", "is_read", "read_at", "creation"],
            start=start,
            page_length=int(pl),
            order_by="creation desc"
        )

        return response(data={
            "notifications": notifications,
            "total_count": total_count,
            "unread_count": unread_count,
            "page": int(p),
            "page_length": int(pl),
            "has_next": (start + len(notifications)) < total_count
        }, message="Notifications retrieved successfully.")
    except Exception as e:
        return error_response(message=str(e), code="NOTIFICATIONS_ERROR")

@frappe.whitelist(allow_guest=True)
def mark_read(notification_id: str = None, mark_all: bool = False):
    """
    Mark one or all notifications as read for the user.
    Route: /api/method/ain_motabaq.api.v1.notifications.mark_read
    """
    try:
        profile, _ = authenticate_request()
        n_id = notification_id or frappe.form_dict.get("notification_id")
        all_flag = mark_all or frappe.form_dict.get("mark_all")

        now = now_datetime()
        if all_flag and (all_flag == "1" or all_flag is True or str(all_flag).lower() == "true"):
            unread = frappe.get_all("Ain Motabaq Notification", filters={"user_profile": profile.name, "is_read": 0}, pluck="name")
            for u in unread:
                frappe.db.set_value("Ain Motabaq Notification", u, {"is_read": 1, "read_at": now})
            return response(data={"updated_count": len(unread)}, message="All notifications marked as read.")

        if not n_id:
            return error_response(message="notification_id is required unless mark_all is true.", code="MISSING_ID")

        doc_data = frappe.db.get_value("Ain Motabaq Notification", {"name": n_id}, ["name", "user_profile"], as_dict=True)
        if not doc_data or doc_data["user_profile"] != profile.name:
            return error_response(message="Notification not found.", code="NOT_FOUND")

        frappe.db.set_value("Ain Motabaq Notification", n_id, {"is_read": 1, "read_at": now})
        return response(data={"notification_id": n_id, "is_read": 1}, message="Notification marked as read.")
    except Exception as e:
        return error_response(message=str(e), code="MARK_READ_FAILED")
