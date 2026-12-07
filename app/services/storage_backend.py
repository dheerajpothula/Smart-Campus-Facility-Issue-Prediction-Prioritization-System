"""
FIPP 2.0 — Persistent Relational & Object Storage Backend.

Provides unified SQLAlchemy persistence (PostgreSQL via `POSTGRES_URL` / `FIPP_DATABASE_URL`,
or SQLite in test suites) for:
- Operational complaints ledger (`complaints`)
- Administrator credentials store (`fipp_admin_store`)
- Student identity registry (`fipp_student_registry`)
- Global JWT revocation list (`fipp_revoked_tokens`)
- Campus block/floor reference overrides (`fipp_campus_blocks_store`)
- Vercel Blob upload metadata (`fipp_uploaded_blobs`)
- Dynamic MCPI weight configuration (`fipp_app_settings`)

When no database URL is configured (local dev/tests), callers continue using
their existing atomic JSON files unless running inside Vercel serverless runtime,
where ephemeral JSON writes are explicitly blocked rather than silently discarded.
"""
from __future__ import annotations

import hashlib
import os
import threading
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_database_url, is_vercel_runtime
from app.models.db_models import (
    AdminStoreModel,
    AppSettingModel,
    Base,
    CampusBlocksStoreModel,
    ComplaintModel,
    RevokedTokenModel,
    StudentRegistryModel,
    UploadedBlobModel,
)

T = TypeVar("T")

_DB_LOCK = threading.RLock()
_ENGINES: Dict[str, Engine] = {}
_SESSIONS: Dict[str, sessionmaker] = {}
_INITIALIZED_URLS: set[str] = set()


def use_database_backend() -> bool:
    """Returns True when a persistent database URL is configured in environment."""
    return bool(get_database_url())


def ensure_persistent_writable_or_raise(operation: str) -> None:
    """Prevents silent writes to ephemeral filesystem inside Vercel serverless deployments."""
    if is_vercel_runtime() and not use_database_backend():
        raise RuntimeError(
            f"Persistent PostgreSQL database (POSTGRES_URL or FIPP_DATABASE_URL) is not configured. "
            f"Cannot safely execute '{operation}' on Vercel's ephemeral filesystem."
        )


def _get_engine_and_session() -> Tuple[Engine, sessionmaker]:
    db_url = get_database_url()
    if not db_url:
        raise RuntimeError("No database URL is configured.")

    with _DB_LOCK:
        if db_url not in _ENGINES:
            connect_args: Dict[str, Any] = {}
            engine_kwargs: Dict[str, Any] = {}
            if db_url.startswith("sqlite"):
                connect_args["check_same_thread"] = False
            else:
                engine_kwargs["pool_pre_ping"] = True
                engine_kwargs["pool_recycle"] = 300

            engine = create_engine(db_url, connect_args=connect_args, **engine_kwargs)
            _ENGINES[db_url] = engine
            _SESSIONS[db_url] = sessionmaker(autocommit=False, autoflush=False, bind=engine)

        engine = _ENGINES[db_url]
        if db_url not in _INITIALIZED_URLS:
            Base.metadata.create_all(bind=engine)
            _ensure_record_json_column(engine)
            _INITIALIZED_URLS.add(db_url)

        return engine, _SESSIONS[db_url]


def _ensure_record_json_column(engine: Engine) -> None:
    """Safely ensures `complaints.record_json` exists on pre-existing schemas."""
    try:
        inspector = inspect(engine)
        if "complaints" in inspector.get_table_names():
            cols = {c["name"] for c in inspector.get_columns("complaints")}
            if "record_json" not in cols:
                with engine.begin() as conn:
                    conn.execute(text("ALTER TABLE complaints ADD COLUMN record_json JSON"))
    except Exception:
        pass


def reset_db_cache() -> None:
    """Disposes cached SQLAlchemy engines (intended for test harness cleanup)."""
    with _DB_LOCK:
        for eng in _ENGINES.values():
            try:
                eng.dispose()
            except Exception:
                pass
        _ENGINES.clear()
        _SESSIONS.clear()
        _INITIALIZED_URLS.clear()


