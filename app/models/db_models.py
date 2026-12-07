"""
FIPP 2.0 — SQLAlchemy 2.0 Relational Database Schema.
Defines the enterprise relational schema for complaint records, audit logs,
squad assignments, and post-resolution feedback.
"""
from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    Text,
    JSON,
    Date,
    DateTime,
    Index,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class ComplaintModel(Base):
    """Primary Relational Complaints Table for FIPP 2.0."""
    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, autoincrement=True)
    complaint_id = Column(String(32), unique=True, nullable=False, index=True)
    student_id = Column(String(64), nullable=True, index=True)
    student_name = Column(String(128), nullable=True)

    # Classification & Campus Facility Taxonomy
    category_type = Column(String(128), nullable=False, default="Maintenance / Electrical Complaints")
    message_type = Column(String(64), nullable=False, default="Grievance")
    category = Column(String(128), nullable=False, index=True)
    sub_category = Column(String(255), nullable=True)
    specific_categories = Column(JSON, nullable=True)
    specific_category = Column(Text, nullable=True)
    facility_type = Column(String(128), nullable=False, default="General")

    # Location & Contact
    building = Column(String(128), nullable=False, index=True)
    sub_block = Column(String(128), nullable=True)
    room_type = Column(String(64), nullable=True, default="Room No")
    room_number = Column(String(128), nullable=True)
    specified_location = Column(Text, nullable=True)
    specific_location = Column(String(512), nullable=True)
    location = Column(String(512), nullable=False)
    contact_number = Column(String(64), nullable=True)
    availability_date = Column(String(64), nullable=True)
    time_slot = Column(String(64), nullable=True)

    # Content
    title = Column(String(512), nullable=False)
    subject = Column(String(512), nullable=True)
    description = Column(Text, nullable=False)

    # Status Lifecycle (Submitted -> Under Review -> Assigned -> In Progress -> Resolved, Withdrawn)
    status = Column(String(32), nullable=False, default="Submitted", index=True)
    priority_tier = Column(String(32), nullable=False, default="Medium", index=True)
    priority_score = Column(Float, nullable=False, default=50.0)

    # Assignment & Operational Telemetry
    allotted_person = Column(String(128), nullable=True)
    department = Column(String(128), nullable=True)
    designation = Column(String(128), nullable=True)
    action_taken = Column(Text, nullable=True)

    # Timestamps & Lifecycle
    date_reported = Column(String(64), nullable=False)
    estimated_resolution = Column(String(64), nullable=True)
    resolved_at = Column(String(64), nullable=True)
    resolved_by = Column(String(128), nullable=True)
    closing_remarks = Column(Text, nullable=True)
    is_reopened = Column(Boolean, default=False)
    reopened_at = Column(String(64), nullable=True)

    # File Attachment
    has_photo = Column(Boolean, default=False)
    photo_name = Column(String(255), nullable=True)
    photo_stored_filename = Column(String(255), nullable=True)
    photo_sha256 = Column(String(64), nullable=True)

    # Audit Trail & Feedback
    remarks_history = Column(JSON, default=list)
    feedback = Column(JSON, nullable=True)
    score_breakdown = Column(JSON, nullable=True)
    record_json = Column(JSON, nullable=True)

    # Composite indexes for fast administrative lookups
    __table_args__ = (
        Index("idx_student_status", "student_id", "status"),
        Index("idx_category_status", "category", "status"),
        Index("idx_building_status", "building", "status"),
    )

    def to_dict(self) -> dict:
        """Converts model instance to full dictionary preserving all complaint keys."""
        merged = dict(self.record_json) if isinstance(self.record_json, dict) else {}
        merged.update({
            "complaint_id": self.complaint_id,
            "student_id": self.student_id,
            "student_name": self.student_name,
            "category_type": self.category_type,
            "message_type": self.message_type,
            "category": self.category,
            "sub_category": self.sub_category,
            "specific_categories": self.specific_categories or merged.get("specific_categories") or [],
            "specific_category": self.specific_category,
            "facility_type": self.facility_type,
            "building": self.building,
            "sub_block": self.sub_block,
            "room_type": self.room_type,
            "room_number": self.room_number,
            "specified_location": self.specified_location,
            "specific_location": self.specific_location,
            "location": self.location,
            "contact_number": self.contact_number,
            "availability_date": self.availability_date,
            "time_slot": self.time_slot,
            "title": self.title,
            "subject": self.subject,
            "description": self.description,
            "status": self.status,
            "priority_tier": self.priority_tier,
            "priority_score": self.priority_score,
            "allotted_person": self.allotted_person,
            "department": self.department,
            "designation": self.designation,
            "action_taken": self.action_taken if self.action_taken is not None else merged.get("action_taken"),
            "date_reported": self.date_reported,
            "estimated_resolution": self.estimated_resolution,
            "resolved_at": self.resolved_at,
            "resolved_by": self.resolved_by,
            "closing_remarks": self.closing_remarks,
            "is_reopened": self.is_reopened or False,
            "reopened_at": self.reopened_at,
            "has_photo": self.has_photo or False,
            "photo_name": self.photo_name,
            "photo_stored_filename": self.photo_stored_filename,
            "photo_sha256": self.photo_sha256 if self.photo_sha256 is not None else merged.get("photo_sha256"),
            "remarks_history": self.remarks_history or [],
            "feedback": self.feedback,
            "score_breakdown": self.score_breakdown,
        })
        return merged


