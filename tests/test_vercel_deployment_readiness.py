"""
FIPP 2.0 — Vercel Deployment & Persistent Storage Verification Suite.
Validates:
1. `vercel.json` configuration against Vercel Services + Vite SPA + FastAPI routing rules.
2. Full SQLAlchemy relational persistence round-trip (`FIPP_DATABASE_URL`) covering admin auth,
   token revocation, student registry, complaints CRUD, MCPI preservation, block overrides, and weights.
3. Vercel Blob integration with authenticated student ownership isolation on `/api/uploads/{filename}`.
4. Idempotent storage migration preserving existing local JSON complaints & accounts losslessly.
5. Explicit Vercel serverless guard refusing silent ephemeral JSON fallback when DB is unconfigured.
"""
from __future__ import annotations

import io
import json
import secrets
import types
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.api.deps import reset_rate_limiter
from app.core import security
from app.main import app
from app.migrate_storage import migrate_existing_stores
from app.services.location_service import location_service
from app.services.ml_service import ml_service
from app.services.storage_backend import load_complaints_db, reset_db_cache


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color="green").save(buf, format="PNG")
    return buf.getvalue()


def test_vercel_json_services_configuration():
    """Verifies root vercel.json conforms to Vercel Services schema and required routing."""
    cfg_path = Path(__file__).resolve().parent.parent / "vercel.json"
    assert cfg_path.is_file(), "Root vercel.json must exist"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    services = cfg.get("services", {})
    assert services["frontend"]["root"] == "frontend"
    assert services["frontend"]["framework"] == "vite"
    assert any(
        r["source"] == "/(.*)" and r["destination"] == "/index.html"
        for r in services["frontend"].get("rewrites", [])
    )

    assert services["backend"]["root"] == "."
    assert services["backend"]["framework"] == "fastapi"
    assert services["backend"]["entrypoint"] == "app.main:app"

    rewrites = cfg.get("rewrites", [])
    assert len(rewrites) >= 3
    assert rewrites[0] == {"source": "/api", "destination": {"service": "backend"}}
    assert rewrites[1] == {"source": "/api/(.*)", "destination": {"service": "backend"}}
    assert rewrites[2] == {"source": "/(.*)", "destination": {"service": "frontend"}}