def _complaint_dict_to_kwargs(rec: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "complaint_id": str(rec.get("complaint_id", "")),
        "student_id": rec.get("student_id"),
        "student_name": rec.get("student_name") or rec.get("reported_by"),
        "category_type": str(rec.get("category_type") or "Maintenance / Electrical Complaints"),
        "message_type": str(rec.get("message_type") or "Grievance"),
        "category": str(rec.get("category") or rec.get("facility_type") or "General"),
        "sub_category": rec.get("sub_category"),
        "specific_categories": rec.get("specific_categories") or [],
        "specific_category": rec.get("specific_category"),
        "facility_type": str(rec.get("facility_type") or rec.get("category") or "General"),
        "building": str(rec.get("building") or "Campus Main Complex"),
        "sub_block": rec.get("sub_block"),
        "room_type": rec.get("room_type"),
        "room_number": rec.get("room_number"),
        "specified_location": rec.get("specified_location"),
        "specific_location": rec.get("specific_location"),
        "location": str(rec.get("location") or rec.get("building") or "Campus Main Complex"),
        "contact_number": rec.get("contact_number"),
        "availability_date": rec.get("availability_date"),
        "time_slot": rec.get("time_slot"),
        "title": str(rec.get("title") or rec.get("subject") or "Facility Issue"),
        "subject": rec.get("subject") or rec.get("title"),
        "description": str(rec.get("description") or ""),
        "status": str(rec.get("status") or "Submitted"),
        "priority_tier": str(rec.get("priority_tier") or "Medium"),
        "priority_score": float(rec.get("priority_score", 50.0)),
        "allotted_person": rec.get("allotted_person"),
        "department": rec.get("department"),
        "designation": rec.get("designation"),
        "action_taken": rec.get("action_taken"),
        "date_reported": str(rec.get("date_reported") or datetime.now().strftime("%Y-%m-%d %H:%M")),
        "estimated_resolution": rec.get("estimated_resolution"),
        "resolved_at": rec.get("resolved_at"),
        "resolved_by": rec.get("resolved_by"),
        "closing_remarks": rec.get("closing_remarks"),
        "is_reopened": bool(rec.get("is_reopened", False)),
        "reopened_at": rec.get("reopened_at"),
        "has_photo": bool(rec.get("has_photo", bool(rec.get("photo_stored_filename")))),
        "photo_name": rec.get("photo_name"),
        "photo_stored_filename": rec.get("photo_stored_filename"),
        "photo_sha256": rec.get("photo_sha256"),
        "remarks_history": rec.get("remarks_history") or [],
        "feedback": rec.get("feedback"),
        "score_breakdown": rec.get("score_breakdown"),
        "record_json": dict(rec),
    }


# ---------------------------------------------------------------------------
# Operational Complaints Persistence
# ---------------------------------------------------------------------------

def load_complaints_db() -> List[Dict[str, Any]]:
    _, Session = _get_engine_and_session()
    with Session() as session:
        rows = session.query(ComplaintModel).order_by(ComplaintModel.id.desc()).all()
        return [row.to_dict() for row in rows]


def save_complaints_db(records: List[Dict[str, Any]]) -> None:
    _, Session = _get_engine_and_session()
    with _DB_LOCK:
        with Session() as session:
            try:
                session.query(ComplaintModel).delete()
                for rec in reversed(records):
                    session.add(ComplaintModel(**_complaint_dict_to_kwargs(rec)))
                session.commit()
            except Exception as exc:
                session.rollback()
                raise RuntimeError("Failed to persist complaint records to database safely.") from exc


