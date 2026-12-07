"""
FIPP 2.0 — Secure File Upload API Routes.
Validates uploaded complaint attachments against binary magic bytes (PNG/JPEG),
Pillow raster corruption checks, 10MB size limit, and path traversal vulnerabilities.
Serves stored attachments after strict authentication and student ownership verification.
"""
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status

from app.api.deps import get_current_user
from app.core.config import UPLOAD_DIR as _DEFAULT_UPLOAD_DIR
from app.services.complaint_service import complaint_service
from app.services.upload_service import upload_service

UPLOAD_DIR = _DEFAULT_UPLOAD_DIR
router = APIRouter(prefix="/api/uploads", tags=["Uploads"])


@router.post("/photo")
async def upload_complaint_photo(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    """
    Validates and securely persists a complaint photo attachment.
    Enforces authentic PNG/JPEG magic bytes, raster structure checks, and 10MB limit.
    """
    content = await file.read()

    is_valid, error_msg = upload_service.validate_image_bytes(content)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_msg or "Uploaded file failed security validation.",
        )

    override_dir = UPLOAD_DIR if UPLOAD_DIR != _DEFAULT_UPLOAD_DIR else None
    try:
        filename, sha256_hash, _ = upload_service.save_file(
            content,
            file.filename or "attachment.jpg",
            upload_dir=override_dir,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        )

    return {
        "success": True,
        "original_filename": file.filename,
        "stored_filename": filename,
        "sha256": sha256_hash,
        "size_bytes": len(content),
        "message": "Photo attachment verified and stored securely.",
    }


@router.get("/{filename}")
def get_uploaded_photo(
    filename: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Retrieves an authenticated attachment file safely from Vercel Blob or local disk,
    preventing directory traversal and enforcing student ownership isolation.
    """
    safe_name = Path(filename).name
    if not safe_name or safe_name != filename or ".." in safe_name:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested attachment does not exist.",
        )

    # Enforce ownership boundary for student callers BEFORE reading attachment bytes
    if current_user.get("role") != "admin":
        records = complaint_service._load_records()
        matching = [r for r in records if r.get("photo_stored_filename") == safe_name]
        if matching:
            is_owner = any(r.get("student_id") == current_user.get("id") for r in matching)
            if not is_owner:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access forbidden: You do not own this complaint attachment.",
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: Attachment is not linked to an accessible complaint record.",
            )

    override_dir = UPLOAD_DIR if UPLOAD_DIR != _DEFAULT_UPLOAD_DIR else None
    loaded = upload_service.get_file_bytes(safe_name, upload_dir=override_dir)
    if loaded is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested attachment does not exist.",
        )

    raw_bytes, media_type = loaded
    return Response(content=raw_bytes, media_type=media_type)
