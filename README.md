# QUIZVERSE — Secure Intelligent Assessment Platform

QUIZVERSE is a full-stack online examination and self-assessment platform built with **React + TypeScript + Tailwind CSS**, **Python FastAPI**, **MongoDB**, and an **OpenCV + MediaPipe + optional YOLO Computer Vision proctoring engine**. It separates presentation, API security, server-authoritative exam evaluation, computer vision telemetry, and persistence across distinct modular layers.

---

## Key Features

### 1. General Knowledge & IQ Assessments
- **11 General Knowledge Subcategories**: Indian General Knowledge, World General Knowledge, History, Geography, Science, Technology, Computer Science, Current Affairs, Sports, Politics and Economy, and Art and Culture.
- **10 IQ & Logical Reasoning Subcategories**: Numerical Reasoning, Logical Reasoning, Verbal Reasoning, Pattern Recognition, Spatial Reasoning, Mathematical Aptitude, Analytical Reasoning, Critical Thinking, Sequence Completion, and Problem Solving.
- **Difficulty Tiers & Adaptive Testing**: Supports **Easy**, **Medium**, **Hard**, and configurable mixed-difficulty distributions (`easy` + `medium` + `hard` = 100%), plus optional real-time **adaptive difficulty progression**.
- **7 Question Formats**: `single_choice`, `multiple_select`, `true_false`, `numerical`, `sequence`, `image_based` (inline SVG spatial/pattern puzzles), and `logical_puzzle`.
- **126 Validated Curated Seed Questions** (`datasets/processed/gk_iq_seed.json`: 66 General Knowledge, 60 IQ & Logical Reasoning), plus Admin CSV/JSON bulk import (`scripts/import_dataset.py` / Admin UI), optional OpenTDB sync, and optional AI extension drafts gated behind `pending_review`.
- **Server-Authoritative Exam Engine**: Server-enforced start/expiry countdowns, per-session question and option randomization, autosaved responses, atomic submission locking (`find_one_and_update`), zero answer-key exposure during active attempts, topic/difficulty analytics, and downloadable **ReportLab PDF scorecards**.

### 2. Personality & Behavioral Self-Assessments
Eight non-clinical 5-point Likert inventories (10 balanced forward- and reverse-scored statements each, normalized to `0–100` trait scores with interpretations, clear non-clinical disclaimers, and PDF profile exports):
- `big_five` — Openness, Conscientiousness, Extraversion, Agreeableness, Neuroticism
- `work_style` — Autonomy, Structure, Pace, Deep Focus, Adaptability
- `leadership_style` — Visionary, Coaching, Democratic, Analytical, Decisive
- `communication_style` — Assertiveness, Active Listening, Clarity, Diplomacy, Expressiveness
- `decision_making` — Analytical, Intuitive, Collaborative, Decisive, Risk Tolerance
- `emotional_intelligence` — Self-Awareness, Self-Regulation, Empathy, Motivation, Social Skills
- `career_interest` — Investigative, Artistic, Social, Enterprising, Conventional, Realistic
- `teamwork` — Reliability, Constructive Feedback, Conflict Resolution, Shared Ownership, Inclusivity

### 3. Intelligent Proctoring & Exam Integrity
- **Consent-First Verification**: Pre-exam device check (`/api/v1/proctoring/camera-check`) verifies webcam clarity and single-face visibility prior to starting proctored assessments.
- **Ephemeral Computer Vision Pipeline** (`computer_vision/`):
  - **OpenCV Camera Integrity**: Detects dark/dim frames, lens obstruction, and frozen video feeds.
  - **MediaPipe Face Detection & FaceMesh**: Tracks face absence, multiple faces, 3D head pose (`solvePnP`), and iris gaze orientation.
  - **Optional Ultralytics YOLO Device Detection**: Flags visible electronic devices (`laptop`, `remote`, `keyboard`, `cell_phone`, `tv_or_monitor`) above configurable confidence thresholds when `YOLO_ENABLED=true`.
