# -*- coding: utf-8 -*-
"""
Ain Motabaq - Bidirectional Incremental Synchronization Engine
Provides deterministic, cursor-based incremental sync between Farabi backend and Android client.
Authoritative source of truth for reports, complaints, notifications, saved products, and catalog updates.
"""

import json
import frappe
from frappe import _
from frappe.utils import get_datetime, now_datetime
from ain_motabaq.api.v1 import response, error_response, extract_param
from ain_motabaq.services.auth_service import authenticate_request

DEFAULT_SYNC_LIMIT = 50
MAX_SYNC_LIMIT = 100


def _parse_cursor(cursor_str: str):
    """
    Parses continuation cursor in format 'YYYY-MM-DD HH:MM:SS.ffffff::DOCNAME'
    or standard ISO/Frappe datetime string.
    Returns (since_datetime_str, since_name_str).
    """
    if not cursor_str:
        return None, None

    raw = str(cursor_str).strip()
    if not raw:
        return None, None

    if "::" in raw:
        parts = raw.split("::", 1)
        dt_part = parts[0].strip()
        dn_part = parts[1].strip()
        try:
            dt_obj = get_datetime(dt_part)
            if getattr(dt_obj, "tzinfo", None):
                dt_obj = dt_obj.replace(tzinfo=None)
            return dt_obj.strftime("%Y-%m-%d %H:%M:%S.%f"), dn_part
        except Exception:
            return None, None

    try:
        dt_obj = get_datetime(raw)
        if getattr(dt_obj, "tzinfo", None):
            dt_obj = dt_obj.replace(tzinfo=None)
        return dt_obj.strftime("%Y-%m-%d %H:%M:%S.%f"), None
    except Exception:
        return None, None


def _format_cursor(dt_val, name_val: str) -> str:
    """Creates deterministic cursor string from datetime and document identifier."""
    if not dt_val:
        return ""
    dt_str = str(dt_val).strip()
    if name_val:
        return f"{dt_str}::{name_val}"
    return dt_str