def create_complaint_db(build_fn: Callable[[List[Dict[str, Any]]], Dict[str, Any]]) -> Dict[str, Any]:
    """
    Atomically generates next monotonic CMP token and inserts complaint row inside a DB transaction.
    Uses a PostgreSQL transaction advisory lock across serverless invocations.
    """
    engine, Session = _get_engine_and_session()
    with _DB_LOCK:
        with Session() as session:
            try:
                if engine.dialect.name == "postgresql":
                    session.execute(text("SELECT pg_advisory_xact_lock(72042026)"))
                existing_rows = session.query(ComplaintModel).order_by(ComplaintModel.id.desc()).all()
                existing_dicts = [row.to_dict() for row in existing_rows]
                new_ticket = build_fn(existing_dicts)
                session.add(ComplaintModel(**_complaint_dict_to_kwargs(new_ticket)))
                session.commit()
                return new_ticket
            except ValueError:
                session.rollback()
                raise
            except Exception as exc:
                session.rollback()
                raise RuntimeError("Failed to persist complaint creation in database.") from exc


def mutate_complaint_db(
    complaint_id: str,
    mutator_fn: Callable[[Dict[str, Any]], Tuple[Optional[Dict[str, Any]], T]],
) -> Tuple[Optional[Dict[str, Any]], T]:
    """
    Atomically updates a single complaint row using `SELECT ... FOR UPDATE` on PostgreSQL.
    Returns `(updated_record_dict_or_none, caller_result)`.
    """
    engine, Session = _get_engine_and_session()
    with _DB_LOCK:
        with Session() as session:
            try:
                q = session.query(ComplaintModel).filter(ComplaintModel.complaint_id == complaint_id)
                if engine.dialect.name == "postgresql":
                    q = q.with_for_update()
                row = q.first()
                if not row:
                    return None, None  # type: ignore[return-value]

                current = row.to_dict()
                updated, caller_res = mutator_fn(current)
                if updated is not None:
                    kwargs = _complaint_dict_to_kwargs(updated)
                    for k, v in kwargs.items():
                        setattr(row, k, v)
                    session.commit()
                    return row.to_dict(), caller_res
                session.rollback()
                return None, caller_res
            except ValueError:
                session.rollback()
                raise
            except Exception as exc:
                session.rollback()
                raise RuntimeError("Failed to update complaint record in database.") from exc


def get_complaint_by_id_db(complaint_id: str) -> Optional[Dict[str, Any]]:
    _, Session = _get_engine_and_session()
    with Session() as session:
        row = session.query(ComplaintModel).filter(ComplaintModel.complaint_id == complaint_id).first()
        return row.to_dict() if row else None


def count_complaints_db() -> int:
    _, Session = _get_engine_and_session()
    with Session() as session:
        return int(session.query(ComplaintModel).count())


# ---------------------------------------------------------------------------
# Administrator Accounts Store Persistence
# ---------------------------------------------------------------------------

def load_admin_store_db() -> Dict[str, Any]:
    _, Session = _get_engine_and_session()
    with Session() as session:
        row = session.query(AdminStoreModel).filter(AdminStoreModel.store_key == "default").first()
        if not row:
            return {"bootstrapped": False, "accounts": {}}
        return {
            "bootstrapped": bool(row.bootstrapped),
            "bootstrapped_at": row.bootstrapped_at,
            "accounts": dict(row.accounts_json or {}),
        }


def save_admin_store_db(store: Dict[str, Any]) -> None:
    _, Session = _get_engine_and_session()
    with _DB_LOCK:
        with Session() as session:
            try:
                row = session.query(AdminStoreModel).filter(AdminStoreModel.store_key == "default").first()
                if not row:
                    row = AdminStoreModel(
                        store_key="default",
                        bootstrapped=bool(store.get("bootstrapped", False)),
                        bootstrapped_at=store.get("bootstrapped_at"),
                        accounts_json=dict(store.get("accounts") or {}),
                    )
                    session.add(row)
                else:
                    row.bootstrapped = bool(store.get("bootstrapped", False))
                    row.bootstrapped_at = store.get("bootstrapped_at")
                    row.accounts_json = dict(store.get("accounts") or {})
                session.commit()
            except Exception as exc:
                session.rollback()
                raise RuntimeError("Failed to persist administrator accounts in database.") from exc


# ---------------------------------------------------------------------------
# Student Registry Persistence
# ---------------------------------------------------------------------------