- **Browser Activity Guard & Auto-Submit Rules**:
  - **Tab Switch / Window Minimize**: Immediately ends and auto-submits the examination by default (`auto_submit_on_tab_switch: true`).
  - **Camera Malpractice Warnings**: Displays progressive on-screen warnings for camera violations (multiple faces, face absence, obstruction, frozen feed, detected device) and cancels/auto-submits after `3` warnings by default (`max_camera_warnings: 3`).
  - **Risk Engine & Live Monitoring**: Applies configurable event risk weights, cooldown deduplication, and time decay (`Normal`, `Low`, `Moderate`, `High`), streaming live telemetry over WebSockets (`/api/v1/ws/admin/proctoring`) for human admin review (`Approve`, `Flag`, `Invalidate`).
- **Privacy by Default**: Webcam frames are processed in memory (`PROCTORING_STORE_SNAPSHOTS=false` by default). See [`docs/PROCTORING_LIMITATIONS.md`](docs/PROCTORING_LIMITATIONS.md) for known technical boundaries.

### 4. Authentication, Security & Administration
- **Argon2id Password Hashing** (`time_cost=3`, `memory_cost=65536`, `parallelism=2`).
- **JWT + Refresh Token Rotation**: Short-lived access JWTs paired with SHA-256-hashed rotating refresh tokens and `family_id` reuse detection; `HttpOnly`/`SameSite`/`Secure` cookies + HMAC `X-CSRF-Token` validation.
- **Account Security Controls**: Email verification tokens, password reset flow, multi-session inspection/revocation, failed-login account lockout, sliding-window rate limiting, strict CSP/HSTS/`Permissions-Policy` headers, and recursive NoSQL operator (`$` / `.`) & XSS sanitization.
- **Role-Based Admin Console** (`/admin/*`): Platform analytics, user management, question CRUD & CSV/JSON import, assessment template & proctoring policy builder, live proctoring monitor, audit logs, and global risk-weight settings.

---

## Architecture & Repository Structure

```text
QUIZVERSE/
├── backend/                     # FastAPI REST & WebSocket API
│   ├── app/
│   │   ├── api/v1/              # auth, assessments, exams, personality, proctoring, analytics, notifications, admin, ws
│   │   ├── core/                # Pydantic settings, MongoDB connection/indexes/transactions, logging, seeding
│   │   ├── middleware/          # SecurityHeadersMiddleware, RequestGuardMiddleware, SlidingWindowRateLimiter
│   │   ├── repositories/        # Base data-access helpers
│   │   ├── schemas/             # Strict Pydantic v2 request/response models & domain constants
│   │   ├── security/            # Argon2id hashing, JWT/CSRF helpers, input sanitizer
│   │   └── services/            # auth, question, exam, personality, proctoring, analytics, email, pdf, audit
│   ├── tests/                   # Pytest backend API, exam engine, security, and admin tests
│   ├── Dockerfile
│   └── requirements.txt
├── computer_vision/             # OpenCV + MediaPipe + optional YOLO module (embedded or microservice)
│   ├── detectors/               # camera_integrity, face_detector, head_gaze, device_detector
│   ├── models/                  # CVConfig and FrameAnalysisResult schemas
│   ├── proctoring/              # Ephemeral ProctoringFramePipeline
│   ├── services/                # Standalone FastAPI + WebSocket server (:8001)
│   ├── tracking/                # Temporal transition tracker
│   ├── tests/                   # Pytest CV unit & endpoint tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                    # React 18 + TypeScript + Vite + Tailwind CSS SPA
│   ├── src/
│   │   ├── __tests__/           # Vitest + React Testing Library tests
│   │   ├── components/          # Navbar, Footer, Logo, QuestionRenderer
│   │   ├── context/             # AuthContext, ToastContext
│   │   ├── hooks/               # useBrowserProctor, useWebcamProctor
│   │   ├── layouts/             # DashboardLayout
│   │   ├── pages/               # Landing, Auth, User Dashboard, Exam Room, Results, Personality, Admin pages
│   │   ├── routes/              # ProtectedRoute (auth + admin guard)
│   │   ├── services/            # API client + automatic token refresh + WebSocket URL builder
│   │   └── types/               # Shared TypeScript interfaces
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── datasets/                    # Curated 126-question GK/IQ seed JSON & sample bulk import CSV
├── deploy/aws/                  # CloudFormation EC2 + Docker Compose + Caddy HTTPS + SSM deployment stack
├── docs/                        # Architecture, DB Schema, Security, Proctoring Limitations, AWS Deployment
├── scripts/                     # Dataset builder/importer, DB seeder, env initializer, Windows local launcher scripts
├── .env.example                 # Environment configuration template
├── docker-compose.yml           # Local containerized development stack (MongoDB replica set + CV + Backend + Frontend)
├── docker-compose.prod.yml      # Production stack adding Caddy 2.8 automatic TLS reverse proxy
├── START_QUIZVERSE.bat          # One-click Windows local startup
└── STOP_QUIZVERSE.bat           # One-click Windows local shutdown
```

