# -*- coding: utf-8 -*-
"""
Durable Idempotency Service for Ain Motabaq.
Provides transaction-safe, client-driven idempotency protection for mutating operations
(reports, complaints, file uploads) via Idempotency-Key header.
"""

import hashlib
import json
import uuid
import frappe
from frappe import _
from frappe.utils import add_to_date, now_datetime


class IdempotencyConflictError(frappe.ValidationError):
    http_status_code = 409


class IdempotencyPayloadMismatchError(frappe.ValidationError):
    http_status_code = 422


def get_idempotency_key() -> str:
    """Extracts Idempotency-Key or X-Idempotency-Key header if provided."""
    key = frappe.get_request_header("Idempotency-Key") or frappe.get_request_header("X-Idempotency-Key")
    if key:
        return key.strip()
    return ""


def compute_payload_hash(payload: dict) -> str:
    """Computes deterministic SHA-256 hash of canonical JSON payload."""
    try:
        # Strip transient / transport headers if passed in dict
        clean_payload = {
            k: v for k, v in (payload or {}).items()
            if not k.startswith("cmd") and k not in ("_csrf_token", "csrf_token")
        }
        canonical_json = json.dumps(clean_payload, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()
    except Exception:
        return hashlib.sha256(str(payload).encode("utf-8")).hexdigest()


def execute_idempotent_operation(endpoint: str, user_profile: str, payload: dict, operation_fn, expire_hours: int = 48):
    """
    Executes operation_fn idempotently if Idempotency-Key header is provided.
    If no key is provided, falls back to executing operation_fn directly.
    """
    key = get_idempotency_key()
    if not key:
        # No client idempotency key provided; execute operation directly
        return operation_fn()

    payload_hash = compute_payload_hash(payload)

    # Check for existing idempotency record
    existing = frappe.db.get_value(
        "Ain Motabaq Idempotency Record",
        {"idempotency_key": key},
        ["name", "user_profile", "endpoint", "request_hash", "status", "response_code", "response_doc_id", "response_data", "creation"],
        as_dict=True
    )

    if existing:
        # 1. Enforce user ownership
        if existing.user_profile and user_profile and existing.user_profile != user_profile:
            frappe.throw(_("Idempotency-Key does not belong to the authenticated user."), frappe.PermissionError)

        # 2. Enforce endpoint consistency
        if existing.endpoint != endpoint:
            frappe.throw(_("Idempotency-Key was previously used for a different endpoint."), IdempotencyConflictError)

        # 3. Enforce payload match
        if existing.request_hash != payload_hash:
            frappe.throw(
                _("Idempotency-Key reused with conflicting payload. New requests must use a new key."),
                IdempotencyPayloadMismatchError
            )

        # 4. Handle based on status
        if existing.status == "COMPLETED":
            response_dict = json.loads(existing.response_data) if existing.response_data else {}
            response_dict["is_idempotent_replay"] = True
            if existing.response_doc_id:
                response_dict.setdefault("document_id", existing.response_doc_id)
            return response_dict

        if existing.status == "IN_PROGRESS":
            # Check if stale (older than 3 minutes)
            creation_time = existing.creation
            three_min_ago = add_to_date(now_datetime(), minutes=-3)
            if creation_time and creation_time > three_min_ago:
                frappe.throw(
                    _("A request with this Idempotency-Key is currently in progress. Please retry in a few moments."),
                    IdempotencyConflictError
                )
            # If older than 3 minutes, previous worker likely died; allow retry by deleting or overwriting

    # Create IN_PROGRESS record
    expires_at = add_to_date(now_datetime(), hours=expire_hours)
    
    if existing and existing.status == "IN_PROGRESS":
        record_name = existing.name
        frappe.db.set_value(
            "Ain Motabaq Idempotency Record",
            record_name,
            {
                "status": "IN_PROGRESS",
                "request_hash": payload_hash,
                "expires_at": expires_at,
            }
        )
    else:
        try:
            rec = frappe.get_doc({
                "doctype": "Ain Motabaq Idempotency Record",
                "idempotency_key": key,
                "user_profile": user_profile,
                "endpoint": endpoint,
                "request_hash": payload_hash,
                "status": "IN_PROGRESS",
                "expires_at": expires_at
            })
            rec.flags.ignore_permissions = True
            rec.insert()
            record_name = rec.name
        except frappe.DuplicateEntryError:
            # Concurrent race condition: Another process inserted this idempotency key simultaneously
            frappe.db.rollback()
            existing = frappe.db.get_value(
                "Ain Motabaq Idempotency Record",
                {"idempotency_key": key},
                ["name", "user_profile", "endpoint", "request_hash", "status", "response_code", "response_doc_id", "response_data", "creation"],
                as_dict=True
            )
            if existing:
                if existing.user_profile and user_profile and existing.user_profile != user_profile:
                    frappe.throw(_("Idempotency-Key does not belong to the authenticated user."), frappe.PermissionError)
                if existing.endpoint != endpoint:
                    frappe.throw(_("Idempotency-Key was previously used for a different endpoint."), IdempotencyConflictError)
                if existing.request_hash != payload_hash:
                    frappe.throw(_("Idempotency-Key reused with conflicting payload. New requests must use a new key."), IdempotencyPayloadMismatchError)
                if existing.status == "COMPLETED":
                    response_dict = json.loads(existing.response_data) if existing.response_data else {}
                    response_dict["is_idempotent_replay"] = True
                    if existing.response_doc_id:
                        response_dict.setdefault("document_id", existing.response_doc_id)
                    return response_dict
                if existing.status == "IN_PROGRESS":
                    frappe.throw(_("A request with this Idempotency-Key is currently in progress. Please retry in a few moments."), IdempotencyConflictError)
            record_name = key

    frappe.db.commit()

    # Execute actual business operation
    try:
        result = operation_fn()

        # Extract created document id if available
        doc_id = (
            result.get("report_id") or
            result.get("complaint_id") or
            result.get("file_id") or
            result.get("name") or
            result.get("id") or
            ""
        )

        # Update record to COMPLETED
        frappe.db.set_value(
            "Ain Motabaq Idempotency Record",
            record_name,
            {
                "status": "COMPLETED",
                "response_code": 201,
                "response_doc_id": doc_id,
                "response_data": json.dumps(result, default=str),
            }
        )
        frappe.db.commit()
        return result

    except Exception:
        # Mark as FAILED so subsequent retry can re-attempt
        frappe.db.rollback()
        try:
            frappe.db.set_value(
                "Ain Motabaq Idempotency Record",
                record_name,
                {"status": "FAILED"}
            )
            frappe.db.commit()
        except Exception:
            pass
        raise