def load_students_db() -> List[Dict[str, Any]]:
    _, Session = _get_engine_and_session()
    with Session() as session:
        rows = session.query(StudentRegistryModel).order_by(StudentRegistryModel.student_id.asc()).all()
        return [row.to_dict() for row in rows]


def save_students_db(records: List[Dict[str, Any]]) -> None:
    _, Session = _get_engine_and_session()
    with _DB_LOCK:
        with Session() as session:
            try:
                session.query(StudentRegistryModel).delete()
                for entry in records:
                    session.add(
                        StudentRegistryModel(
                            student_id=str(entry["student_id"]),
                            name=str(entry["name"]),
                            normalized_name=str(entry.get("normalized_name") or ""),
                            block=entry.get("block"),
                            room_number=entry.get("room_number"),
                            is_active=bool(entry.get("is_active", True)),
                            registration_source=str(entry.get("registration_source", "self_registered")),
                            identity_verification=str(entry.get("identity_verification", "self_declared_unverified")),
                            registered_at=entry.get("registered_at"),
                            last_login_at=entry.get("last_login_at"),
                            provisioned_at=entry.get("provisioned_at"),
                            provisioned_by=entry.get("provisioned_by"),
                            updated_at=entry.get("updated_at"),
                            record_json=dict(entry),
                        )
                    )
                session.commit()
            except Exception as exc:
                session.rollback()
                raise RuntimeError("Failed to persist student registry in database.") from exc


def upsert_student_db(entry: Dict[str, Any]) -> None:
    _, Session = _get_engine_and_session()
    with _DB_LOCK:
        with Session() as session:
            try:
                sid = str(entry["student_id"])
                row = session.query(StudentRegistryModel).filter(StudentRegistryModel.student_id == sid).first()
                if not row:
                    row = StudentRegistryModel(student_id=sid)
                    session.add(row)
                row.name = str(entry["name"])
                row.normalized_name = str(entry.get("normalized_name") or "")
                row.block = entry.get("block")
                row.room_number = entry.get("room_number")
                row.is_active = bool(entry.get("is_active", True))
                row.registration_source = str(entry.get("registration_source", "self_registered"))
                row.identity_verification = str(entry.get("identity_verification", "self_declared_unverified"))
                row.registered_at = entry.get("registered_at")
                row.last_login_at = entry.get("last_login_at")
                row.provisioned_at = entry.get("provisioned_at")
                row.provisioned_by = entry.get("provisioned_by")
                row.updated_at = entry.get("updated_at")
                row.record_json = dict(entry)
                session.commit()
            except Exception as exc:
                session.rollback()
                raise RuntimeError("Failed to upsert student registry record in database.") from exc


# ---------------------------------------------------------------------------
# JWT Revocation List Persistence (SHA-256 Digest Keyed)
# ---------------------------------------------------------------------------

def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def revoke_token_db(token: str) -> None:
    if not token:
        return
    digest = _hash_token(token)
    _, Session = _get_engine_and_session()
    with _DB_LOCK:
        with Session() as session:
            try:
                exists = session.query(RevokedTokenModel).filter(RevokedTokenModel.token_hash == digest).first()
                if not exists:
                    session.add(
                        RevokedTokenModel(
                            token_hash=digest,
                            revoked_at=datetime.now(timezone.utc).isoformat(),
                        )
                    )
                    session.commit()
            except Exception as exc:
                session.rollback()
                raise RuntimeError("Failed to persist revoked token in database.") from exc


def is_token_revoked_db(token: str) -> bool:
    if not token:
        return False
    digest = _hash_token(token)
    _, Session = _get_engine_and_session()
    with Session() as session:
        return (
            session.query(RevokedTokenModel)
            .filter(RevokedTokenModel.token_hash == digest)
            .first()
            is not None
        )


# ---------------------------------------------------------------------------
# Campus Block Reference Overrides Persistence
# ---------------------------------------------------------------------------

def load_blocks_db() -> Optional[List[Dict[str, Any]]]:
    _, Session = _get_engine_and_session()
    with Session() as session:
        row = session.query(CampusBlocksStoreModel).filter(CampusBlocksStoreModel.store_key == "default").first()
        if not row or not isinstance(row.blocks_json, list):
            return None
        return list(row.blocks_json)