---

## Routes & API Endpoints Overview

### Frontend Routes (`frontend/src/App.tsx`)
- **Public**: `/`, `/register`, `/login`, `/verify-email`, `/forgot-password`, `/reset-password`
- **Learner (Authenticated)**: `/dashboard`, `/assessments`, `/configure-exam`, `/pre-exam`, `/exam/:sessionId`, `/results/:sessionId`, `/personality/:sessionId`, `/personality/report/:sessionId`, `/profile`, `/history`
- **Administrator (`role=admin`)**: `/admin`, `/admin/questions`, `/admin/users`, `/admin/assessments`, `/admin/proctoring`, `/admin/settings`

### Backend API Prefixes (`/api/v1`)
- `/api/v1/auth/*` — Registration, email verification, login, refresh rotation, logout, password reset, profile, active sessions
- `/api/v1/assessments/*` — Public catalog/stats and configured assessment listing
- `/api/v1/exams/*` — Start session, autosave answers, submit, JSON results, PDF scorecard export
- `/api/v1/personality/*` — 8 personality inventories, start/save/submit, trait profile, PDF report export
- `/api/v1/proctoring/*` — Pre-exam camera check, explicit consent logging, browser events, CV frame analysis
- `/api/v1/analytics/dashboard` — Learner performance trends and KPI summaries
- `/api/v1/notifications/*` — User alerts and read status management
- `/api/v1/admin/*` — Admin KPIs, users, questions (CRUD/import/sync), assessments, proctoring review, audit logs, system settings
- `/api/v1/ws/proctoring/{exam_session_id}` & `/api/v1/ws/admin/proctoring` — Live WebSocket telemetry streams
- `/health` — Service liveness probe

---

## Database Collections (MongoDB)

QUIZVERSE persists data across **15 indexed MongoDB collections** (with `$jsonSchema` validators on `users`, `questions`, and `examination_sessions`, TTL indexes on `refresh_tokens`, `proctoring_events`, and `notifications`, and ACID transaction support when connected to a MongoDB replica set):

`users` · `refresh_tokens` · `assessments` · `questions` · `examination_sessions` · `examination_answers` · `examination_results` · `personality_responses` · `personality_profiles` · `proctoring_sessions` · `proctoring_events` · `audit_logs` · `notifications` · `question_sources` · `system_settings`

See [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md) for the complete index and schema breakdown.

---

## Quick Start (Local Development)

### Prerequisites
- **Python** 3.12+
- **Node.js** 20+
- **MongoDB** 8.x running on `127.0.0.1:27017` (or Docker Desktop to use `docker-compose.yml`)

### Option 1: One-Click Windows Startup
Double-click [`START_QUIZVERSE.bat`](START_QUIZVERSE.bat) to:
1. Ensure `.env` exists from `.env.example` (`scripts/ensure_env.py`) with generated dev secrets.
2. Verify MongoDB connectivity and idempotently seed collections, assessments, and the 126-question bank (`scripts/seed_db.py`).
3. Launch the FastAPI backend (`http://127.0.0.1:8000`) and Vite frontend (`http://localhost:5173`), opening the browser automatically.

Double-click [`STOP_QUIZVERSE.bat`](STOP_QUIZVERSE.bat) to stop the local background servers.

### Option 2: Manual Local Setup
1. **Configure Environment**:
   ```powershell
   Copy-Item .env.example .env
   # Update JWT_SECRET_KEY, JWT_REFRESH_SECRET_KEY, CSRF_SECRET_KEY, and SEED_ADMIN_PASSWORD
   ```
2. **Backend & Seeding**:
   ```powershell
   python -m venv .venv --system-site-packages
   .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   $env:PYTHONPATH = "$PWD\backend;$PWD"
   .venv\Scripts\python.exe scripts\seed_db.py
   .venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
   ```
   *(Optional standalone CV microservice when `CV_SERVICE_MODE=service`)*:
   ```powershell
   .venv\Scripts\python.exe -m uvicorn computer_vision.services.server:app --host 127.0.0.1 --port 8001
   ```