def test_sqlalchemy_persistent_storage_end_to_end(tmp_path: Path, monkeypatch):
    """Validates auth, revocation, students, complaints, blocks, and weights against SQLAlchemy DB."""
    db_file = tmp_path / "fipp_vercel_sim.db"
    monkeypatch.setenv("FIPP_DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    reset_rate_limiter()
    reset_db_cache()
    security._REVOKED_TOKENS.clear()

    try:
        client = TestClient(app)

        # 1. Health reports database persistence cleanly
        health = client.get("/api/health")
        assert health.status_code == 200
        hdata = health.json()
        assert hdata["status"] == "healthy"
        assert hdata["datastore"]["type"] == "sqlite"
        assert "path" not in hdata["datastore"]

        # 2. Admin bootstrap + password rotation + token revocation across cold cache resets
        boot = security.bootstrap_initial_admin()
        assert boot["created"] is True
        new_pwd = f"VercelProd!{secrets.token_hex(5)}A1"

        res_temp = client.post(
            "/api/auth/login",
            json={"username": boot["username"], "password": boot["temporary_password"]},
        )
        assert res_temp.status_code == 200
        temp_token = res_temp.json()["access_token"]

        res_chg = client.post(
            "/api/auth/change-password",
            headers={"Authorization": f"Bearer {temp_token}"},
            json={"current_password": boot["temporary_password"], "new_password": new_pwd},
        )
        assert res_chg.status_code == 200
        admin_token = res_chg.json()["access_token"]

        # Simulate cold start clearing in-memory caches; old token stays revoked via DB
        reset_db_cache()
        security._REVOKED_TOKENS.clear()
        assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {temp_token}"}).status_code == 401
        assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200

        # 3. Student self-registration & complaint creation preserving all fields
        r_stu = client.post(
            "/api/auth/student/login",
            json={"student_name": "Aarav Mehta", "student_id": "00123456"},
        )
        assert r_stu.status_code == 200
        stu_token = r_stu.json()["access_token"]
        stu_hdr = {"Authorization": f"Bearer {stu_token}"}
        adm_hdr = {"Authorization": f"Bearer {admin_token}"}

        future_date = (date.today() + timedelta(days=2)).isoformat()
        submit_res = client.post(
            "/api/student/complaints/submit",
            headers=stu_hdr,
            json={
                "category_type": "Maintenance / Electrical Complaints",
                "message_type": "Grievance",
                "category": "Electricity",
                "sub_category": "Power socket fault",
                "specific_categories": ["Sparking socket"],
                "building": "Block 57",
                "block_id": "BLK-57",
                "floor_id": "BLK-57-F2",
                "floor_label": "Second Floor",
                "room_type": "Room No",
                "room_number": "204",
                "contact_number": "9876543210",
                "availability_date": future_date,
                "time_slot": "10:00 AM - 12:00 PM",
                "description": "Sparking electrical outlet near computer lab bench.",
                "declarations_accepted": True,
            },
        )
        assert submit_res.status_code == 200, submit_res.text
        cid = submit_res.json()["token"]
        assert cid == "CMP-2026-001"

        # 4. Simulate cold start again and verify admin transition + reopen + reports + CSV export
        reset_db_cache()
        patch_res = client.patch(
            f"/api/admin/complaints/{cid}",
            headers=adm_hdr,
            json={"status": "Resolved", "remarks": "Replaced wall socket and verified earthing."},
        )
        assert patch_res.status_code == 200
        detail = patch_res.json()
        assert detail["floor_id"] == "BLK-57-F2"
        assert detail["mcpi_details"]["priority_score"] > 0

        reopen_res = client.post(
            f"/api/admin/complaints/{cid}/reopen",
            headers=adm_hdr,
            json={"remarks": "Follow-up inspection requested."},
        )
        assert reopen_res.status_code == 200
        assert reopen_res.json()["status"] == "Under Review"
        assert reopen_res.json()["is_reopened"] is True

        csv_res = client.get("/api/admin/reports/export", headers=adm_hdr)
        assert csv_res.status_code == 200
        assert cid in csv_res.text
        assert "Aarav Mehta" not in csv_res.text

        # 5. Campus block override & MCPI weights persistence
        blk_res = client.put(
            "/api/admin/locations/blocks/BLK-3",
            headers=adm_hdr,
            json={
                "display_name": "Block 3",
                "block_category": "Academic",
                "floor_labels": ["Ground Floor", "First Floor"],
                "verification_status": "verified",
            },
        )
        assert blk_res.status_code == 200
        reset_db_cache()
        blk3 = location_service.get_block("Block 3")
        assert blk3 is not None and blk3["floor_count"] == 2

        w_res = client.post(
            "/api/settings/weights",
            headers=adm_hdr,
            json={
                "severity": 0.4,
                "location_criticality": 0.25,
                "recurrence_probability": 0.2,
                "impact_population": 0.15,
            },
        )
        assert w_res.status_code == 200
        reset_db_cache()
        assert ml_service.get_priority_weights().severity == 0.4
    finally:
        reset_db_cache()
        security._REVOKED_TOKENS.clear()


def test_vercel_blob_upload_and_ownership_rbac(tmp_path: Path, monkeypatch):
    """Validates Vercel Blob upload/download persistence with strict owner-only access."""
    db_file = tmp_path / "fipp_blob_sim.db"
    monkeypatch.setenv("FIPP_DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "vercel_blob_rw_test_token")
    reset_rate_limiter()
    reset_db_cache()

    fake_blob_store: dict[str, tuple[bytes, str]] = {}

    class FakePutResult:
        def __init__(self, url: str, pathname: str):
            self.url = url
            self.download_url = url
            self.pathname = pathname
            self.content_type = "image/png"
            self.content_disposition = "inline"
            self.etag = "fake-etag"

    class FakeGetResult:
        def __init__(self, body: bytes):
            self.body = body
            self.metadata = {}

    def fake_put_blob(pathname, body, *, access, content_type=None, add_random_suffix=False, allow_overwrite=False, **kwargs):
        url = f"https://example.private.blob.vercel-storage.com/{pathname}"
        fake_blob_store[url] = (bytes(body), access)
        fake_blob_store[pathname] = (bytes(body), access)
        return FakePutResult(url, pathname)

    def fake_get_blob(url_or_pathname, *, access, **kwargs):
        item = fake_blob_store.get(url_or_pathname)
        if not item:
            from vercel.blob.errors import BlobNotFoundError
            raise BlobNotFoundError("Not found")
        return FakeGetResult(item[0])

    import vercel.blob.sync as vbs
    monkeypatch.setattr(vbs, "put_blob", fake_put_blob)
    monkeypatch.setattr(vbs, "get_blob", fake_get_blob)

    try:
        client = TestClient(app)
        s1 = client.post("/api/auth/student/login", json={"student_name": "Student One", "student_id": "00112233"}).json()
        s2 = client.post("/api/auth/student/login", json={"student_name": "Student Two", "student_id": "00445566"}).json()
        hdr1 = {"Authorization": f"Bearer {s1['access_token']}"}
        hdr2 = {"Authorization": f"Bearer {s2['access_token']}"}

        raw_png = _png_bytes()
        up_res = client.post(
            "/api/uploads/photo",
            headers=hdr1,
            files={"file": ("defect.png", raw_png, "image/png")},
        )
        assert up_res.status_code == 200
        up_json = up_res.json()
        stored_name = up_json["stored_filename"]
        assert stored_name in str(list(fake_blob_store.keys()))

        # Link upload to Student One's complaint
        future_date = (date.today() + timedelta(days=2)).isoformat()
        sub_res = client.post(
            "/api/student/complaints/submit",
            headers=hdr1,
            json={
                "category_type": "Maintenance / Electrical Complaints",
                "message_type": "Grievance",
                "category": "Electricity",
                "building": "Block 57",
                "block_id": "BLK-57",
                "floor_id": "BLK-57-F1",
                "floor_label": "First Floor",
                "room_type": "Room No",
                "room_number": "101",
                "contact_number": "9876543210",
                "availability_date": future_date,
                "time_slot": "10:00 AM - 12:00 PM",
                "description": "Faulty ceiling light fixture with attachment.",
                "photo_stored_filename": stored_name,
                "photo_sha256": up_json["sha256"],
                "declarations_accepted": True,
            },
        )
        assert sub_res.status_code == 200

        # Simulate cold start and enforce ownership isolation
        reset_db_cache()
        assert client.get(f"/api/uploads/{stored_name}", headers=hdr2).status_code == 403
        own_get = client.get(f"/api/uploads/{stored_name}", headers=hdr1)
        assert own_get.status_code == 200
        assert own_get.content == raw_png
    finally:
        reset_db_cache()


def test_storage_migration_preserves_existing_records_idempotently(tmp_path: Path, monkeypatch):
    """Verifies dry-run, SHA-256 backup, and idempotent migration of local seed complaints & accounts."""
    db_file = tmp_path / "fipp_migrate_sim.db"
    backup_dir = tmp_path / "backup_snapshot"
    monkeypatch.setenv("FIPP_DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    reset_db_cache()

    try:
        dry = migrate_existing_stores(dry_run=True, backup_dir=backup_dir, create_backup=True)
        assert dry["dry_run"] is True
        assert dry["complaints_inserted"] == 7
        assert dry["inspection"]["compatibility"]["postgres_schema_compatible"] is True
        assert dry["inspection"]["compatibility"]["attachments_valid_images"] is True
        assert dry["backup"]["json_files_backed_up"] >= 3
        manifest = json.loads(Path(dry["backup"]["manifest_file"]).read_text(encoding="utf-8"))
        assert "processed/complaints.json" in manifest["sha256"]
        # Dry run must leave target DB untouched
        assert load_complaints_db() == []

        first = migrate_existing_stores()
        assert first["dry_run"] is False
        assert first["complaints_inserted"] == 7
        assert first["complaints_total"] == 7
        assert first["admin_bootstrapped_migrated"] is True
        assert first["students_inserted"] >= 1

        # Re-running migration must remain idempotent
        second = migrate_existing_stores()
        assert second["complaints_inserted"] == 0
        assert second["complaints_total"] == 7
        assert second["admin_bootstrapped_migrated"] is False
        assert second["students_inserted"] == 0
    finally:
        reset_db_cache()


def test_vercel_guard_blocks_silent_ephemeral_writes_without_db(monkeypatch):
    """When VERCEL=1 is active without POSTGRES_URL, /api/health reports unconfigured and writes fail loudly."""
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("FIPP_DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_PRISMA_URL", raising=False)
    reset_rate_limiter()
    reset_db_cache()

    client = TestClient(app)
    health = client.get("/api/health").json()
    assert health["status"] == "degraded"
    assert health["datastore"]["status"] == "unconfigured"

    stu_res = client.post(
        "/api/auth/student/login",
        json={"student_name": "Ephemeral Guard Student", "student_id": "00998877"},
    )
    assert stu_res.status_code == 500
