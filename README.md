# FIPP 2.0 — Facility Issue Prediction & Prioritisation Platform

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19.3-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-7.x-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Tailwind CSS v4](https://img.shields.io/badge/Tailwind%20CSS-v4-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-TF--IDF%20%2B%20NB-F7931E?logo=scikit-learn&logoColor=white)](https://scikit-learn.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Live Demo:** [https://smart-campus-facility-issue-predict.vercel.app](https://smart-campus-facility-issue-predict.vercel.app)

**FIPP 2.0** is a full-stack campus facility operations and maintenance triage platform designed to connect student facility requests with campus engineering squads through structured taxonomy classification, deterministic multi-criteria priority scoring, strict role-based isolation, and auditable resolution workflows.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Problem Statement](#problem-statement)
- [Project Objectives](#project-objectives)
- [Key Features](#key-features)
- [Application Preview](#application-preview)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Complete Application Workflow](#complete-application-workflow)
- [Machine Learning & Prioritisation Methodology](#machine-learning--prioritisation-methodology)
- [MCPI Formula & Verified Criteria](#mcpi-formula--verified-criteria)
- [Project Directory Structure](#project-directory-structure)
- [Prerequisites & Installation](#prerequisites--installation)
- [Environment Configuration](#environment-configuration)
- [Running the Application Locally](#running-the-application-locally)
- [API Documentation & Key Endpoints](#api-documentation--key-endpoints)
- [Database & Data Storage Architecture](#database--data-storage-architecture)
- [Testing & Validation](#testing--validation)
- [Security Considerations](#security-considerations)
- [Current Limitations & Future Improvements](#current-limitations--future-improvements)
- [Contributors & Acknowledgments](#contributors--acknowledgments)
- [License](#license)

---

## Project Overview

University campuses operate across academic blocks, laboratories, libraries, hospitals, residential hostels, and administrative complexes where maintenance incidents vary sharply in urgency and operational impact. **FIPP 2.0** modernizes campus grievance handling into a unified client-server platform:

- **Decoupled Full-Stack Architecture (`frontend/` + `app/`):** A React 19 + TypeScript single-page application communicating via JWT-authenticated REST APIs with a FastAPI backend.
- **Role-Isolated Workflows:** A **Student Grievance Portal** for structured complaint intake and real-time lifecycle tracking, paired with a 6-section **Administrator Control Centre** for triage, squad dispatch, operational analytics, and directory governance.
- **Transparent Prioritisation & Honest Diagnostics:** Ticket ranking is driven by a deterministic, rule-based **4-Factor Multi-Criteria Priority Index (MCPI)** (`0–100`), complemented by auxiliary in-memory Scikit-Learn (`TfidfVectorizer + MultinomialNB`) telemetry baselines and strict capability guards that explicitly report `"Unavailable"` when serialized model artifacts or longitudinal failure telemetry are absent.

---

## Problem Statement

Large campus facilities routinely rely on ad-hoc channels (emails, paper logs, or unstructured forms) to capture infrastructure faults. This creates four operational bottlenecks:

1. **Unstructured Issue Intake:** Free-text reports lack standardized equipment categories, sub-categories, and verified building/floor metadata, delaying squad routing.
2. **FIFO Instead of Risk-Based Triage:** Critical electrical hazards or server-room cooling failures wait behind cosmetic repairs when tickets are processed strictly chronologically.
3. **Lack of Transparency & Auditability:** Students lack visibility into repair stages, while administrators lack immutable remarks trails, reopening histories, and SLA/turnaround metrics.
4. **Black-Box AI Overclaiming:** Many prototype platforms display opaque or fabricated ML/SHAP scores without trained artifacts or longitudinal asset data, eroding operational trust.

---

## Project Objectives

- Standardize campus maintenance intake through a **cascading 19-category Maintenance / Electrical hierarchy** (plus Academic & Administrative classifications) and structured **Campus Block & Floor** validation.
- Enforce **strict server-side Role-Based Access Control (RBAC)** and per-student data isolation so students manage only their own tickets while internal MCPI weights and triage scores remain restricted to administrators.
- Rank incoming tickets reproducibly using the **4-Factor MCPI engine**, decomposing every score into inspectable point contributions (`pts`).
- Provide **complete operational lifecycle governance** (`Submitted` -> `Under Review` -> `Assigned` -> `In Progress` -> `Resolved`, plus `Withdrawn` and `Reopen`) with immutable audit entries and mandatory closing remarks.
- Maintain **strict engineering honesty** regarding ML capabilities: clearly separate deterministic rule-based MCPI scoring from auxiliary baseline classifiers and explicitly disable unsupported SHAP or failure-window forecasts until trained artifacts exist.

---

## Key Features

| Module | Capability | Implementation Highlights |
| :--- | :--- | :--- |
| **Authentication & RBAC** | Dual-portal gateway & JWT sessions | Admin PBKDF2-HMAC-SHA256 (`600,000` iterations) with mandatory first-login password change; Student Name + 8-digit string ID (`^\d{8}$`, preserving leading zeroes); persistent token revocation & sliding-window IP rate limiting. |
| **Student Grievance Portal** | Mandatory declarations & 3-step intake | Session-gated 3-declaration agreement; cascading Category -> Sub-Category -> Specific Options; cascading Block -> Floor validation; future inspection date & 2-hour slot picker; `sessionStorage` draft persistence. |
| **Secure Evidence Uploads** | Verified PNG/JPEG defect attachments | Validates binary magic bytes (`PNG`/`JPEG`), Pillow `Image.verify()` raster integrity, 10 MB size ceiling, SHA-256 digesting, randomized filenames, and JWT owner/admin-only download access. |
| **Student Ticket Lifecycle** | Real-time tracking & feedback | Sequential `CMP-2026-XXX` token generation; 5-stage visual progress stepper; open-ticket withdrawal with reason; 1–5 star post-resolution satisfaction feedback. |
| **Admin Control Centre** | 6-section operational workspace | Dedicated views for **Overview**, **All Requests**, **New / Unassigned**, **In Progress**, **Resolved**, and **Reports** with multi-filter search, sorting, and pagination. |
| **Triage & Audit Drawer** | Slide-over inspection & dispatch | Technician (`allotted_person`) & squad (`department`) assignment; mandatory closing remarks on `Resolved`; ticket reopening (`Resolved` -> `Under Review` preserving original closure); immutable `remarks_history`. |
| **Directory Governance** | Student & block/floor administration | Admin modal (`AdminDirectoryModal`) and endpoints to enroll/activate/deactivate/rename 8-digit students and configure or verify campus block floor hierarchies. |
| **Analytics & Reporting** | Executive metrics & PII-redacted export | Live KPIs, Daily/Weekly/Monthly trends, Category Pareto, Location Hotspots, Open Queue Aging (`<24h`, `1–3d`, `3–7d`, `>7d`), Assignment Workload Balance, and CSV export redacting student PII by default. |
| **Dataset & Migration Tools** | Historical analytics & schema dry-run | Pandas-backed management of a 5,500-record historical CSV archive (isolated from live tickets) plus non-destructive SQLAlchemy 2.0 in-memory SQLite migration dry-run inspection. |

---

## Application Preview

All screenshots below are captured from the running FIPP 2.0 React + FastAPI application (`FIPP_2.0_LinkedIn_Showcase/screenshots/`):

### 1. Public Landing & Authentication Gateway

| Public Landing Page | Role-Based Sign-In Portal |
| :---: | :---: |
| ![FIPP 2.0 Public Landing Page](FIPP_2.0_LinkedIn_Showcase/screenshots/01_landing_page.png) | ![FIPP 2.0 Sign-In Portal](FIPP_2.0_LinkedIn_Showcase/screenshots/02_student_login_portal.png) |

### 2. Student Grievance Portal

| Cascading Query Intake & Block/Floor Selection | Student Complaint History & 5-Stage Lifecycle |
| :---: | :---: |
| ![Student Raise a Query Form](FIPP_2.0_LinkedIn_Showcase/screenshots/03_student_raise_query_form.png) | ![Student Complaint History Modal](FIPP_2.0_LinkedIn_Showcase/screenshots/04_student_history_lifecycle.png) |

### 3. Administrator Control Centre & MCPI Inspector

| Executive Operations Overview | All Requests Ledger with MCPI Scores |
| :---: | :---: |
| ![Admin Executive Overview](FIPP_2.0_LinkedIn_Showcase/screenshots/05_admin_overview_dashboard.png) | ![Admin All Requests Queue](FIPP_2.0_LinkedIn_Showcase/screenshots/06_admin_all_requests_queue.png) |

| MCPI Breakdown & Honest SHAP Status Drawer | Operational Reports & PII-Redacted Export |
| :---: | :---: |
| ![Admin MCPI Inspector Drawer](FIPP_2.0_LinkedIn_Showcase/screenshots/07_admin_mcpi_inspector_drawer.png) | ![Admin Reports and Analytics](FIPP_2.0_LinkedIn_Showcase/screenshots/09_admin_reports_analytics.png) |

---

## Technology Stack

| Layer | Technologies & Libraries | Purpose |
| :--- | :--- | :--- |
| **Frontend UI (FIPP 2.0)** | React `19.3`, TypeScript `~7.0`, Tailwind CSS `v4.3`, Vite `8.3` | Responsive SPA for Student Portal & 6-section Admin Control Centre. |
| **Routing, Forms & Icons** | React Router `v7`, React Hook Form `v7`, Zod `v4`, Lucide React | Protected role routes, schema-backed validation, accessible iconography. |
| **Backend API** | Python `3.13` (3.11+ compatible), FastAPI `0.165`, Uvicorn (`--workers 1`), Pydantic `v2` | RESTful APIs, OpenAPI/Swagger docs, request/response contract enforcement. |
| **Security & Auth** | PyJWT `2.15`, `hashlib.pbkdf2_hmac` (SHA-256), Pillow `13.0` | Signed access/refresh JWTs, PBKDF2 hashing, magic-byte raster image verification. |
| **ML & Data Processing** | Scikit-Learn `1.9`, Pandas `3.1`, NumPy `2.5` | In-memory TF-IDF + MultinomialNB baselines and 5,500-record CSV analytics. |
| **Persistence & Migration** | Atomic JSON (`threading.RLock` + `os.replace`), SQLAlchemy `2.1` | Thread-safe live operational stores + SQLite/PostgreSQL dry-run schema validation. |
| **Testing & Quality** | Pytest `9.2`, Vitest `5.1`, Testing Library, Oxlint `1.90`, Puppeteer Core, `unittest` | Unit, integration, linting, performance benchmarking, and E2E browser verification. |

---

## System Architecture

FIPP 2.0 separates the React TypeScript presentation tier from the Python FastAPI business logic, security boundaries, and atomic file-backed persistence layers.

```mermaid
flowchart TB
    subgraph Client["Presentation Tier"]
        SPA["React 19 + TypeScript SPA\n(Vite :5173 / Production Build)"]
    end

    subgraph Gateway["API & Security Layer (FastAPI + Uvicorn --workers 1 :8000)"]
        SEC_HDR["Security Headers & Explicit CORS Middleware"]
        DEPS["RBAC & Rate Limiters\n(require_admin / require_student / JWT + Revocation)"]
        ROUTERS["REST Routers\n(/api/auth, /api/taxonomy, /api/student,\n/api/admin, /api/uploads, /api/ml, /api/settings)"]
    end

    subgraph Domain["Core Python Services"]
        CS["ComplaintService\n(Lifecycle, Tokens, Heuristic Triage, 4-Factor MCPI)"]
        IS["IntelligenceService\n(MCPI Explanation & Artifact/SHAP Guard)"]
        AS["AnalyticsService\n(KPIs, Trends, Pareto, Workload, PII-Redacted CSV)"]
        TS["TaxonomyService & LocationService\n(19-Category Hierarchy & Block/Floor Validation)"]
        US["UploadService & MigrationService\n(Magic-Byte Verify & SQLAlchemy Dry-Run)"]
        MLS["MLService — Auxiliary Baselines\n(TF-IDF + MultinomialNB NLP & Severity)"]
    end

    subgraph Storage["Persistence & Data Stores"]
        JSON_LIVE[("complaints.json\n(Live Operational Ledger)")]
        JSON_AUTH[("admin_accounts.json,\nstudent_registry.json, revoked_tokens.json")]
        JSON_BLK[("campus_blocks_reference.json &\ncampus_blocks_override.json")]
        UPLOADS[("data/uploads/\n(Verified PNG / JPEG)")]
        CSV_HIST[("campus_complaints_dataset.csv\n(5,500 Historical Records, Isolated)")]
        MODELS_DIR[("models/\n(.gitkeep — No Serialized Artifacts)")]
    end

    SPA -->|"HTTP/HTTPS + REST + Bearer JWT"| SEC_HDR
    SEC_HDR --> DEPS
    DEPS --> ROUTERS
    ROUTERS --> CS
    ROUTERS --> IS
    ROUTERS --> AS
    ROUTERS --> TS
    ROUTERS --> US
    ROUTERS --> MLS

    CS <--> JSON_LIVE
    CS --> TS
    DEPS <--> JSON_AUTH
    TS <--> JSON_BLK
    US <--> UPLOADS
    IS --> MODELS_DIR
    IS --> CS
    IS --> MLS
    AS --> CS
    ROUTERS -->|"/api/admin/dataset/*"| CSV_HIST
```

---

## Complete Application Workflow

The end-to-end operational lifecycle connects student intake, deterministic prioritization, administrative dispatch, and post-resolution verification:

```mermaid
sequenceDiagram
    autonumber
    actor Student
    participant UI as React Frontend
    participant API as FastAPI Backend
    participant MCPI as ComplaintService / MCPI
    actor Admin as Campus Administrator

    Student->>UI: Enter Name + 8-digit ID ("00123456")
    UI->>API: POST /api/auth/student/login
    API-->>UI: JWT Access + Refresh Tokens (role: student)
    Student->>UI: Accept 3 Mandatory Declarations
    Student->>UI: Fill cascading Category, Block/Floor, Slot & Upload Photo
    UI->>API: POST /api/uploads/photo (PNG/JPEG magic-byte check)
    API-->>UI: stored_filename + sha256
    UI->>API: POST /api/student/complaints/submit
    API->>MCPI: Validate Block/Floor, Infer Attributes, Compute MCPI (0-100)
    MCPI-->>API: Assign CMP-2026-XXX with status Submitted
    API-->>UI: Confirmation Token (MCPI hidden from Student)

    Admin->>UI: Sign in (fipp.admin + PBKDF2 password check)
    UI->>API: GET /api/admin/complaints & /api/admin/intelligence/complaint/{id}
    API-->>UI: Priority-ranked Ledger + 4-Factor MCPI Breakdown + SHAP Status
    Admin->>UI: Assign Squad/Technician & Update Status to Resolved (with Remarks)
    UI->>API: PATCH /api/admin/complaints/{id}
    API-->>UI: Appends immutable entry to remarks_history

    Student->>UI: Inspect History -> Submit 1-5 Star Feedback (or Reopen by Admin)
    UI->>API: POST /api/student/complaints/{id}/feedback
```

### Lifecycle States

- **`Submitted`** -> **`Under Review`** -> **`Assigned`** -> **`In Progress`** -> **`Resolved`**
- **`Withdrawn`**: Student can withdraw any non-resolved complaint (`POST /api/student/complaints/{id}/withdraw`), locking further status changes.
- **`Reopen`**: Administrator can reopen a `Resolved` ticket (`POST /api/admin/complaints/{id}/reopen`), transitioning it back to `Under Review` while preserving `original_resolved_at`, `original_resolved_by`, and `previous_closing_remarks`.

---

## Machine Learning & Prioritisation Methodology

FIPP 2.0 maintains a strict boundary between **production priority scoring**, **auxiliary in-memory ML baselines**, and **disabled/prototype features**.

### 1. Authoritative Production Prioritisation (Rule-Based, Non-ML)

All live complaints submitted through `/api/student/complaints/submit` are evaluated deterministically inside `ComplaintService` (`app/services/complaint_service.py`):

1. **Heuristic Attribute Inference (`predict_issue_attributes`):** Scans complaint title, description, category, and building using deterministic keyword rules:
   - **Severity:** `Critical` (`spark`, `fire`, `smoke`, `shock`, `burst`, `flood`, `gush`, `burn`, `collapse`), `High` (electrical category or `trip`, `outage`, `blackout`, `overflow`, `no water`, `short`), `Medium` (plumbing/water or `leak`, `choke`, `sensor`, `tap`, `drain`, or washroom/garbage `overflow`), else `Low`.
   - **Location Type:** Maps keywords (`server`/`data center` -> `Server Room`, `chem` -> `Chemistry Lab`, `lab`/`computer` -> `Computer Lab`, `library` -> `Central Library`, `hostel` + `washroom` -> `Hostel Washroom`, `hostel`/`room` -> `Hostel Room`, `class`/`hall`/`lecture` -> `Lecture Hall`, fallback -> `Corridor / Common Area`).
   - **Recurrence & Impact Inputs:** `recurrence_risk` defaults to `0.65` (`Critical`/`High`) or `0.25`; `impact_scale` defaults to `0.80` (`Server Room`, `Computer Lab`, `Lecture Hall`) or `0.45`.
2. **MCPI Composite Calculation (`compute_mcpi`):** Computes the weighted `0–100` priority score, tier, and point breakdown.

### 2. Auxiliary Scikit-Learn Baselines (In-Memory Telemetry Only)

Two lightweight Scikit-Learn pipelines exist in `app/ml/` and run strictly in-memory on startup for `/api/ml/analyze` and `/api/ml/metrics` (`is_auxiliary_baseline: true`, `is_demo_evaluation: true`):

| Component | Algorithm & Pipeline | Training Corpus & Split | Verified Holdout Metrics | Production Status |
| :--- | :--- | :--- | :--- | :--- |
| **NLP Classifier** (`app/ml/nlp_classifier.py`) | `TfidfVectorizer(ngram_range=(1,2), max_features=500, sublinear_tf=True)` + `MultinomialNB(alpha=0.1)` | 70 hardcoded phrases across **7 legacy classes** (`56` train / `14` test, 80/20 stratified) | Accuracy: **`42.86%`** · Weighted F1: **`0.381`** | **Auxiliary telemetry only.** Not aligned with the 19-category Campus Taxonomy; not persisted to `.joblib`. |
| **Severity Estimator** (`app/ml/severity_model.py`) | `TfidfVectorizer(ngram_range=(1,2), max_features=350, sublinear_tf=True)` + `MultinomialNB(alpha=0.2)` + keyword hazard overrides | 32 hardcoded phrases across **4 severity tiers** (`24` train / `8` test, 75/25 stratified) | Accuracy: **`37.50%`** · Weighted F1: **`0.3333`** | **Auxiliary telemetry only.** No serialized model artifact or SHAP explainer. |

> **Important Verification Note:** FIPP 2.0 does **not** use XGBoost, Random Forest, Decision Tree, Logistic Regression, or deep learning models anywhere in the codebase.

### 3. Capability Guards: SHAP & Predictive Failure Forecasting

Legacy prototype modules (`app/ml/priority_engine.py`, `app/ml/shap_explainer.py`, `app/ml/predictive_engine.py`) remain in the codebase for compatibility, but `IntelligenceService` (`app/services/intelligence_service.py`) blocks them from surfacing fabricated predictions or attributions in production:

- **SHAP Explainability (`/api/ml/shap/{id}`, `/api/admin/intelligence/complaint/{id}`):** Inspects `smart-campus-facility-prediction/models/` for serialized artifacts (`.joblib`, `.pkl`, `.onnx`, `.pt`, `.h5`) and checks `importlib.util.find_spec("shap")`. Because `models/` contains only `.gitkeep` and `shap` is not installed, endpoints return `available: false, status: "unavailable"` with diagnostic reasoning rather than returning synthetic Shapley values.
- **Predictive Failure Forecasting (`/api/ml/predictive`, `/api/predictive-maintenance`):** Returns `available: false, status: "unavailable"` because live `complaints.json` records do not contain longitudinal asset failure telemetry (preventing static `PREDICTIVE_RISK_FORECASTS` in `app/data/sample_data.py` from being presented as live forecasts).

---

## MCPI Formula & Verified Criteria

The authoritative **Multi-Criteria Priority Index (MCPI)** is implemented identically in `app/services/complaint_service.py` and `smart-campus-facility-prediction/src/prediction/priority_scoring.py` (verified across all 3,150 parameter combinations in unit tests).

### Formula

$$\text{MCPI} = \text{round}\Big(\text{clip}\big(100 \times (0.35 S + 0.25 L + 0.25 R + 0.15 I),\; 0.0,\; 100.0\big),\; 1\Big)$$

Where each normalized input factor ($0.0 \le x \le 1.0$) contributes points up to its maximum weight allocation:

| Factor | Weight | Max Points | Verified Mapping / Scale |
| :--- | :---: | :---: | :--- |
| **Severity ($S$)** | `0.35` | `35.0 pts` | `Critical = 1.0`, `High = 0.75`, `Medium = 0.45`, `Low = 0.20` (fallback `0.40`) |
| **Location Criticality ($L$)** | `0.25` | `25.0 pts` | `Server Room / Data Center = 1.0`, `Exam Hall = 0.95`, `Chemistry Lab = 0.90`, `Computer Lab = 0.85`, `Lecture Hall / Hostel Mess = 0.80`, `Hostel Washroom = 0.75`, `Central Library = 0.70`, `Hostel Room = 0.60`, `Faculty Office = 0.55`, `Administrative Office = 0.50`, `Corridor / Common Area = 0.35`, `Campus Grounds = 0.25` (fallback `0.50`) |
| **Recurrence Risk ($R$)** | `0.25` | `25.0 pts` | Continuous clamped ratio $[0.0, 1.0]$ (default heuristic: `0.65` for Critical/High, `0.25` otherwise) |
| **Population Impact ($I$)** | `0.15` | `15.0 pts` | Continuous clamped ratio $[0.0, 1.0]$ (default heuristic: `0.80` for Server Room / Computer Lab / Lecture Hall, `0.45` otherwise) |

### Priority Classification Thresholds

| Priority Tier | Score Range | Operational Interpretation |
| :--- | :--- | :--- |
| **Critical** | `>= 75.0` | Immediate safety/infrastructure escalation |
| **High** | `50.0 – 74.9` | Urgent squad dispatch priority |
| **Medium** | `28.0 – 49.9` | Standard scheduled maintenance queue |
| **Low** | `< 28.0` | Routine upkeep & non-urgent repairs |

*(Note: `app/ml/priority_engine.py` contains a separate legacy 5-weight prototype `[0.35, 0.25, 0.20, 0.10, 0.10]` with thresholds `80 / 68 / 45` used only by the auxiliary `/api/ml/analyze` telemetry endpoint.)*

---

## Project Directory Structure

```text
.
├── app/                                     # FastAPI Backend & Core Business Services
│   ├── api/
│   │   ├── deps.py                          # JWT validation, RBAC guards, rate limiters
│   │   ├── routes_admin.py                  # Admin Control Centre, intelligence & directory routes
│   │   ├── routes_auth.py                   # Login, student self-registration, password change, refresh, logout
│   │   ├── routes_ml.py                     # Auxiliary ML telemetry, SHAP guard & /api/settings/weights
│   │   ├── routes_student.py                # Student complaint CRUD, withdrawal, feedback
│   │   ├── routes_taxonomy.py               # 19-category hierarchy & campus blocks endpoint
│   │   └── routes_uploads.py                # Magic-byte validated PNG/JPEG upload & download
│   ├── core/
│   │   ├── config.py                        # Env mode, fail-fast secret enforcement, paths, CORS
│   │   └── security.py                      # PBKDF2-600k hashing, admin bootstrap, student registry, JWTs
│   ├── data/
│   │   ├── campus_blocks_reference.json     # 12 neutral campus block/floor definitions
│   │   ├── campus_complaints_dataset.csv    # 5,500-record historical dataset (isolated)
│   │   ├── campus_complaints_default.csv    # Canonical default backup of historical CSV
│   │   ├── database.py                      # In-memory Pandas CSV dataset manager
│   │   └── sample_data.py                   # Legacy demo location coordinates & static sample arrays
│   ├── ml/                                  # Auxiliary TF-IDF + NB models & legacy prototype engines
│   ├── models/
│   │   ├── data_models.py                   # Pydantic v2 API request/response schemas
│   │   └── db_models.py                     # SQLAlchemy 2.0 ComplaintModel (migration staging schema)
│   ├── services/                            # Complaint, Intelligence, Analytics, Taxonomy, Location, Upload, Migration
│   ├── static/                              # Legacy static HTML/CSS/JS fallback mounted at /static & /
│   ├── bootstrap_admin.py                   # Idempotent CLI for fipp.admin bootstrap, rotation & reset
│   └── main.py                              # FastAPI application entrypoint & security headers middleware
│
├── frontend/                                # FIPP 2.0 React + TypeScript + Vite Application
│   ├── src/
│   │   ├── components/
│   │   │   ├── admin/                       # ComplaintDetailsDrawer, AdminDirectoryModal, MCPI/SHAP/Workload cards
│   │   │   ├── layout/                      # Navbar, Footer, ProtectedRoute
│   │   │   └── ui/                          # Reusable design-system primitives (Button, Card, Table, Badge, etc.)
│   │   ├── context/AuthContext.tsx          # Session & token lifecycle context
│   │   ├── pages/
│   │   │   ├── landing/LandingPage.tsx      # Public gateway
│   │   │   ├── auth/LoginPage.tsx           # Student & Administrator login tabs
│   │   │   ├── student/                     # RaiseQueryPage & StudentHistoryPage
│   │   │   └── admin/                       # AdminPortalLayout + Overview, All, Unassigned, In Progress, Resolved, Reports
│   │   ├── services/                        # apiClient, auth, complaint, intelligence, taxonomy, upload services
│   │   ├── test/                            # Vitest + Testing Library integration suites (6 files)
│   │   ├── types/index.ts                   # TypeScript interfaces aligned with Pydantic schemas
│   │   └── App.tsx                          # Route definitions
│   ├── .env.example                         # Frontend environment template (VITE_API_BASE_URL)
│   ├── package.json                         # Frontend dependencies & scripts
│   └── vite.config.ts                       # Vite proxy (/api, /health -> 127.0.0.1:8000) & Vitest config
│
├── smart-campus-facility-prediction/        # Shared Datastore, Taxonomy Constants, MCPI Engine & Ops Utilities
│   ├── assets/screenshots/                  # Historical verification screenshots used in presentation assets
│   ├── data/
│   │   ├── backups/                         # Local backup snapshots
│   │   ├── processed/                       # Runtime JSON stores (gitignored except .gitkeep)
│   │   └── uploads/                         # Persisted PNG/JPEG attachments
│   ├── deploy/systemd/                      # Automated JSON database backup timer & service units
│   ├── docs/                                # Historical deployment & security audit reports
│   ├── models/                              # Model artifact directory (.gitkeep only)
│   ├── scripts/                             # backup_database.py, restore_database.py, verify_database_integrity.py, load_test_json_store.py
│   ├── src/                                 # Shared complaint_categories.py, priority_scoring.py, admin_auth.py, complaints_store.py, file_upload.py
│   └── tests/                               # Non-UI deployment & security verification suites (unittest)
│
├── tests/                                   # FIPP 2.0 Backend Pytest Suites (7 files, tmp_path isolated)
├── scripts/                                 # E2E browser verifiers, API tests, and performance benchmarks
├── docs/                                    # Phase 1–9 implementation, verification & QA reports
├── FIPP_2.0_LinkedIn_Showcase/              # Verified application screenshots & showcase materials
├── start_fipp_react.ps1 / .bat              # Windows launchers for FastAPI + React Vite dev servers
├── push_to_github.bat                       # Helper script to push branch updates to origin/main
├── requirements.txt                         # Backend API, ML, security, and testing dependencies
└── LICENSE                                  # MIT License
```

---

## Prerequisites & Installation

### System Prerequisites

- **Python:** `3.11+` (developed and verified on Python `3.13.15`)
- **Node.js & npm:** `Node.js 20+` and `npm 10+` (verified on `Node v24.19.0`, `npm 11.17.0`)
- **Git** (for cloning)

### 1. Clone the Repository

```bash
git clone https://github.com/dheerajpothula/Smart-Campus-Facility-Issue-Prediction-Prioritization-System.git
cd Smart-Campus-Facility-Issue-Prediction-Prioritization-System
```

### 2. Backend Python Environment Setup

Create a virtual environment (project scripts expect `venv_backend` on Windows, or `.venv`):

```powershell
# Windows PowerShell
python -m venv venv_backend
.\venv_backend\Scripts\Activate.ps1

# Install backend API, ML, security, and testing dependencies
pip install -r requirements.txt
```

> **Note:** On macOS/Linux, replace `.\venv_backend\Scripts\Activate.ps1` with `source venv_backend/bin/activate`.

### 3. Frontend Node.js Dependencies Setup

```bash
cd frontend
npm install
cd ..
```

---

## Environment Configuration

FIPP 2.0 uses environment variables defined in `app/core/config.py` and `frontend/.env.example`. **Never commit `.env` files, generated temporary passwords, or secret keys.**

### Backend Environment Variables (`app/core/config.py`)

| Variable | Default (Dev) | Required in `pilot`/`production` | Description |
| :--- | :--- | :---: | :--- |
| `FIPP_ENV` | `development` | Yes (`pilot` / `production`) | Runtime mode (`development`, `test`, `pilot`, `production`, `staging`). Enables fail-fast secret checks when strict. |
| `FIPP_JWT_SECRET` | Ephemeral random (`secrets`) | **Yes (`>= 32` chars)** | HMAC-SHA256 key used to sign access & refresh JWTs. Startup aborts in strict modes if missing or short. |
| `FIPP_AUTH_SALT` | Ephemeral random (`secrets`) | **Yes (`>= 16` chars)** | Salt configuration checked on startup in strict deploy modes. |
| `FIPP_ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | No | Access token lifetime in minutes. |
| `FIPP_REFRESH_TOKEN_EXPIRE_DAYS` | `7` | No | Refresh token lifetime in days. |
| `FIPP_CORS_ORIGINS` | `localhost:3000,5173` | Recommended | Comma-separated allowed browser origins (wildcard `*` is intentionally ignored). |
| `FIPP_DATA_FILE` | `smart-campus-facility-prediction/data/processed/complaints.json` | No | Override path for live operational complaints JSON file. |
| `FIPP_UPLOAD_DIR` | `smart-campus-facility-prediction/data/uploads` | No | Override directory for validated PNG/JPEG attachments. |
| `FIPP_ADMIN_STORE_FILE` | `smart-campus-facility-prediction/data/processed/admin_accounts.json` | No | Override path for hashed administrator account store. |
| `FIPP_STUDENT_REGISTRY_FILE` | `smart-campus-facility-prediction/data/processed/student_registry.json` | No | Override path for student registration ledger. |
| `FIPP_CAMPUS_BLOCKS_FILE` | `smart-campus-facility-prediction/data/processed/campus_blocks_override.json` | No | Override path for admin-configured campus block/floor definitions. |

### Frontend Environment Variables (`frontend/.env.example`)

Copy `frontend/.env.example` to `frontend/.env` if deploying behind a separate API domain:

```env
# Leave blank during local Vite development to proxy /api and /health to http://127.0.0.1:8000
VITE_API_BASE_URL=
```

---

## Running the Application Locally

### Step 1: Bootstrap the Initial Administrator Account (First-Time Setup)

Run the idempotent bootstrap CLI before starting the UI for the first time:

```powershell
.\venv_backend\Scripts\python.exe -m app.bootstrap_admin
```

- On first execution, it creates `fipp.admin` in `admin_accounts.json` with an OWASP PBKDF2-HMAC-SHA256 hash (`600,000` iterations) and prints a **one-time 20-character temporary password** to stdout.
- Subsequent runs preserve the existing account unchanged without resetting credentials.
- Additional admin CLI options:
  - `--rotate`: Generates a fresh one-time temporary password, increments `token_version`, and requires password change on next login.
  - `--reset --username <user> --password-stdin`: Securely resets the single administrator account credentials.
- Upon first sign-in at `/login`, `AdminPortalLayout` enforces immediate replacement of the temporary password before unlocking Control Centre operations.

### Step 2: Start FIPP 2.0 (FastAPI Backend + React Frontend)

**Option A — Manual Two-Terminal Launch (Cross-Platform):**

Terminal 1 (Backend — must use `--workers 1` due to in-process `RLock` JSON persistence):
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Terminal 2 (Frontend):
```bash
cd frontend
npm run dev
```

**Option B — Windows Helper Scripts:**
- **PowerShell:** `.\start_fipp_react.ps1`
- **Batch:** `start_fipp_react.bat`

**Local Access URLs:**
- **React Web Application:** `http://127.0.0.1:5173`
- **FastAPI Swagger Docs:** `http://127.0.0.1:8000/docs`
- **FastAPI ReDoc UI:** `http://127.0.0.1:8000/redoc`
- **Health Endpoint:** `http://127.0.0.1:8000/api/health`

---

## API Documentation & Key Endpoints

Interactive OpenAPI schemas are available at `http://127.0.0.1:8000/docs`. All `/api/admin/*`, `/api/ml/*`, `/api/settings/*`, `/api/kpi`, `/api/model-metrics`, `/api/predictive-maintenance`, and `/api/recurring-issues` routes enforce `require_admin` server-side.

### Authentication (`/api/auth`)

| Method | Endpoint | Auth / Guard | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/login` | Public + IP Rate Limit (`25/min`) | Administrator login (PBKDF2-HMAC-SHA256) returning access & refresh JWTs. |
| `POST` | `/api/auth/student/login` | Public + IP Rate Limit (`25/min`) | Student sign-in or self-registration using Name + 8-digit string ID (`409` on name mismatch). |
| `POST` | `/api/auth/change-password` | Bearer JWT (`admin`) | Updates password, clears `must_change_password`, revokes prior token, returns fresh tokens. |
| `GET` | `/api/auth/me` | Bearer JWT | Returns current verified user profile and role. |
| `POST` | `/api/auth/refresh` | Refresh Token | Validates non-revoked refresh token & `token_version`, issues fresh 60-min access token. |
| `POST` | `/api/auth/logout` | Bearer JWT | Atomically persists access & optional refresh tokens to `revoked_tokens.json`. |

### Taxonomy, Student Portal & Uploads

| Method | Endpoint | Auth / Guard | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/taxonomy/hierarchy` | Public | Returns the 19-category Maintenance hierarchy, Academic hierarchy, message types, blocks/floors, time slots, and declarations. |
| `POST` | `/api/uploads/photo` | Bearer JWT | Validates PNG/JPEG magic bytes, Pillow image integrity, 10 MB cap; stores with SHA-256 & random filename. |
| `GET` | `/api/uploads/{filename}` | Bearer JWT (Owner or Admin) | Downloads attachment after path-traversal & ownership verification (`403` for non-owners). |
| `POST` | `/api/student/complaints/submit` | `require_student` | Creates `CMP-2026-XXX` ticket with server-side block/floor validation & MCPI scoring. |
| `GET` | `/api/student/complaints` | `require_student` | Lists strictly the authenticated student's own complaints (no MCPI fields exposed). |
| `GET` | `/api/student/complaints/{id}` | `require_student` | Retrieves details for an owned complaint (`403` otherwise). |
| `POST` | `/api/student/complaints/{id}/withdraw` | `require_student` | Withdraws an open complaint (`Submitted`–`In Progress`). |
| `POST` | `/api/student/complaints/{id}/feedback` | `require_student` | Submits 1–5 star rating and comments for a `Resolved` ticket. |

### Administrator Operations, Intelligence & Dataset Management

| Method | Endpoint | Auth / Guard | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/admin/kpis` | `require_admin` | Real-time ledger counts, resolution rate, and turnaround days. |
| `GET` | `/api/admin/complaints` | `require_admin` | Searchable, filterable, sortable, paginated complaint ledger with `mcpi_details`. |
| `GET` | `/api/admin/complaints/{unassigned \| in-progress \| resolved}` | `require_admin` | Queue shortcuts (`Submitted`; `Assigned`/`In Progress`; `Resolved`). |
| `GET` | `/api/admin/complaints/{id}` | `require_admin` | Full ticket record, MCPI breakdown, and audit trail. |
| `PATCH` | `/api/admin/complaints/{id}` | `require_admin` | Updates status, technician, squad, and appends immutable remarks (`remarks` mandatory for `Resolved`). |
| `POST` | `/api/admin/complaints/{id}/reopen` | `require_admin` | Reopens a `Resolved` ticket to `Under Review` preserving original resolution metadata. |
| `GET` | `/api/admin/reports/analytics` | `require_admin` | Aggregated trends, Pareto, location hotspots, aging brackets, workload summary, and assignee counts. |
| `GET` | `/api/admin/reports/export` | `require_admin` | Filtered CSV download (`redact_pii=true` masks `student_id`, `student_name`, `contact_number` by default). |
| `GET/POST/PATCH` | `/api/admin/students*` | `require_admin` | List, enroll, rename, activate, or deactivate 8-digit student profiles. |
| `GET/PUT/POST` | `/api/admin/locations/blocks*` | `require_admin` | Inspect, configure/verify floors, or bulk-import campus block definitions. |
| `GET` | `/api/admin/intelligence/overview` | `require_admin` | Genuine capability registry diagnostics + operational analytics report. |
| `GET` | `/api/admin/intelligence/complaint/{id}` | `require_admin` + Rate Limit (`60/min`) | Authoritative MCPI explanation + honest SHAP availability check. |
| `POST` | `/api/ml/analyze` | `require_admin` + Rate Limit (`60/min`) | Runs auxiliary 7-class TF-IDF+NB baseline telemetry on text. |
| `GET/POST` | `/api/ml/shap/{id}` · `/api/ml/shap/custom` | `require_admin` + Rate Limit (`60/min`) | Checks model artifact + `shap` availability; returns `unavailable` when absent. |
| `GET` | `/api/ml/predictive` · `/api/ml/metrics` | `require_admin` | Honest predictive forecasting availability (`unavailable`) & baseline holdout metrics. |
| `GET/POST` | `/api/settings/weights` | `require_admin` | Reads or updates normalized weights on `ml_service.active_weights`. |
| `GET/POST` | `/api/admin/dataset/{summary \| upload \| export \| reset}` | `require_admin` | Manages the isolated 5,500-record historical CSV dataset. |
| `GET/POST` | `/api/admin/migration/{inspect \| dry-run}` | `require_admin` | Audits JSON/CSV token namespaces and runs non-destructive in-memory SQLite schema migration test. |
| `GET` | `/api/health` | Public | Returns service health, record count, and active/unavailable ML component status (no file paths exposed). |

---

## Database & Data Storage Architecture

FIPP 2.0 keeps live operational records, identity stores, uploaded files, historical analytics CSVs, and relational migration staging strictly separated:

1. **Live Operational Complaints (`complaints.json`):**
   - Path: `smart-campus-facility-prediction/data/processed/complaints.json` (overridable via `FIPP_DATA_FILE`).
   - Written atomically using a re-entrant in-process lock (`threading.RLock()`), temporary `.tmp` staging, and `os.replace()`.
   - Because concurrency synchronization is in-process, Uvicorn **must** run with `--workers 1`.
2. **Identity & Governance Stores (`data/processed/`):**
   - `admin_accounts.json`: PBKDF2-HMAC-SHA256 administrator credential hashes, `must_change_password` flag, and `token_version`.
   - `student_registry.json`: Student profiles keyed by 8-digit string ID (`registration_source`: `self_registered` or `admin_provisioned`).
   - `revoked_tokens.json`: Persisted JWT logout/rotation blacklist.
   - `campus_blocks_reference.json` / `campus_blocks_override.json`: 12 campus blocks (`Block 57` and `University Centre` carry 8 external-reference floor labels; 10 blocks retain `floor_count: null` until verified by an administrator).
3. **Historical Analytical CSV (`app/data/campus_complaints_dataset.csv`):**
   - Contains **5,500 historical synthetic records** across 21 columns (`complaint_id`, `timestamp`, `building_id`, `building_name`, `zone`, `floor`, `room_area`, `facility_category`, `asset_id`, `complaint_text`, `reported_urgency`, `footfall_index`, `location_criticality`, `severity`, `recurring_count_30d`, `resolution_time_hours`, `status`, `technician_assigned`, `maintenance_cost`, `asset_age_years`, `days_since_last_service`).
   - Managed in-memory by `CampusDatabase` (`app/data/database.py`) for `/api/admin/dataset/*`; completely isolated from live operational queries.
4. **SQLAlchemy 2.0 Migration Readiness (`app/models/db_models.py`):**
   - Defines the relational `ComplaintModel` schema (`complaints` table with composite indexes on `(student_id, status)`, `(category, status)`, `(building, status)`) validated non-destructively in memory via `POST /api/admin/migration/dry-run`.
5. **Maintenance & Integrity Utilities (`smart-campus-facility-prediction/scripts/`):**
   - `backup_database.py` (SHA-256 verified JSON snapshots with retention pruning), `restore_database.py`, `verify_database_integrity.py`, and `load_test_json_store.py`.

---

## Testing & Validation

All commands below were executed against the repository in the current state:

### 1. Frontend Unit Tests, Linting & Production Build

```bash
cd frontend
npm test        # Vitest unit & integration suites
npm run lint    # Oxlint static checks
npm run build   # TypeScript check (tsc -b) + Vite production bundle
```

- **Verified Output (Session Execution):**
  - `npm test`: **6 / 6 test files passed, 45 / 45 tests passed** (`5.58s`).
  - `npm run lint`: **0 errors**, 38 warnings (`oxlint` across 54 files).
  - `npm run build`: **Passed cleanly** (`tsc -b && vite build` in `789ms`; generated `dist/index.html` and hashed CSS/JS assets).

### 2. Backend Pytest Suite

```powershell
.\venv_backend\Scripts\python.exe -m pytest tests/ -v
```

- **Verified Output (Session Execution):** **49 / 49 tests passed** across 7 test files (`101.10s`):
  - `tests/test_admin_phase4_1_audit.py` (`9/9`), `tests/test_backend_phase1.py` (`14/14`), `tests/test_phase7_predictive_intelligence.py` (`6/6`), `tests/test_phase8_qa_suite.py` (`9/9`), `tests/test_phase9_hotfix_self_registration.py` (`3/3`), `tests/test_phase9_release_gate.py` (`7/7`), and `tests/test_system.py` (`1/1`).

### 3. Shared Storage & Security Verification Suite (Non-UI unittest)

```powershell
# Run isolated against a temporary copy so live complaints.json is preserved
$tmpData = Join-Path $env:TEMP "fipp_nonui_unittest_complaints.json"
Copy-Item "smart-campus-facility-prediction\data\processed\complaints.json" $tmpData -Force
$env:FIPP_DATA_FILE = $tmpData
.\venv_backend\Scripts\python.exe -m unittest discover -s smart-campus-facility-prediction/tests -p "test_*.py" -v
Remove-Item Env:FIPP_DATA_FILE -ErrorAction SilentlyContinue
Remove-Item $tmpData -ErrorAction SilentlyContinue
```

- **Verified Output (Session Execution):** **21 / 21 non-UI tests passed (`OK`)** in `1.84s` across `test_deployment_readiness.py` (`12/12`) and `test_production_security_verification.py` (`9/9`).

### 4. Additional Verification & Benchmark Scripts

- `scripts/benchmark_phase8_performance.py` — Isolated `tempfile` benchmark for KPI, filtered listing, analytics, and PBKDF2 login latency.
- `scripts/verify_phase9_e2e.mjs` — Puppeteer Core end-to-end browser verification across Desktop (`1440x900`), Tablet (`768x1024`), and Mobile (`390x844`) viewports (requires live Uvicorn + Vite servers and local Chrome).

---

## Security Considerations

### Implemented Protections

- **OWASP-Aligned Password Hashing:** Administrator passwords use `PBKDF2-HMAC-SHA256` at `600,000` iterations with unique 16-byte cryptographic salts and constant-time comparison (`hmac.compare_digest`).
- **Bootstrap & Forced Rotation:** `fipp.admin` enforces `must_change_password: true` on both UI (`AdminPortalLayout.tsx`) and API (`require_admin`) until a `>=12`-character mixed-class password is set.
- **Session & Token Lifecycle:** HS256 JWT access (`60 min`) and refresh (`7 days`) tokens stored in browser `sessionStorage`, invalidated on logout (`revoked_tokens.json`) or credential rotation (`token_version` increment).
- **Strict RBAC & Ownership Isolation:** Role claims and account active flags are re-validated against disk stores on every protected request; students are blocked from `/api/admin/*` (`403`) and cross-student tickets/attachments (`403`).
- **Upload Hardening:** Binary magic-byte inspection (`PNG`/`JPEG`), Pillow structural decoding (`img.verify()`), 10 MB ceiling, sanitized randomized filenames, and path-traversal guards.
- **HTTP Hardening & Fail-Fast Config:** Explicit `CORS_ORIGINS` (no wildcard `*`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store` on `/api/*`, sliding-window rate limits (`25/min` on auth, `60/min` on intelligence), and startup abort in `pilot`/`production` when `FIPP_JWT_SECRET` or `FIPP_AUTH_SALT` are unset.

### Security Limitations & Disclosures

- **Self-Declared Student Identity:** Student login (`POST /api/auth/student/login`) allows self-registration with Name + 8-digit Student ID without a password or institutional SSO (`identity_verification: "self_declared_unverified"`). Anyone knowing an unregistered 8-digit ID (or a registered Name + ID pair) can sign in as that ID. Institutional SSO or password-backed student auth is required before unmonitored campus-wide rollout.
- **Data Privacy Compliance:** Default CSV exports mask `student_id`, `student_name`, and `contact_number` (`redact_pii=true`), while room/location and technician fields remain in operational exports. Do not claim formal ISO 27001 or DPDP Act 2023 compliance without an institutional legal and security audit.

---

## Current Limitations & Future Improvements

| Area | Current Limitation | Planned / Recommended Improvement |
| :--- | :--- | :--- |
| **Database Concurrency** | Operational storage uses JSON files synchronized via in-process `threading.RLock()`, mandating Uvicorn `--workers 1`. | Cut over live `ComplaintService` & identity stores to PostgreSQL/SQLite using the staging `ComplaintModel` in `app/models/db_models.py` and Alembic migrations. |
| **Student Authentication** | Self-declared Name + 8-digit ID without password or university SSO. | Integrate campus OAuth2 / SAML / OIDC Single Sign-On. |
| **ML Classification & SHAP** | In-memory TF-IDF + MultinomialNB models cover only 7 legacy classes on 70/32 sample phrases; no `.joblib` artifacts or `shap` library exist, so live SHAP is `Unavailable`. | Curate a labeled dataset mapped to all 19 taxonomy categories, train and evaluate serialized pipelines in `models/`, and attach a compatible SHAP explainer. |
| **Predictive Maintenance** | Live failure forecasting is `Unavailable` due to absence of longitudinal asset failure-cycle telemetry. | Capture asset IDs, service intervals, and work-order completion telemetry to enable survival/MTBF forecasting. |
| **Dynamic Weight Propagation** | `POST /api/settings/weights` updates `ml_service.active_weights` in memory, while `ComplaintService.create_complaint()` uses default `0.35 / 0.25 / 0.25 / 0.15` weights unless overridden. | Persist admin-tuned MCPI weights and pass them into `ComplaintService.create_complaint()`. |
| **Time-Sensitive Test Dates** | `tests/test_phase9_release_gate.py` contains hardcoded future dates `"2026-12-10"` and `"2026-12-12"`. | Replace static date literals in `test_phase9_release_gate.py` with relative future dates (`date.today() + timedelta(...)`). |

---

## Contributors & Acknowledgments

- **Project Author & Maintainer:** [Dheeraj Pothula](https://www.linkedin.com/in/dheerajpothula/) (`dheerajpothula@users.noreply.github.com`)
- **Academic Institution:** Lovely Professional University
- **Academic Guidance & Mentorship:** Dr. Mohit Arora (HOD) and Dr. Arun Malik (HOS)
- **Repository:** [Smart-Campus-Facility-Issue-Prediction-Prioritization-System](https://github.com/dheerajpothula/Smart-Campus-Facility-Issue-Prediction-Prioritization-System)

> *Note: Additional team contributors and specific role attributions can be added here as needed.*

---

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for full details.