3. **Frontend**:
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:5173`.

### Option 3: Docker Compose
- **Development Stack** (`frontend:5173`, `backend:8000`, `cv-service:8001`, `mongodb` `rs0`):
  ```bash
  cp .env.example .env
  docker compose up --build
  ```
- **Production Stack with Caddy Automatic HTTPS** (`ports 80/443`, `SITE_ADDRESS` required in `.env`):
  ```bash
  docker compose -f docker-compose.prod.yml up -d --build
  docker compose -f docker-compose.prod.yml exec -T backend python /app/scripts/seed_db.py
  ```

---

## Environment Configuration (`.env`)

Copy [`.env.example`](.env.example) to `.env` (never commit `.env`):

| Variable Group | Purpose |
| --- | --- |
| `APP_ENV`, `COOKIE_SECURE`, `FRONTEND_URL`, `CORS_ORIGINS` | Switches dev vs production guards (`APP_ENV=production` rejects placeholder secrets and enforces `COOKIE_SECURE=true`) |
| `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, `CSRF_SECRET_KEY` | Cryptographic signing keys (minimum 32 chars in production) |
| `MONGODB_URI`, `MONGODB_DB_NAME` | MongoDB connection URI (`?replicaSet=rs0` in Compose) and database name (`quizverse`) |
| `EMAIL_TRANSPORT`, `SMTP_*`, `FROM_EMAIL`, `EMAIL_FROM` | `local_outbox` writes verification/reset JSONs to `backend/local_outbox/` in dev; `smtp` sends real mail via SSL (`465`, `SMTP_SECURITY=ssl`) or STARTTLS (`587`, `SMTP_SECURITY=starttls`) |
| `CV_SERVICE_MODE`, `CV_SERVICE_URL`, `CV_SERVICE_API_KEY` | Choose `embedded` (in-process) or `service` (HTTP calls to `computer_vision` container) |
| `YOLO_ENABLED`, `YOLO_MODEL_PATH`, `YOLO_CONFIDENCE_THRESHOLD` | Toggle optional Ultralytics YOLO electronic device detection |
| `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD` | Initial administrator account seeded by `scripts/seed_db.py` |

---

## Automated Testing

```powershell
# Computer Vision + Backend API / Security / Proctoring suites (Pytest)
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPATH = "$PWD\backend;$PWD"
.venv\Scripts\python.exe -m pytest -p no:cacheprovider computer_vision/tests backend/tests -v

# Frontend UI & workflow suite (Vitest + React Testing Library)
cd frontend
npm test -- --run
```

---

## AWS Production Deployment

QUIZVERSE includes an automated AWS CloudFormation + Docker Compose + Caddy HTTPS stack under [`deploy/aws/`](deploy/aws/):
- Provisions a Free Tier-eligible EC2 instance (`c7i-flex.large`, encrypted `40 GiB` GP3 EBS, Elastic IP, IMDSv2 enforced, no open SSH by default — managed via AWS Systems Manager).
- Reads encrypted admin and SMTP parameters cleanly from AWS Systems Manager Parameter Store (`/quizverse/prod/*`).
- Terminates Let's Encrypt HTTPS and WebSockets via Caddy for either a custom domain or automatic `https://quizverse.<ElasticIP>.sslip.io`.

See [`docs/AWS_DEPLOYMENT.md`](docs/AWS_DEPLOYMENT.md) for step-by-step instructions.

---

## Documentation Index

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Modular 4-layer architecture
- [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md) — 15 MongoDB collections, indexes, and transaction support
- [`docs/SECURITY_AND_BACKUP.md`](docs/SECURITY_AND_BACKUP.md) — Security controls, production checklist, and MongoDB backup/restore runbook
- [`docs/PROCTORING_LIMITATIONS.md`](docs/PROCTORING_LIMITATIONS.md) — Proctoring signal weights, privacy defaults, and honest limitations
- [`docs/AWS_DEPLOYMENT.md`](docs/AWS_DEPLOYMENT.md) — CloudFormation + SSM + Caddy HTTPS deployment guide
