# -*- coding: utf-8 -*-
import frappe

def execute():
    """
    Add composite indexes for incremental synchronization and direct mobile API queries.
    Safely checks index existence before creating to prevent duplicate index errors.
    Non-destructive migration patch.
    """
    indexes = [
        ("Ain Motabaq Report", "idx_report_user_modified", ["user_profile", "modified"]),
        ("Ain Motabaq Complaint", "idx_complaint_user_modified", ["user_profile", "modified"]),
        ("Ain Motabaq Notification", "idx_notif_user_modified", ["user_profile", "modified"]),
        ("Ain Motabaq Saved Product", "idx_saved_user_modified", ["user_profile", "modified"]),
        ("Ain Motabaq Product", "idx_prod_active_modified", ["is_active", "modified"]),
    ]

    for doctype, index_name, columns in indexes:
        if not frappe.db.table_exists(doctype):
            continue

        try:
            # Uses Frappe's cross-database API (supports MariaDB, PostgreSQL, and SQLite)
            frappe.db.add_index(doctype, columns, index_name=index_name)
        except Exception as e:
            frappe.log_error(f"Failed to add index {index_name} on {doctype}: {str(e)}", "Ain Motabaq Migration")
