# -*- coding: utf-8 -*-
"""
Ain Motabaq - Secure Attachment Management Service
Enforces strict file type whitelisting, upload size limits, path sanitization,
and ownership checks (IDOR prevention) before attaching to reports or complaints.
"""

import os
import base64
import frappe
from frappe import _
from frappe.utils.file_manager import save_file
from ain_motabaq.api.v1 import response, error_response, extract_param
from ain_motabaq.services.auth_service import authenticate_request

ALLOWED_ATTACHMENT_DOCTYPES = {
    "Ain Motabaq Report",
    "Ain Motabaq Complaint",
    "Ain Motabaq User Profile",
}


def validate_file_content_signature(content: bytes, extension: str) -> bool:
    """
    Validate magic bytes / MIME signatures against claimed file extension.
    Protects against polyglot and extension spoofing attacks.
    """
    if not content:
        return False
    ext = (extension or "").lower().strip()
    if ext in ("jpg", "jpeg"):
        return content.startswith(b"\xff\xd8\xff")
    elif ext == "png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    elif ext == "pdf":
        return content.startswith(b"%PDF-")
    elif ext == "webp":
        return len(content) > 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    return True


@frappe.whitelist(allow_guest=True)
def upload():
    """
    Safely upload an attachment file for mobile reports, complaints, or user profile.
    Supports standard multipart/form-data ('file') and JSON Base64 payload ('file_name', 'content').
    Validates size and extension against Ain Motabaq Settings and enforces ownership.
    Route: /api/method/ain_motabaq.api.v1.files.upload
    """
    try:
        profile, _ = authenticate_request()

        raw_filename = None
        content = None

        if getattr(frappe, "request", None) and getattr(frappe.request, "files", None) and "file" in frappe.request.files:
            uploaded_file = frappe.request.files["file"]
            raw_filename = uploaded_file.filename or "attachment"
            content = uploaded_file.read()
        else:
            b64_content = extract_param("content", "file_content", "file_data")
            raw_filename = extract_param("file_name", "filename", "name")
            if b64_content and raw_filename:
                try:
                    if "," in b64_content:
                        b64_content = b64_content.split(",", 1)[1]
                    content = base64.b64decode(b64_content)
                except Exception:
                    return error_response(message="Invalid base64 file encoding.", code="INVALID_BASE64")
            else:
                return error_response(message="No file provided in request.", code="NO_FILE")

        # Sanitize filename (strip directory traversal characters)
        clean_filename = os.path.basename(raw_filename).replace("\x00", "")

        # 1. Validate file extension against settings
        settings = frappe.get_single("Ain Motabaq Settings")
        allowed_exts = [
            ext.strip().lower()
            for ext in (settings.allowed_file_types or "jpg,jpeg,png,pdf").split(",")
            if ext.strip()
        ]
        file_ext = clean_filename.rsplit(".", 1)[-1].lower() if "." in clean_filename else ""

        if not file_ext or file_ext not in allowed_exts:
            return error_response(
                message=f"File extension '.{file_ext}' is not permitted. Allowed: {', '.join(allowed_exts)}",
                code="INVALID_FILE_TYPE",
                status_code=400,
            )

        if not validate_file_content_signature(content, file_ext):
            return error_response(
                message=f"File content does not match the expected signature for '.{file_ext}'.",
                code="CORRUPT_OR_INVALID_FILE_CONTENT",
                status_code=400,
            )

        # 2. Validate file size
        max_bytes = (settings.max_upload_size_mb or 10) * 1024 * 1024
        if len(content) > max_bytes:
            return error_response(
                message=f"File size exceeds maximum permitted limit of {settings.max_upload_size_mb} MB.",
                code="FILE_TOO_LARGE",
                status_code=413,
            )

        # 3. Determine attachment target with IDOR ownership validation
        target_dt = extract_param("doctype", "attached_to_doctype") or "Ain Motabaq User Profile"
        target_dn = extract_param("docname", "attached_to_name") or profile.name

        if target_dt not in ALLOWED_ATTACHMENT_DOCTYPES:
            return error_response(
                message=f"Cannot attach files to forbidden DocType '{target_dt}'.",
                code="FORBIDDEN_DOCTYPE",
                status_code=403,
            )

        if target_dt == "Ain Motabaq User Profile":
            if target_dn != profile.name:
                return error_response(
                    message="You cannot attach files to another user's profile.",
                    code="IDOR_VIOLATION",
                    status_code=403,
                )
        elif target_dt in ("Ain Motabaq Report", "Ain Motabaq Complaint"):
            if not frappe.db.exists(target_dt, target_dn):
                return error_response(
                    message=f"Target {target_dt} '{target_dn}' does not exist.",
                    code="TARGET_NOT_FOUND",
                    status_code=404,
                )
            doc_owner_profile = frappe.db.get_value(target_dt, target_dn, "user_profile")
            if doc_owner_profile != profile.name:
                return error_response(
                    message=f"You are not authorized to attach files to {target_dt} '{target_dn}'.",
                    code="UNAUTHORIZED_ATTACHMENT",
                    status_code=403,
                )

        # 4. Save file safely with idempotency protection
        import hashlib
        from ain_motabaq.services.idempotency_service import execute_idempotent_operation

        is_priv = int(frappe.form_dict.get("is_private", 1))
        file_payload = {
            "clean_filename": clean_filename,
            "target_doctype": target_dt,
            "target_docname": target_dn,
            "is_private": is_priv,
            "content_hash": hashlib.sha256(content).hexdigest(),
        }

        def _save_and_build():
            file_doc = save_file(
                fname=clean_filename,
                content=content,
                dt=target_dt,
                dn=target_dn,
                is_private=is_priv,
            )
            return {
                "file_url": file_doc.file_url,
                "file_name": file_doc.file_name,
                "attached_to_doctype": target_dt,
                "attached_to_name": target_dn,
                "success": True,
            }

        result = execute_idempotent_operation(
            endpoint="files.upload",
            user_profile=profile.name,
            payload=file_payload,
            operation_fn=_save_and_build,
        )

        return response(
            data=result,
            message="File uploaded and attached successfully.",
            code="FILE_UPLOADED",
            status_code=201,
        )
    except Exception as e:
        status_code = getattr(e, "http_status_code", 400)
        return error_response(message=str(e), code="UPLOAD_FAILED", status_code=status_code)
