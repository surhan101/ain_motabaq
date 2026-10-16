import frappe
from frappe.utils.file_manager import save_file
from ain_motabaq.api.v1 import response, error_response
from ain_motabaq.services.auth_service import authenticate_request

@frappe.whitelist(allow_guest=True)
def upload():
    """
    Safely upload an attachment file for mobile reports and complaints.
    Validates size and MIME/extension against Ain Motabaq Settings.
    Route: /api/method/ain_motabaq.api.v1.files.upload
    """
    try:
        profile, _ = authenticate_request()

        if "file" not in frappe.request.files:
            return error_response(message="No file provided in request.", code="NO_FILE")

        uploaded_file = frappe.request.files["file"]
        filename = uploaded_file.filename

        # Validate extension
        settings = frappe.get_single("Ain Motabaq Settings")
        allowed_exts = [ext.strip().lower() for ext in (settings.allowed_file_types or "jpg,jpeg,png,pdf").split(",")]
        file_ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

        if file_ext not in allowed_exts:
            return error_response(
                message=f"File extension '.{file_ext}' is not permitted. Allowed: {', '.join(allowed_exts)}",
                code="INVALID_FILE_TYPE"
            )

        content = uploaded_file.read()
        max_bytes = (settings.max_upload_size_mb or 10) * 1024 * 1024
        if len(content) > max_bytes:
            return error_response(
                message=f"File size exceeds maximum permitted limit of {settings.max_upload_size_mb} MB.",
                code="FILE_TOO_LARGE"
            )

        # Save using Frappe File manager
        file_doc = save_file(
            fname=filename,
            content=content,
            dt="Ain Motabaq User Profile",
            dn=profile.name,
            is_private=0
        )

        return response(
            data={"file_url": file_doc.file_url, "file_name": file_doc.file_name},
            message="File uploaded successfully.",
            status_code=201
        )
    except Exception as e:
        return error_response(message=str(e), code="UPLOAD_FAILED")