class AdminStoreModel(Base):
    """Persistent Administrator Account Registry (stores PBKDF2 hashes & token_version)."""
    __tablename__ = "fipp_admin_store"

    store_key = Column(String(32), primary_key=True, default="default")
    bootstrapped = Column(Boolean, nullable=False, default=False)
    bootstrapped_at = Column(String(64), nullable=True)
    accounts_json = Column(JSON, nullable=False, default=dict)


class StudentRegistryModel(Base):
    """Persistent 8-Digit Student Identity Registry."""
    __tablename__ = "fipp_student_registry"

    student_id = Column(String(16), primary_key=True)
    name = Column(String(128), nullable=False)
    normalized_name = Column(String(128), nullable=False, index=True)
    block = Column(String(128), nullable=True)
    room_number = Column(String(64), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    registration_source = Column(String(64), nullable=False, default="self_registered")
    identity_verification = Column(String(64), nullable=False, default="self_declared_unverified")
    registered_at = Column(String(64), nullable=True)
    last_login_at = Column(String(64), nullable=True)
    provisioned_at = Column(String(64), nullable=True)
    provisioned_by = Column(String(64), nullable=True)
    updated_at = Column(String(64), nullable=True)
    record_json = Column(JSON, nullable=True)

    def to_dict(self) -> dict:
        data = dict(self.record_json) if isinstance(self.record_json, dict) else {}
        data.update({
            "student_id": self.student_id,
            "name": self.name,
            "normalized_name": self.normalized_name,
            "block": self.block,
            "room_number": self.room_number,
            "is_active": self.is_active,
            "registration_source": self.registration_source,
            "identity_verification": self.identity_verification,
            "registered_at": self.registered_at,
            "last_login_at": self.last_login_at,
            "provisioned_at": self.provisioned_at,
            "provisioned_by": self.provisioned_by,
            "updated_at": self.updated_at,
        })
        return data


class RevokedTokenModel(Base):
    """Global JWT Revocation List (persists across serverless cold starts)."""
    __tablename__ = "fipp_revoked_tokens"

    token_hash = Column(String(64), primary_key=True)
    revoked_at = Column(String(64), nullable=False)


class CampusBlocksStoreModel(Base):
    """Persistent Administrator Campus Block & Floor Reference Overrides."""
    __tablename__ = "fipp_campus_blocks_store"

    store_key = Column(String(32), primary_key=True, default="default")
    blocks_json = Column(JSON, nullable=False, default=list)
    updated_at = Column(String(64), nullable=True)


class UploadedBlobModel(Base):
    """Metadata index mapping complaint attachment filenames to Vercel Blob objects."""
    __tablename__ = "fipp_uploaded_blobs"

    stored_filename = Column(String(255), primary_key=True)
    original_filename = Column(String(255), nullable=False)
    blob_pathname = Column(String(512), nullable=False)
    blob_url = Column(Text, nullable=False)
    access_mode = Column(String(16), nullable=False, default="private")
    sha256 = Column(String(64), nullable=False)
    size_bytes = Column(Integer, nullable=False)
    media_type = Column(String(64), nullable=False)
    created_at = Column(String(64), nullable=False)


class AppSettingModel(Base):
    """Persistent key-value operational configuration (e.g. MCPI weights)."""
    __tablename__ = "fipp_app_settings"

    setting_key = Column(String(64), primary_key=True)
    setting_json = Column(JSON, nullable=False, default=dict)
    updated_at = Column(String(64), nullable=True)