@frappe.whitelist(allow_guest=True)
def pull_changes(cursor: str = None, last_sync_timestamp: str = None, limit: int = DEFAULT_SYNC_LIMIT, include_products: bool = True):
    """
    Authoritative incremental synchronization endpoint for mobile client.
    Returns modified reports, complaints, notifications, saved products, and products.
    Enforces strict user data isolation (IDOR protection) and deterministic cursor pagination.

    Route: /api/method/ain_motabaq.api.v1.sync.pull_changes
    """
    try:
        profile, _ = authenticate_request()

        raw_cursor = cursor or last_sync_timestamp or extract_param("cursor", "last_sync_timestamp", "next_cursor", "sync_cursor", "since")
        raw_limit = limit or extract_param("limit", "page_size") or DEFAULT_SYNC_LIMIT
        raw_include_prod = include_products if include_products is not None else extract_param("include_products", "products")

        try:
            page_size = min(int(raw_limit), MAX_SYNC_LIMIT)
        except (ValueError, TypeError):
            page_size = DEFAULT_SYNC_LIMIT

        if isinstance(raw_include_prod, str):
            inc_products = raw_include_prod.lower() in ("true", "1", "yes")
        else:
            inc_products = bool(raw_include_prod)

        since_dt, since_name = _parse_cursor(raw_cursor)
        now_dt = now_datetime()
        server_time_str = now_dt.isoformat()

        # 1. Fetch User Reports (filtered strictly by user_profile)
        reports = _fetch_sync_entity(
            doctype="Ain Motabaq Report",
            user_field="user_profile",
            user_val=profile.name,
            since_dt=since_dt,
            since_name=since_name,
            limit=page_size,
            fields=[
                "name", "report_category", "subject", "description",
                "product_barcode", "product_name", "store_name",
                "location_address", "latitude", "longitude",
                "status", "submission_date", "official_response",
                "attachment_1", "attachment_2", "attachment_3",
                "creation", "modified"
            ]
        )

        # 2. Fetch User Complaints (filtered strictly by user_profile)
        complaints = _fetch_sync_entity(
            doctype="Ain Motabaq Complaint",
            user_field="user_profile",
            user_val=profile.name,
            since_dt=since_dt,
            since_name=since_name,
            limit=page_size,
            fields=[
                "name", "complaint_category", "facility_name",
                "description", "status", "submission_date",
                "official_resolution", "attachment_1", "attachment_2",
                "creation", "modified"
            ]
        )

        # 3. Fetch User Notifications (filtered strictly by user_profile)
        notifications = _fetch_sync_entity(
            doctype="Ain Motabaq Notification",
            user_field="user_profile",
            user_val=profile.name,
            since_dt=since_dt,
            since_name=since_name,
            limit=page_size,
            fields=[
                "name", "notification_type", "title", "body",
                "reference_doctype", "reference_name",
                "is_read", "read_at", "creation", "modified"
            ]
        )

        # 4. Fetch User Saved Products (filtered strictly by user_profile)
        saved_products = _fetch_sync_entity(
            doctype="Ain Motabaq Saved Product",
            user_field="user_profile",
            user_val=profile.name,
            since_dt=since_dt,
            since_name=since_name,
            limit=page_size,
            fields=[
                "name", "product", "barcode", "user_notes",
                "saved_at", "creation", "modified"
            ]
        )

        # 5. Fetch Products Catalog Updates (if requested)
        products = []
        if inc_products:
            products = _fetch_sync_entity(
                doctype="Ain Motabaq Product",
                user_field=None,
                user_val=None,
                since_dt=since_dt,
                since_name=since_name,
                limit=page_size,
                fields=[
                    "name", "barcode", "product_name_ar", "product_name_en",
                    "brand", "manufacturer_name", "country_of_origin",
                    "conformity_status", "standard_specification",
                    "certificate_number", "certificate_issue_date",
                    "certificate_expiry_date", "organization_notes",
                    "description", "image", "is_active",
                    "creation", "modified"
                ],
                extra_filters={"is_active": 1}
            )

        # 6. Evaluate continuation cursor and has_more
        has_more = any(len(items) >= page_size for items in (reports, complaints, notifications, saved_products, products))

        # Determine the maximum modified timestamp across all returned records
        latest_dt = None
        latest_name = None

        all_records = []
        for r in reports:
            all_records.append((r.get("modified"), r.get("id") or r.get("name")))
        for c in complaints:
            all_records.append((c.get("modified"), c.get("id") or c.get("name")))
        for n in notifications:
            all_records.append((n.get("modified"), n.get("id") or n.get("name")))
        for s in saved_products:
            all_records.append((s.get("modified"), s.get("id") or s.get("name")))
        for p in products:
            all_records.append((p.get("modified"), p.get("id") or p.get("name")))

        if all_records:
            all_records.sort(key=lambda item: (str(item[0] or ""), str(item[1] or "")))
            latest_dt, latest_name = all_records[-1]

        if latest_dt:
            next_cursor = _format_cursor(latest_dt, latest_name)
        elif since_dt:
            next_cursor = _format_cursor(since_dt, since_name)
        else:
            next_cursor = _format_cursor(server_time_str, None)

        sync_data = {
            "server_time": server_time_str,
            "next_cursor": next_cursor,
            "has_more": has_more,
            "reports": reports,
            "complaints": complaints,
            "notifications": notifications,
            "saved_products": saved_products,
            "products": products,
            "changes": {
                "reports": reports,
                "complaints": complaints,
                "notifications": notifications,
                "saved_products": saved_products,
                "products": products
            }
        }

        return response(
            data=sync_data,
            message="Changes synchronized successfully.",
            code="SYNC_SUCCESS",
            status_code=200
        )
    except Exception as e:
        status_code = getattr(e, "http_status_code", 400)
        return error_response(
            message=str(e),
            code="SYNC_FAILED",
            status_code=status_code
        )


def _fetch_sync_entity(doctype: str, user_field: str = None, user_val: str = None, since_dt: str = None, since_name: str = None, limit: int = 50, fields: list = None, extra_filters: dict = None) -> list:
    """
    Queries modified documents with deterministic (modified ASC, name ASC) ordering.
    Safely enforces ownership to prevent IDOR data leaks.
    """
    conditions = []
    params = {}

    if user_field and user_val:
        conditions.append(f"`{user_field}` = %(user_val)s")
        params["user_val"] = user_val

    if extra_filters:
        for k, v in extra_filters.items():
            conditions.append(f"`{k}` = %({k})s")
            params[k] = v

    if since_dt:
        if since_name:
            conditions.append("((`modified` > %(since_dt)s) OR (`modified` = %(since_dt)s AND `name` > %(since_name)s))")
            params["since_dt"] = since_dt
            params["since_name"] = since_name
        else:
            conditions.append("`modified` >= %(since_dt)s")
            params["since_dt"] = since_dt

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    select_fields = ", ".join([f"`{f}`" for f in (fields or ["name", "modified", "creation"])])

    query = f"""
        SELECT {select_fields}
        FROM `tab{doctype}`
        {where_clause}
        ORDER BY `modified` ASC, `name` ASC
        LIMIT %(limit)s
    """
    params["limit"] = int(limit)

    rows = frappe.db.sql(query, params, as_dict=True)
    results = []
    for row in rows:
        item = dict(row)
        # Normalize name to id for standard REST/Android consumption while keeping name
        item["id"] = item.get("name")
        for k, v in list(item.items()):
            if hasattr(v, "isoformat"):
                item[k] = v.isoformat()
            elif isinstance(v, bytes):
                item[k] = v.decode("utf-8", errors="ignore")
        results.append(item)

    return results
