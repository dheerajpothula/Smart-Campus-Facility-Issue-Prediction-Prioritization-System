"""
FIPP 2.0 — Idempotent Persistent Storage Migration CLI.

Supports read-only pre-migration auditing (--dry-run), SHA-256 verified backups
(--backup / --backup-dir), and idempotent migration of local JSON records and
uploaded image attachments into the configured PostgreSQL database (`POSTGRES_URL` /
`FIPP_DATABASE_URL`) and Vercel Blob store (`BLOB_READ_WRITE_TOKEN`) without
mutating local source files or overwriting newer production records.

Usage:
    python -m app.migrate_storage --dry-run
    python -m app.migrate_storage --backup
    python -m app.migrate_storage --backup --dry-run
    python -m app.migrate_storage --backup-dir ./path/to/backup
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import String

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.config import (  # noqa: E402
    ADMIN_ACCOUNTS_FILE,
    CAMPUS_BLOCKS_OVERRIDE_FILE,
    PRIMARY_JSON_DATA_FILE,
    SMART_CAMPUS_DIR,
    STUDENT_REGISTRY_FILE,
    UPLOAD_DIR,
    has_blob_storage,
)
from app.models.db_models import (  # noqa: E402
    ComplaintModel,
    StudentRegistryModel,
    UploadedBlobModel,
)
from app.services.storage_backend import (  # noqa: E402
    _complaint_dict_to_kwargs,
    _get_engine_and_session,
    get_blob_meta_db,
    is_token_revoked_db,
    load_admin_store_db,
    load_blocks_db,
    load_complaints_db,
    load_students_db,
    revoke_token_db,
    save_admin_store_db,
    save_blob_meta_db,
    save_blocks_db,
    save_complaints_db,
    upsert_student_db,
    use_database_backend,
)
from app.services.upload_service import ALLOWED_IMAGE_EXTENSIONS, UploadService  # noqa: E402

VERCEL_EDGE_PAYLOAD_LIMIT_BYTES = int(4.5 * 1024 * 1024)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _resolve_store_paths(
    complaints_file: Optional[Path] = None,
    admin_file: Optional[Path] = None,
    students_file: Optional[Path] = None,
    revoked_file: Optional[Path] = None,
    blocks_file: Optional[Path] = None,
    uploads_dir: Optional[Path] = None,
) -> Tuple[Path, Path, Path, Path, Path, Path]:
    c_path = Path(complaints_file) if complaints_file else PRIMARY_JSON_DATA_FILE
    a_path = Path(admin_file) if admin_file else ADMIN_ACCOUNTS_FILE
    s_path = Path(students_file) if students_file else STUDENT_REGISTRY_FILE
    r_path = Path(revoked_file) if revoked_file else (SMART_CAMPUS_DIR / "data" / "processed" / "revoked_tokens.json")
    b_path = Path(blocks_file) if blocks_file else CAMPUS_BLOCKS_OVERRIDE_FILE
    u_dir = Path(uploads_dir) if uploads_dir else UPLOAD_DIR
    return c_path, a_path, s_path, r_path, b_path, u_dir


def _check_varchar_bounds(model_cls: Any, kwargs: Dict[str, Any], label: str) -> List[str]:
    """Verifies string values fit PostgreSQL String(N) constraints before migration."""
    errors: List[str] = []
    for col in model_cls.__table__.columns:
        if isinstance(col.type, String) and col.type.length:
            val = kwargs.get(col.name)
            if isinstance(val, str) and len(val) > col.type.length:
                errors.append(
                    f"{label}.{col.name} length {len(val)} exceeds VARCHAR({col.type.length})"
                )
    return errors


def inspect_source_stores(
    complaints_file: Optional[Path] = None,
    admin_file: Optional[Path] = None,
    students_file: Optional[Path] = None,
    revoked_file: Optional[Path] = None,
    blocks_file: Optional[Path] = None,
    uploads_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Performs read-only inspection of source JSON stores, upload files, and
    PostgreSQL / Vercel Blob migration compatibility.
    """
    c_path, a_path, s_path, r_path, b_path, u_dir = _resolve_store_paths(
        complaints_file, admin_file, students_file, revoked_file, blocks_file, uploads_dir
    )

    schema_errors: List[str] = []
    warnings: List[str] = []

    # 1. Complaints
    complaints_data: List[Dict[str, Any]] = []
    if c_path.is_file():
        raw_c = json.loads(c_path.read_text(encoding="utf-8"))
        if not isinstance(raw_c, list):
            schema_errors.append("complaints.json root is not a JSON array.")
        else:
            complaints_data = raw_c

    complaint_ids: List[str] = []
    referenced_photos: List[str] = []
    for idx, rec in enumerate(complaints_data):
        if not isinstance(rec, dict):
            schema_errors.append(f"Complaint entry #{idx} is not an object.")
            continue
        cid = str(rec.get("complaint_id", "")).strip()
        if not cid:
            schema_errors.append(f"Complaint entry #{idx} is missing complaint_id.")
            continue
        complaint_ids.append(cid)
        try:
            kwargs = _complaint_dict_to_kwargs(rec)
            json.dumps(kwargs.get("record_json"), ensure_ascii=False)
            schema_errors.extend(_check_varchar_bounds(ComplaintModel, kwargs, f"complaint[{cid}]"))
        except Exception as exc:
            schema_errors.append(f"complaint[{cid}] failed ORM serialization check: {exc}")

        photo_fname = rec.get("photo_stored_filename")
        if isinstance(photo_fname, str) and photo_fname.strip():
            referenced_photos.append(photo_fname.strip())

    # 2. Admin account store
    admin_bootstrapped = False
    admin_accounts_count = 0
    if a_path.is_file():
        raw_a = json.loads(a_path.read_text(encoding="utf-8"))
        if not isinstance(raw_a, dict):
            schema_errors.append("admin_accounts.json root is not a JSON object.")
        else:
            admin_bootstrapped = bool(raw_a.get("bootstrapped"))
            accts = raw_a.get("accounts")
            if isinstance(accts, list):
                admin_accounts_count = len(accts)
            elif isinstance(accts, dict):
                admin_accounts_count = len(accts)

    # 3. Student registry
    students_data: List[Dict[str, Any]] = []
    if s_path.is_file():
        raw_s = json.loads(s_path.read_text(encoding="utf-8"))
        if not isinstance(raw_s, list):
            schema_errors.append("student_registry.json root is not a JSON array.")
        else:
            students_data = raw_s

    student_ids: List[str] = []
    for idx, s in enumerate(students_data):
        if not isinstance(s, dict):
            schema_errors.append(f"Student entry #{idx} is not an object.")
            continue
        sid = str(s.get("student_id", "")).strip()
        if not sid:
            schema_errors.append(f"Student entry #{idx} missing student_id.")
            continue
        student_ids.append(sid)
        schema_errors.extend(
            _check_varchar_bounds(
                StudentRegistryModel,
                {
                    "student_id": sid,
                    "name": str(s.get("name", "")),
                    "normalized_name": str(s.get("normalized_name", "")),
                    "block": s.get("block"),
                    "room_number": s.get("room_number"),
                    "registration_source": str(s.get("registration_source", "self_registered")),
                    "identity_verification": str(s.get("identity_verification", "self_declared_unverified")),
                },
                f"student[{sid}]",
            )
        )

    # 4. Revoked tokens
    revoked_count = 0
    if r_path.is_file():
        raw_r = json.loads(r_path.read_text(encoding="utf-8"))
        if isinstance(raw_r, list):
            revoked_count = len([t for t in raw_r if isinstance(t, str) and t])

    # 5. Campus blocks override
    blocks_override_count: Optional[int] = None
    if b_path.is_file():
        raw_b = json.loads(b_path.read_text(encoding="utf-8"))
        if isinstance(raw_b, list):
            blocks_override_count = len(raw_b)

    # 6. Upload attachments inspection
    upload_files: List[Path] = []
    if u_dir.is_dir():
        upload_files = sorted(
            [
                p
                for p in u_dir.iterdir()
                if p.is_file() and p.name != ".gitkeep" and p.suffix.lower() in ALLOWED_IMAGE_EXTENSIONS
            ]
        )

    upload_names = {p.name for p in upload_files}
    missing_referenced = [fname for fname in referenced_photos if fname not in upload_names]
    invalid_uploads: List[Dict[str, str]] = []
    total_upload_bytes = 0
    max_upload_bytes = 0
    over_edge_limit = 0
    extensions_seen = sorted({p.suffix.lower() for p in upload_files})

    for fp in upload_files:
        raw_bytes = fp.read_bytes()
        sz = len(raw_bytes)
        total_upload_bytes += sz
        if sz > max_upload_bytes:
            max_upload_bytes = sz
        if sz > VERCEL_EDGE_PAYLOAD_LIMIT_BYTES:
            over_edge_limit += 1
        ok, err = UploadService.validate_image_bytes(raw_bytes)
        if not ok:
            invalid_uploads.append({"filename": fp.name, "error": err or "Validation failed"})
        schema_errors.extend(
            _check_varchar_bounds(
                UploadedBlobModel,
                {"stored_filename": fp.name, "original_filename": fp.name},
                f"upload[{fp.name}]",
            )
        )

    if invalid_uploads:
        warnings.append(f"{len(invalid_uploads)} upload file(s) failed image validation.")
    if missing_referenced:
        warnings.append(
            f"{len(missing_referenced)} complaint attachment reference(s) missing on disk: {missing_referenced}"
        )

    unreferenced_uploads = max(0, len(upload_files) - len(set(referenced_photos) & upload_names))
    if unreferenced_uploads > 0:
        warnings.append(
            f"{unreferenced_uploads} valid upload file(s) in {u_dir.name}/ are not currently referenced by active complaints."
        )

    return {
        "source_paths": {
            "complaints_file": str(c_path),
            "admin_file": str(a_path),
            "students_file": str(s_path),
            "revoked_file": str(r_path),
            "blocks_override_file": str(b_path),
            "uploads_dir": str(u_dir),
        },
        "source_counts": {
            "complaints": len(complaints_data),
            "complaint_ids": complaint_ids,
            "complaints_with_photo": len(referenced_photos),
            "admin_bootstrapped": admin_bootstrapped,
            "admin_accounts": admin_accounts_count,
            "students": len(students_data),
            "student_ids": student_ids,
            "revoked_tokens": revoked_count,
            "blocks_override_present": blocks_override_count is not None,
            "blocks_override_count": blocks_override_count,
            "uploads": len(upload_files),
            "uploads_extensions": extensions_seen,
            "uploads_total_bytes": total_upload_bytes,
            "uploads_max_file_bytes": max_upload_bytes,
            "unreferenced_uploads": unreferenced_uploads,
        },
        "compatibility": {
            "postgres_schema_compatible": len(schema_errors) == 0,
            "attachments_valid_images": len(invalid_uploads) == 0,
            "missing_referenced_attachments": missing_referenced,
            "invalid_upload_files": invalid_uploads,
            "vercel_edge_4_5mb_compatible": over_edge_limit == 0,
            "schema_errors": schema_errors,
            "warnings": warnings,
        },
    }


