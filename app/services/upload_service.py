"""
FIPP 2.0 — Secure File Upload Service.
Validates uploaded complaint attachments against magic bytes, file size,
path traversal, and image stream corruption.

Supports:
- Vercel Blob (`BLOB_READ_WRITE_TOKEN` or Vercel OIDC store binding) in serverless production
- Local filesystem (`UPLOAD_DIR`) in local development and unit test harnesses
"""
import hashlib
import io
import os
import re
import secrets
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from PIL import Image

from app.core.config import UPLOAD_DIR, has_blob_storage, is_vercel_runtime
from app.services.storage_backend import (
    get_blob_meta_db,
    save_blob_meta_db,
    use_database_backend,
)

MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB strict limit (Vercel edge payload limit is 4.5 MB)
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}

# Magic byte signatures
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC_PREFIX = b"\xff\xd8\xff"


class UploadService:
    """Manages secure file validation, sanitization, and persistent object/disk storage."""

    @staticmethod
    def validate_image_bytes(file_bytes: bytes, max_bytes: int = MAX_UPLOAD_BYTES) -> Tuple[bool, Optional[str]]:
        """
        Validates raw file content using size, binary magic bytes signature,
        and image structure parsing.
        """
        if not file_bytes:
            return False, "File is empty (0 bytes)."

        if len(file_bytes) > max_bytes:
            size_mb = len(file_bytes) / (1024 * 1024)
            return False, f"File exceeds maximum 10MB limit (provided {size_mb:.2f} MB)."

        # Binary magic bytes check
        is_png = file_bytes.startswith(PNG_MAGIC)
        is_jpeg = file_bytes.startswith(JPEG_MAGIC_PREFIX)
        if not (is_png or is_jpeg):
            return False, "Invalid image format. Only authentic PNG and JPEG images are allowed."

        # Raster structure verification with Pillow
        try:
            with Image.open(io.BytesIO(file_bytes)) as img:
                img.verify()
        except Exception as exc:
            return False, f"Corrupted or invalid image stream: {exc}"

        return True, None

    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """Sanitizes raw filenames to prevent path traversal, hidden files, and shell characters."""
        if not filename:
            return "attachment.jpg"
        base = os.path.basename(filename).strip().lstrip(".")
        name, ext = os.path.splitext(base)
        ext = ext.lower()
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            ext = ".jpg"
        clean_stem = re.sub(r"[^a-zA-Z0-9_\-]", "_", name)
        clean_stem = re.sub(r"_+", "_", clean_stem).strip("_")
        return f"{clean_stem[:40] or 'photo'}{ext}"

    @staticmethod
    def _media_type_for_filename(filename: str) -> str:
        return "image/png" if filename.lower().endswith(".png") else "image/jpeg"

    @classmethod
    def _upload_to_vercel_blob(
        cls,
        stored_filename: str,
        safe_orig: str,
        file_bytes: bytes,
        sha256: str,
        media_type: str,
    ) -> Dict[str, Any]:
        from vercel.blob.errors import BlobAccessError
        from vercel.blob.sync import put_blob

        blob_pathname = f"fipp-uploads/{stored_filename}"
        explicit_access = os.environ.get("FIPP_BLOB_ACCESS", "").strip().lower()
        if explicit_access in {"private", "public"}:
            candidates = [explicit_access]
        else:
            candidates = ["private", "public"]

        put_res = None
        used_access = candidates[0]
        last_err: Optional[Exception] = None

        for mode in candidates:
            try:
                put_res = put_blob(
                    blob_pathname,
                    file_bytes,
                    access=mode,  # type: ignore[arg-type]
                    content_type=media_type,
                    add_random_suffix=False,
                    allow_overwrite=True,
                )
                used_access = mode
                break
            except BlobAccessError as exc:
                last_err = exc
                continue

        if put_res is None:
            raise RuntimeError(f"Failed to persist file to Vercel Blob storage: {last_err}")

        if use_database_backend():
            save_blob_meta_db(
                stored_filename=stored_filename,
                original_filename=safe_orig,
                blob_pathname=put_res.pathname or blob_pathname,
                blob_url=put_res.url,
                access_mode=used_access,
                sha256=sha256,
                size_bytes=len(file_bytes),
                media_type=media_type,
            )

        return {
            "success": True,
            "stored_filename": stored_filename,
            "original_filename": safe_orig,
            "sha256": sha256,
            "size_bytes": len(file_bytes),
            "storage_path": put_res.url,
            "storage_backend": "vercel_blob",
        }

    @classmethod
    def process_and_save_upload(
        cls,
        file_bytes: bytes,
        original_filename: str,
        token_prefix: str = "CMP-PHOTO",
        upload_dir: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """
        Validates, sanitizes, and persists uploaded image bytes to Vercel Blob
        (when configured) or the secure local uploads directory.
        """
        is_valid, err = cls.validate_image_bytes(file_bytes)
        if not is_valid:
            return {"success": False, "error": err}

        safe_orig = cls.sanitize_filename(original_filename)
        ext = Path(safe_orig).suffix.lower()
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            ext = ".jpg"

        entropy = secrets.token_hex(6)
        clean_token = re.sub(r"[^a-zA-Z0-9_\-]", "", token_prefix or "CMP")
        stored_filename = f"{clean_token}_{entropy}{ext}"
        sha256 = hashlib.sha256(file_bytes).hexdigest()
        media_type = cls._media_type_for_filename(stored_filename)

        if has_blob_storage():
            try:
                return cls._upload_to_vercel_blob(
                    stored_filename=stored_filename,
                    safe_orig=safe_orig,
                    file_bytes=file_bytes,
                    sha256=sha256,
                    media_type=media_type,
                )
            except Exception as exc:
                return {"success": False, "error": str(exc)}

        if is_vercel_runtime():
            return {
                "success": False,
                "error": "Persistent file storage (BLOB_READ_WRITE_TOKEN) is not configured for Vercel deployment.",
            }

        target_dir = Path(upload_dir) if upload_dir is not None else UPLOAD_DIR
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            destination = target_dir / stored_filename
            with open(destination, "wb") as f:
                f.write(file_bytes)
            return {
                "success": True,
                "stored_filename": stored_filename,
                "original_filename": safe_orig,
                "sha256": sha256,
                "size_bytes": len(file_bytes),
                "storage_path": str(destination),
                "storage_backend": "local",
            }
        except Exception as exc:
            return {"success": False, "error": f"Failed to persist file to disk: {exc}"}

    @classmethod
    def get_file_bytes(cls, filename: str, upload_dir: Optional[Path] = None) -> Optional[Tuple[bytes, str]]:
        """
        Retrieves raw attachment bytes and media type from Vercel Blob or local disk.
        Returns None if attachment does not exist cleanly.
        """
        safe_name = Path(filename).name
        if not safe_name or safe_name != filename or ".." in safe_name:
            return None

        media_type = cls._media_type_for_filename(safe_name)

        if has_blob_storage():
            from vercel.blob.errors import BlobNotFoundError
            from vercel.blob.sync import get_blob

            meta = get_blob_meta_db(safe_name) if use_database_backend() else None
            target = meta["blob_url"] if meta and meta.get("blob_url") else f"fipp-uploads/{safe_name}"
            if meta and meta.get("access_mode") in {"private", "public"}:
                modes = [meta["access_mode"]]
            else:
                explicit = os.environ.get("FIPP_BLOB_ACCESS", "").strip().lower()
                modes = [explicit] if explicit in {"private", "public"} else ["private", "public"]

            for mode in modes:
                try:
                    res = get_blob(target, access=mode)  # type: ignore[arg-type]
                    resolved_type = (meta.get("media_type") if meta else None) or media_type
                    return res.body, resolved_type
                except BlobNotFoundError:
                    return None
                except Exception:
                    continue
            return None

        target_dir = Path(upload_dir) if upload_dir is not None else UPLOAD_DIR
        file_path = target_dir / safe_name
        try:
            resolved_root = target_dir.resolve()
            resolved_file = file_path.resolve()
            if resolved_file.is_file() and str(resolved_file).startswith(str(resolved_root)):
                return resolved_file.read_bytes(), media_type
        except OSError:
            return None
        return None

    @classmethod
    def save_file(
        cls,
        file_bytes: bytes,
        original_filename: str,
        token_prefix: str = "CMP-PHOTO",
        upload_dir: Optional[Path] = None,
    ) -> Tuple[str, str, Path]:
        """Convenience helper to persist image file and return (filename, sha256, storage_path_or_url)."""
        res = cls.process_and_save_upload(file_bytes, original_filename, token_prefix, upload_dir=upload_dir)
        if not res["success"]:
            raise ValueError(res.get("error", "Failed to save file."))
        return res["stored_filename"], res["sha256"], Path(res["storage_path"])


upload_service = UploadService()
