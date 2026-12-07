"""
FIPP 2.0 — Core Configuration Module.
Centralizes environment settings, security keys, token lifetimes, CORS origins,
Vercel serverless persistence detection, and filesystem fallback paths.
"""
import os
import secrets
from pathlib import Path
from typing import List

# Base filesystem directories
CURRENT_DIR = Path(__file__).resolve().parent
APP_DIR = CURRENT_DIR.parent
PROJECT_ROOT = APP_DIR.parent
SMART_CAMPUS_DIR = PROJECT_ROOT / "smart-campus-facility-prediction"

# Runtime environment mode: development | test | pilot | production
FIPP_ENV = os.environ.get("FIPP_ENV", "development").strip().lower()
IS_VERCEL = os.environ.get("VERCEL", "").strip() == "1" or bool(os.environ.get("VERCEL_ENV", "").strip())
IS_STRICT_DEPLOY = FIPP_ENV in {"pilot", "production", "prod", "staging"}

# Cryptographic Secret & Salt Configuration (zero hardcoded fallback literals)
_env_jwt_secret = os.environ.get("FIPP_JWT_SECRET", "").strip()
_env_auth_salt = os.environ.get("FIPP_AUTH_SALT", "").strip()

if IS_STRICT_DEPLOY:
    if not _env_jwt_secret or len(_env_jwt_secret) < 32:
        raise RuntimeError(
            "FIPP_JWT_SECRET must be set to a strong (>=32 char) secret in pilot/production environments."
        )
    if not _env_auth_salt or len(_env_auth_salt) < 16:
        raise RuntimeError(
            "FIPP_AUTH_SALT must be set to a strong (>=16 char) salt in pilot/production environments."
        )

# In non-strict local dev/test without env vars, generate ephemeral per-process cryptographic material
JWT_SECRET_KEY = _env_jwt_secret or secrets.token_urlsafe(48)
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("FIPP_ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.environ.get("FIPP_REFRESH_TOKEN_EXPIRE_DAYS", "7"))

# Password Hashing Configuration (OWASP PBKDF2-HMAC-SHA256)
OWASP_PBKDF2_ITERATIONS = 600_000
LEGACY_PBKDF2_ITERATIONS = 100_000
AUTH_SALT = _env_auth_salt.encode("utf-8") if _env_auth_salt else secrets.token_bytes(32)


def _normalize_database_url(raw_url: str) -> str:
    """Normalizes Postgres connection strings (`postgres://`) for SQLAlchemy 2.0."""
    cleaned = (raw_url or "").strip()
    if not cleaned:
        return ""
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg2://" + cleaned[len("postgres://"):]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg2://" + cleaned[len("postgresql://"):]
    return cleaned


def get_database_url() -> str:
    """Returns configured SQLAlchemy database URL (PostgreSQL in production, optional SQLite in tests)."""
    for env_name in ("FIPP_DATABASE_URL", "POSTGRES_URL", "DATABASE_URL", "POSTGRES_PRISMA_URL"):
        val = os.environ.get(env_name, "").strip()
        if val:
            return _normalize_database_url(val)
    return ""


def get_blob_token() -> str:
    """Returns Vercel Blob read-write token if configured."""
    for env_name in ("BLOB_READ_WRITE_TOKEN", "VERCEL_BLOB_READ_WRITE_TOKEN"):
        val = os.environ.get(env_name, "").strip()
        if val:
            return val
    return ""


def has_blob_storage() -> bool:
    """Checks whether Vercel Blob credentials (token or Vercel OIDC store binding) are configured."""
    if get_blob_token():
        return True
    has_oidc = bool(os.environ.get("VERCEL_OIDC_TOKEN", "").strip())
    has_store_id = bool(os.environ.get("BLOB_STORE_ID", "").strip())
    return has_oidc and has_store_id


# Data & Identity Store Paths (local JSON/disk fallback for dev/tests)
_env_data_file = os.environ.get("FIPP_DATA_FILE", "").strip()
_env_upload_dir = os.environ.get("FIPP_UPLOAD_DIR", "").strip()
_env_admin_store = os.environ.get("FIPP_ADMIN_STORE_FILE", "").strip()
_env_student_registry = os.environ.get("FIPP_STUDENT_REGISTRY_FILE", "").strip()
_env_blocks_file = os.environ.get("FIPP_CAMPUS_BLOCKS_FILE", "").strip()

PRIMARY_JSON_DATA_FILE = (
    Path(_env_data_file)
    if _env_data_file
    else (SMART_CAMPUS_DIR / "data" / "processed" / "complaints.json")
)
HISTORICAL_CSV_DATA_FILE = APP_DIR / "data" / "campus_complaints_dataset.csv"
SQLITE_DB_PATH = APP_DIR / "data" / "fipp_relational.db"
UPLOAD_DIR = Path(_env_upload_dir) if _env_upload_dir else (SMART_CAMPUS_DIR / "data" / "uploads")

ADMIN_ACCOUNTS_FILE = (
    Path(_env_admin_store)
    if _env_admin_store
    else (SMART_CAMPUS_DIR / "data" / "processed" / "admin_accounts.json")
)
STUDENT_REGISTRY_FILE = (
    Path(_env_student_registry)
    if _env_student_registry
    else (SMART_CAMPUS_DIR / "data" / "processed" / "student_registry.json")
)
CAMPUS_BLOCKS_SEED_FILE = APP_DIR / "data" / "campus_blocks_reference.json"
CAMPUS_BLOCKS_OVERRIDE_FILE = (
    Path(_env_blocks_file)
    if _env_blocks_file
    else (SMART_CAMPUS_DIR / "data" / "processed" / "campus_blocks_override.json")
)


def _build_cors_origins() -> List[str]:
    """Builds trusted CORS origin list (explicit hosts + Vercel deployment hosts, never wildcard '*')."""
    origins: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]
    for vercel_env_var in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        host = os.environ.get(vercel_env_var, "").strip()
        if host:
            origin = host if host.startswith(("http://", "https://")) else f"https://{host}"
            if origin not in origins:
                origins.append(origin)

    env_cors = os.environ.get("FIPP_CORS_ORIGINS", "").strip()
    if env_cors:
        custom = [o.strip() for o in env_cors.split(",") if o.strip() and o.strip() != "*"]
        for origin in origins:
            if origin not in custom and origin.startswith("https://"):
                custom.append(origin)
        return custom
    return origins


CORS_ORIGINS: List[str] = _build_cors_origins()


def is_vercel_runtime() -> bool:
    """Runtime check for Vercel serverless execution environment."""
    return os.environ.get("VERCEL", "").strip() == "1" or bool(os.environ.get("VERCEL_ENV", "").strip())


# Ensure local directories exist ONLY when local disk stores apply and FS is writable
if not is_vercel_runtime():
    for _dir in (
        PRIMARY_JSON_DATA_FILE.parent,
        UPLOAD_DIR,
        ADMIN_ACCOUNTS_FILE.parent,
        STUDENT_REGISTRY_FILE.parent,
        CAMPUS_BLOCKS_OVERRIDE_FILE.parent,
    ):
        try:
            _dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