def backup_source_stores(
    backup_dir: Optional[Path] = None,
    complaints_file: Optional[Path] = None,
    admin_file: Optional[Path] = None,
    students_file: Optional[Path] = None,
    revoked_file: Optional[Path] = None,
    blocks_file: Optional[Path] = None,
    uploads_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Creates a non-destructive timestamped copy of all source JSON datastores and
    uploaded attachments alongside a SHA-256 checksum manifest.
    """
    c_path, a_path, s_path, r_path, b_path, u_dir = _resolve_store_paths(
        complaints_file, admin_file, students_file, revoked_file, blocks_file, uploads_dir
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    target_root = (
        Path(backup_dir)
        if backup_dir
        else (SMART_CAMPUS_DIR / "data" / "backups" / f"pre_vercel_migration_{stamp}")
    )
    target_root.mkdir(parents=True, exist_ok=True)
    processed_dest = target_root / "processed"
    processed_dest.mkdir(parents=True, exist_ok=True)

    checksums: Dict[str, str] = {}
    backed_up_files = 0

    for src in (c_path, a_path, s_path, r_path, b_path):
        if src.is_file():
            dst = processed_dest / src.name
            shutil.copy2(src, dst)
            checksums[f"processed/{src.name}"] = _sha256_bytes(dst.read_bytes())
            backed_up_files += 1

    uploads_backed_up = 0
    if u_dir.is_dir():
        uploads_dest = target_root / "uploads"
        uploads_dest.mkdir(parents=True, exist_ok=True)
        for fp in sorted(u_dir.iterdir()):
            if fp.is_file() and fp.name != ".gitkeep":
                dst = uploads_dest / fp.name
                shutil.copy2(fp, dst)
                checksums[f"uploads/{fp.name}"] = _sha256_bytes(dst.read_bytes())
                uploads_backed_up += 1

    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "json_files_backed_up": backed_up_files,
        "uploads_backed_up": uploads_backed_up,
        "sha256": checksums,
    }
    (target_root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {
        "backup_dir": str(target_root),
        "json_files_backed_up": backed_up_files,
        "uploads_backed_up": uploads_backed_up,
        "manifest_file": str(target_root / "manifest.json"),
    }


def migrate_existing_stores(
    complaints_file: Optional[Path] = None,
    admin_file: Optional[Path] = None,
    students_file: Optional[Path] = None,
    revoked_file: Optional[Path] = None,
    blocks_file: Optional[Path] = None,
    uploads_dir: Optional[Path] = None,
    *,
    dry_run: bool = False,
    backup_dir: Optional[Path] = None,
    create_backup: bool = False,
) -> Dict[str, Any]:
    """
    Idempotently migrates local JSON datastores and image uploads into the
    configured SQLAlchemy database and (when enabled) Vercel Blob store.
    In `dry_run=True` mode, validates compatibility and reports exact planned
    counts without modifying any target database or Blob objects.
    """
    c_path, a_path, s_path, r_path, b_path, u_dir = _resolve_store_paths(
        complaints_file, admin_file, students_file, revoked_file, blocks_file, uploads_dir
    )

    inspection = inspect_source_stores(c_path, a_path, s_path, r_path, b_path, u_dir)
    if not inspection["compatibility"]["postgres_schema_compatible"]:
        raise ValueError(
            f"Migration aborted due to schema compatibility errors: {inspection['compatibility']['schema_errors']}"
        )

    backup_info: Optional[Dict[str, Any]] = None
    if create_backup or backup_dir is not None:
        backup_info = backup_source_stores(
            backup_dir=backup_dir,
            complaints_file=c_path,
            admin_file=a_path,
            students_file=s_path,
            revoked_file=r_path,
            blocks_file=b_path,
            uploads_dir=u_dir,
        )

    db_configured = use_database_backend()
    blob_configured = has_blob_storage()

    summary: Dict[str, Any] = {
        "dry_run": dry_run,
        "target_db_configured": db_configured,
        "target_blob_configured": blob_configured,
        "complaints_inserted": 0,
        "complaints_total": inspection["source_counts"]["complaints"],
        "admin_bootstrapped_migrated": False,
        "students_inserted": 0,
        "revoked_tokens_migrated": 0,
        "blocks_override_migrated": False,
        "uploads_migrated": 0,
        "inspection": inspection,
    }
    if backup_info is not None:
        summary["backup"] = backup_info

    if dry_run:
        if not db_configured:
            summary["complaints_inserted"] = inspection["source_counts"]["complaints"]
            summary["admin_bootstrapped_migrated"] = bool(
                inspection["source_counts"]["admin_accounts"] > 0
            )
            summary["students_inserted"] = inspection["source_counts"]["students"]
            summary["revoked_tokens_migrated"] = inspection["source_counts"]["revoked_tokens"]
            summary["blocks_override_migrated"] = inspection["source_counts"]["blocks_override_present"]
            summary["uploads_migrated"] = (
                inspection["source_counts"]["uploads"] if blob_configured else 0
            )
            return summary

        _get_engine_and_session()
        existing_db_complaints = load_complaints_db()
        existing_ids = {str(r.get("complaint_id", "")) for r in existing_db_complaints}
        if c_path.is_file():
            local_complaints = json.loads(c_path.read_text(encoding="utf-8"))
            if isinstance(local_complaints, list):
                planned_add = [
                    r for r in local_complaints if str(r.get("complaint_id", "")) not in existing_ids
                ]
                summary["complaints_inserted"] = len(planned_add)
                summary["complaints_total"] = len(existing_db_complaints) + len(planned_add)

        db_admin = load_admin_store_db()
        if not db_admin.get("bootstrapped") and not db_admin.get("accounts") and a_path.is_file():
            local_admin = json.loads(a_path.read_text(encoding="utf-8"))
            if isinstance(local_admin, dict) and local_admin.get("accounts"):
                summary["admin_bootstrapped_migrated"] = True

        existing_students = {str(s.get("student_id", "")) for s in load_students_db()}
        if s_path.is_file():
            local_students = json.loads(s_path.read_text(encoding="utf-8"))
            if isinstance(local_students, list):
                summary["students_inserted"] = len(
                    [
                        entry
                        for entry in local_students
                        if str(entry.get("student_id", "")).strip()
                        and str(entry.get("student_id", "")).strip() not in existing_students
                    ]
                )

        if r_path.is_file():
            try:
                local_revoked = json.loads(r_path.read_text(encoding="utf-8"))
                if isinstance(local_revoked, list):
                    summary["revoked_tokens_migrated"] = len(
                        [
                            tok
                            for tok in local_revoked
                            if isinstance(tok, str) and tok and not is_token_revoked_db(tok)
                        ]
                    )
            except Exception:
                pass

        if load_blocks_db() is None and b_path.is_file():
            try:
                local_blocks = json.loads(b_path.read_text(encoding="utf-8"))
                if isinstance(local_blocks, list):
                    summary["blocks_override_migrated"] = True
            except Exception:
                pass

        if blob_configured and u_dir.is_dir():
            summary["uploads_migrated"] = len(
                [
                    fp
                    for fp in sorted(u_dir.iterdir())
                    if fp.is_file()
                    and fp.name != ".gitkeep"
                    and fp.suffix.lower() in ALLOWED_IMAGE_EXTENSIONS
                    and get_blob_meta_db(fp.name) is None
                ]
            )

        return summary

    if not db_configured:
        raise RuntimeError(
            "Database URL (POSTGRES_URL or FIPP_DATABASE_URL) must be set before running storage migration."
        )

    _get_engine_and_session()

    # 1. Complaints (append any missing CMP tokens without overwriting existing DB records)
    existing_db_complaints = load_complaints_db()
    existing_ids = {str(r.get("complaint_id", "")) for r in existing_db_complaints}
    if c_path.is_file():
        local_complaints = json.loads(c_path.read_text(encoding="utf-8"))
        if isinstance(local_complaints, list):
            to_add = [r for r in local_complaints if str(r.get("complaint_id", "")) not in existing_ids]
            if to_add:
                merged = to_add + existing_db_complaints
                save_complaints_db(merged)
                summary["complaints_inserted"] = len(to_add)
    summary["complaints_total"] = len(load_complaints_db())

    # 2. Admin accounts (only initialize if DB admin store is not yet bootstrapped)
    db_admin = load_admin_store_db()
    if not db_admin.get("bootstrapped") and not db_admin.get("accounts") and a_path.is_file():
        local_admin = json.loads(a_path.read_text(encoding="utf-8"))
        if isinstance(local_admin, dict) and local_admin.get("accounts"):
            save_admin_store_db(local_admin)
            summary["admin_bootstrapped_migrated"] = True

    # 3. Student registry (upsert missing 8-digit student IDs)
    existing_students = {str(s.get("student_id", "")) for s in load_students_db()}
    if s_path.is_file():
        local_students = json.loads(s_path.read_text(encoding="utf-8"))
        if isinstance(local_students, list):
            for entry in local_students:
                sid = str(entry.get("student_id", "")).strip()
                if sid and sid not in existing_students:
                    upsert_student_db(entry)
                    existing_students.add(sid)
                    summary["students_inserted"] += 1

    # 4. Revoked tokens
    if r_path.is_file():
        try:
            local_revoked = json.loads(r_path.read_text(encoding="utf-8"))
            if isinstance(local_revoked, list):
                for tok in local_revoked:
                    if isinstance(tok, str) and tok and not is_token_revoked_db(tok):
                        revoke_token_db(tok)
                        summary["revoked_tokens_migrated"] += 1
        except Exception:
            pass

    # 5. Campus block override
    if load_blocks_db() is None and b_path.is_file():
        try:
            local_blocks = json.loads(b_path.read_text(encoding="utf-8"))
            if isinstance(local_blocks, list):
                save_blocks_db(local_blocks)
                summary["blocks_override_migrated"] = True
        except Exception:
            pass

    # 6. Upload attachments to Vercel Blob (when BLOB_READ_WRITE_TOKEN / OIDC is configured)
    if blob_configured and u_dir.is_dir():
        from app.services.upload_service import upload_service

        for file_path in sorted(u_dir.iterdir()):
            if not file_path.is_file() or file_path.name == ".gitkeep":
                continue
            if file_path.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
                continue
            if get_blob_meta_db(file_path.name) is not None:
                continue

            raw_bytes = file_path.read_bytes()
            sha256 = _sha256_bytes(raw_bytes)
            media_type = upload_service._media_type_for_filename(file_path.name)
            upload_service._upload_to_vercel_blob(
                stored_filename=file_path.name,
                safe_orig=file_path.name,
                file_bytes=raw_bytes,
                sha256=sha256,
                media_type=media_type,
            )
            summary["uploads_migrated"] += 1

    return summary


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="FIPP 2.0 Persistent Storage Migration CLI")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Inspect source stores, check Postgres/Blob compatibility, and simulate migration without writing.",
    )
    parser.add_argument(
        "--backup",
        action="store_true",
        help="Create a SHA-256 verified snapshot of local JSON stores and uploads before migrating.",
    )
    parser.add_argument(
        "--backup-dir",
        type=str,
        default=None,
        help="Custom destination directory for the pre-migration backup snapshot (implies --backup).",
    )
    args = parser.parse_args(argv)

    res = migrate_existing_stores(
        dry_run=args.dry_run,
        create_backup=args.backup or (args.backup_dir is not None),
        backup_dir=Path(args.backup_dir) if args.backup_dir else None,
    )
    print(json.dumps({"success": True, **res}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
