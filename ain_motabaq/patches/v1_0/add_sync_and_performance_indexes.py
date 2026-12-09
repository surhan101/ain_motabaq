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
        table_name = f"tab{doctype}"
        if not frappe.db.table_exists(table_name):
            continue

        try:
            existing_indexes = frappe.db.sql(f"SHOW INDEX FROM `{table_name}` WHERE Key_name = %s", (index_name,))
            if not existing_indexes:
                cols_str = ", ".join([f"`{c}`" for c in columns])
                frappe.db.sql(f"ALTER TABLE `{table_name}` ADD INDEX `{index_name}` ({cols_str})")
        except Exception as e:
            frappe.log_error(f"Failed to add index {index_name} on {table_name}: {str(e)}", "Ain Motabaq Migration")