def save_blocks_db(blocks: List[Dict[str, Any]]) -> None:
    _, Session = _get_engine_and_session()
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        with Session() as session:
            try:
                row = session.query(CampusBlocksStoreModel).filter(CampusBlocksStoreModel.store_key == "default").first()
                if not row:
                    row = CampusBlocksStoreModel(
                        store_key="default",
                        blocks_json=list(blocks),
                        updated_at=now_iso,
                    )
                    session.add(row)
                else:
                    row.blocks_json = list(blocks)
                    row.updated_at = now_iso
                session.commit()
            except Exception as exc:
                session.rollback()
                raise RuntimeError("Failed to persist campus block configuration in database.") from exc


# ---------------------------------------------------------------------------
# Uploaded Blob Metadata Registry
# ---------------------------------------------------------------------------

def save_blob_meta_db(
    stored_filename: str,
    original_filename: str,
    blob_pathname: str,
    blob_url: str,
    access_mode: str,
    sha256: str,
    size_bytes: int,
    media_type: str,
) -> None:
    _, Session = _get_engine_and_session()
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        with Session() as session:
            try:
                row = (
                    session.query(UploadedBlobModel)
                    .filter(UploadedBlobModel.stored_filename == stored_filename)
                    .first()
                )
                if not row:
                    row = UploadedBlobModel(
                        stored_filename=stored_filename,
                        original_filename=original_filename,
                        blob_pathname=blob_pathname,
                        blob_url=blob_url,
                        access_mode=access_mode,
                        sha256=sha256,
                        size_bytes=size_bytes,
                        media_type=media_type,
                        created_at=now_iso,
                    )
                    session.add(row)
                else:
                    row.original_filename = original_filename
                    row.blob_pathname = blob_pathname
                    row.blob_url = blob_url
                    row.access_mode = access_mode
                    row.sha256 = sha256
                    row.size_bytes = size_bytes
                    row.media_type = media_type
                session.commit()
            except Exception as exc:
                session.rollback()
                raise RuntimeError("Failed to persist uploaded attachment metadata in database.") from exc


def get_blob_meta_db(stored_filename: str) -> Optional[Dict[str, Any]]:
    _, Session = _get_engine_and_session()
    with Session() as session:
        row = (
            session.query(UploadedBlobModel)
            .filter(UploadedBlobModel.stored_filename == stored_filename)
            .first()
        )
        if not row:
            return None
        return {
            "stored_filename": row.stored_filename,
            "original_filename": row.original_filename,
            "blob_pathname": row.blob_pathname,
            "blob_url": row.blob_url,
            "access_mode": row.access_mode,
            "sha256": row.sha256,
            "size_bytes": row.size_bytes,
            "media_type": row.media_type,
            "created_at": row.created_at,
        }


# ---------------------------------------------------------------------------
# App Settings (MCPI Active Weights) Persistence
# ---------------------------------------------------------------------------

def get_app_setting_db(setting_key: str) -> Optional[Dict[str, Any]]:
    _, Session = _get_engine_and_session()
    with Session() as session:
        row = session.query(AppSettingModel).filter(AppSettingModel.setting_key == setting_key).first()
        return dict(row.setting_json) if row and isinstance(row.setting_json, dict) else None


def set_app_setting_db(setting_key: str, setting_value: Dict[str, Any]) -> None:
    _, Session = _get_engine_and_session()
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        with Session() as session:
            try:
                row = session.query(AppSettingModel).filter(AppSettingModel.setting_key == setting_key).first()
                if not row:
                    session.add(
                        AppSettingModel(
                            setting_key=setting_key,
                            setting_json=dict(setting_value),
                            updated_at=now_iso,
                        )
                    )
                else:
                    row.setting_json = dict(setting_value)
                    row.updated_at = now_iso
                session.commit()
            except Exception as exc:
                session.rollback()
                raise RuntimeError(f"Failed to persist app setting '{setting_key}' in database.") from exc
