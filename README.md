# QUIZVERSE — Secure Intelligent Assessment & Proctoring Platform

QUIZVERSE is a full-stack online examination, shareable assessment invitation, and behavioral self-reflection platform built with **React + TypeScript + Tailwind CSS**, **Python FastAPI**, **MongoDB**, and an **OpenCV + MediaPipe + optional YOLO Computer Vision & Web Audio proctoring engine**. It separates presentation, API security, server-authoritative exam evaluation, computer vision telemetry, and persistence across distinct modular layers.

---

## Key Features

### 1. General Knowledge & IQ Assessments
- **11 General Knowledge Subcategories**: Indian General Knowledge, World General Knowledge, History, Geography, Science, Technology, Computer Science, Current Affairs, Sports, Politics and Economy, and Art and Culture.
- **10 IQ & Logical Reasoning Subcategories**: Numerical Reasoning, Logical Reasoning, Verbal Reasoning, Pattern Recognition, Spatial Reasoning, Mathematical Aptitude, Analytical Reasoning, Critical Thinking, Sequence Completion, and Problem Solving.
- **16 Curated Assessment Templates & Custom Builder**: Includes domain-specific GK/IQ benchmarks, science & computing sprints, adaptive cognitive suites, and a flexible custom exam builder (`AssessmentConfigPage`).
- **Difficulty Tiers & Adaptive Testing**: Supports **Easy**, **Medium**, **Hard**, and configurable mixed-difficulty distributions (`easy` + `medium` + `hard` = 100%), plus real-time **adaptive difficulty progression** (`1.0x`, `1.35x`, `1.75x`, `2.0x` tier weighting).
- **7 Interactive Question Formats**: `single_choice`, `multiple_select`, `true_false`, `numerical`, `sequence`, `image_based` (inline SVG spatial/pattern puzzles), and `logical_puzzle`.
- **273 Validated Curated Seed Questions** (`datasets/processed/gk_iq_seed.json`: `143` General Knowledge, `130` IQ & Logical Reasoning; `13` per subcategory across all `21` subcategories), plus Admin CSV/JSON bulk import (`scripts/import_dataset.py` / Admin UI), optional OpenTDB sync, and optional AI extension drafts gated behind `pending_review`.
- **Server-Authoritative Exam Engine**: Signed pre-exam verification token, server-enforced start/expiry countdowns, per-session question and option randomization, debounced + explicit autosave, atomic submission locking (`find_one_and_update`), zero answer-key exposure during active attempts or history summaries, topic/difficulty analytics, and downloadable **ReportLab PDF scorecards**.

### 2. Personality & Behavioral Self-Assessments
Twelve non-clinical self-reflection inventories (**12 balanced forward- and reverse-scored statements each**, `144` statements total) supporting selectable **7-point** or **5-point Likert scales**, normalized to `0–100` trait scores with interpretations, clear non-clinical disclaimers, trait radar charts, and PDF profile exports:
- `big_five` — Openness, Conscientiousness, Extraversion, Agreeableness, Neuroticism
- `work_style` — Autonomy, Structure, Pace, Deep Focus, Adaptability
- `leadership_style` — Visionary, Coaching, Democratic, Analytical, Decisive
- `communication_style` — Assertiveness, Active Listening, Clarity, Diplomacy, Expressiveness
- `decision_making` — Analytical, Intuitive, Collaborative, Decisive, Risk Tolerance
- `emotional_intelligence` — Self-Awareness, Self-Regulation, Empathy, Motivation, Social Skills
- `career_interest` — Investigative, Artistic, Social, Enterprising, Conventional, Realistic
- `teamwork` — Reliability, Constructive Feedback, Conflict Resolution, Shared Ownership, Inclusivity
- `learning_style` — Visual-Spatial, Conceptual Depth, Hands-On Practice, Structured Review, Collaborative Synthesis
- `stress_resilience` — Emotional Recovery, Pressure Composure, Cognitive Reframing, Boundary Setting, Sustained Optimism
- `creativity_innovation` — Idea Fluency, Curiosity & Exploration, Experimentation, Cross-Domain Synthesis, Originality
- `conflict_negotiation` — Collaborative Solving, Principled Assertiveness, Perspective Taking, De-escalation, Constructive Compromise

The overhauled **Personality Assessment Studio** (`PersonalityExamPage`) features dark high-contrast tactile Likert cards and controls, Guided Focus and All-Items modes, self-context tags (`Consistent Habit`, `Depends on Context`, `Skill I'm Building`), item flagging to revisit, live trait coverage progress, and keyboard shortcuts.

### 3. Shareable Candidate Exam & Question Links
- **Create & Manage Invite Links** (`ShareExamModal` / `/api/v1/shares/*`): Share curated assessment templates, custom exam configurations, hand-picked question bundles (via a searchable question picker), or personality inventories with optional attempt caps and expiry windows.
- **Zero Answer-Key Exposure**: Public invite previews (`GET /api/v1/shares/{share_code}` and `/invite/:shareCode`) display title, topic/dimension previews, pacing, and proctoring policies without revealing answers or explanations.
- **Seamless Candidate Onboarding**: Unauthenticated recipients who click Sign In, Register, or Verify Email are automatically redirected back to `/invite/:shareCode` after signing in (`qv_pending_invite`).

### 4. Intelligent Proctoring, Camera Presence Lock & Voice Guard
- **Consent-First Pre-Exam Check**: Verifies webcam clarity and single-face visibility (`/api/v1/proctoring/camera-check`, issuing a short-lived signed `camera_check_token` required to start proctored sessions) alongside a live ambient microphone level check on `PreExamCheckPage`.
- **Mandatory Live Camera Presence & Covered-Lens Lock**:
  - **OpenCV Camera Integrity** (`computer_vision/detectors/camera_integrity.py`): Detects dark/dim frames, covered/blurred lenses (Laplacian variance + std checks), frozen feeds, and oversized decompression-bomb frame dimensions.
  - **Live UI + Backend `423` Enforcement**: If the camera is covered, disconnected, missing a candidate face, or sees multiple faces on a camera-required session, `LiveExamPage` locks questions, navigation, and submission behind a full presence curtain until a verified single face returns, while `PUT /api/v1/exams/{session_id}/answers` returns HTTP `423 Locked`.
  - **MediaPipe & Optional YOLO Telemetry** (`computer_vision/`): Tracks face absence, multiple faces, 3D head pose (`solvePnP`), iris gaze orientation, and optional Ultralytics YOLO electronic device detection (`laptop`, `remote`, `keyboard`, `cell_phone`, `tv_or_monitor`) when `YOLO_ENABLED=true`.
- **Background Sound / Voice Guard (Warning Popup → Auto-Cancel)**:
  - **Client Vocal-Band Speech Monitor** (`frontend/src/hooks/useAudioProctor.ts`): Uses the Web Audio API bandpass (`300–3400 Hz`) speech energy analyzer with calibration/cooldown controls while voice permissions stay active via `Permissions-Policy: camera=(self), microphone=(self), geolocation=()`.
  - **1st Warning → 2nd Cancellation**: The 1st detected background voice/speech triggers an on-screen warning popup modal (`1/2`); a 2nd detection bypasses event deduplication cooldowns on the backend and immediately cancels and auto-submits the exam (`background_audio_violation`).
- **Browser Activity Guard, Risk Engine & Live WebSockets**:
  - **Tab Switch / Window Minimize**: Immediately ends and auto-submits the exam (`auto_submit_on_tab_switch: true`).
  - **Camera Malpractice Threshold**: Progressive warnings culminating in auto-submission after `3` camera malpractice incidents (`max_camera_warnings: 3`).
  - **Single-Use WebSocket Tickets & IDOR Guard**: WebSockets (`/api/v1/ws/proctoring/{exam_session_id}` and `/api/v1/ws/admin/proctoring`) authenticate via short-lived single-use tickets (`POST /api/v1/auth/ws-ticket`) and enforce strict session owner/admin verification for human review (`Approve`, `Flag`, `Invalidate`).
- **Privacy by Default**: Webcam frames and audio samples are analyzed ephemerally (`PROCTORING_STORE_SNAPSHOTS=false` by default). See [`docs/PROCTORING_LIMITATIONS.md`](docs/PROCTORING_LIMITATIONS.md) for known boundaries.

### 5. Authentication, Security & Administration
- **Argon2id Password Hashing** (`time_cost=3`, `memory_cost=65536`, `parallelism=2`).
- **JWT + Atomic Refresh Rotation**: Short-lived access JWTs paired with SHA-256-hashed refresh tokens using atomic `find_one_and_update` rotation and `family_id` reuse detection, `HttpOnly`/`SameSite`/`Secure` cookies, double-submit `X-CSRF-Token` validation, and cross-tab logout sync.
- **Account & Service Hardening**: Email verification, password reset & rate-limited password change, role-change token revocation, failed-login account lockout (`$inc`), fail-closed `CV_SERVICE_API_KEY` header authentication (`X-CV-Key`) between backend and CV microservice, ReportLab XML escaping, recursive fixed-point XSS & NoSQL (`$` / `.`) sanitization, and strict HSTS/CSP/`Permissions-Policy` headers at both FastAPI middleware and Caddy proxy layers.
- **Role-Based Admin Console** (`/admin/*`): Platform analytics, user management, question CRUD & CSV/JSON import, assessment template & proctoring policy editor, live proctoring monitor, audit logs, and global risk-weight settings.

---

## Architecture & Repository Structure

```text
QUIZVERSE/
├── backend/                     # FastAPI REST & WebSocket API
│   ├── app/
│   │   ├── api/v1/              # admin, analytics, assessments, auth, exams, notifications, personality, proctoring, shares, ws
│   │   ├── core/                # Pydantic settings, MongoDB connection/indexes/transactions, logging, seeding
│   │   ├── middleware/          # SecurityHeadersMiddleware, RequestGuardMiddleware, SlidingWindowRateLimiter
│   │   ├── repositories/        # Base data-access helpers with projection & pagination support
│   │   ├── schemas/             # Strict Pydantic v2 request/response models & domain constants
│   │   ├── security/            # Argon2id hashing, JWT/WS-ticket/camera-token helpers, sanitizer
│   │   └── services/            # analytics, audit, auth, email, exam, pdf, personality, proctoring, question, share
│   ├── tests/                   # Pytest backend API, proctoring safety, share links, security, and admin tests
│   ├── Dockerfile
│   └── requirements.txt
├── computer_vision/             # OpenCV + MediaPipe + optional YOLO module (embedded or microservice)
│   ├── detectors/               # camera_integrity, face_detector, head_gaze, device_detector
│   ├── models/                  # CVConfig and FrameAnalysisResult schemas
│   ├── proctoring/              # Ephemeral ProctoringFramePipeline
│   ├── services/                # Standalone FastAPI + WebSocket server (:8001) with X-CV-Key auth
│   ├── tracking/                # Thread-safe temporal transition tracker with stale session TTL eviction
│   ├── tests/                   # Pytest CV unit, blurred/covered lens, & microservice guard tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                    # React 18 + TypeScript + Vite + Tailwind CSS SPA
│   ├── src/
│   │   ├── __tests__/           # Vitest + React Testing Library UI, safety lock & share invite tests
│   │   ├── components/          # Footer, Navbar, QuestionRenderer, QuizverseLogo, ShareExamModal
│   │   ├── context/             # AuthContext (with cross-tab sync), ToastContext
│   │   ├── hooks/               # useAudioProctor, useBrowserProctor, useWebcamProctor
│   │   ├── layouts/             # DashboardLayout
│   │   ├── pages/               # Landing, Auth, Dashboard, Exam Room, Results, Personality, Invite, Admin pages
│   │   ├── routes/              # ProtectedRoute (auth + admin guard)
│   │   ├── services/            # API client + 401 refresh + WS ticket URL builder
│   │   └── types/               # Shared TypeScript interfaces
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── datasets/                    # Curated 273-question GK/IQ seed JSON & sample bulk import CSV
├── deploy/aws/                  # CloudFormation EC2 + Caddyfile + SSM deployment scripts
├── docs/                        # Architecture, DB Schema, Security, Proctoring Limitations, AWS Deployment
├── scripts/                     # Dataset builder/importer, DB seeder, env initializer, local Windows scripts
├── .env.example                 # Environment configuration template
├── docker-compose.yml           # Local containerized development stack (MongoDB replica set + CV + Backend + Frontend)
├── docker-compose.prod.yml      # Production stack adding Caddy 2.8 automatic TLS reverse proxy
├── START_QUIZVERSE.bat          # One-click Windows local startup
└── STOP_QUIZVERSE.bat           # One-click Windows local shutdown
```

---

## Routes & API Endpoints Overview

### Frontend Routes (`frontend/src/App.tsx`)
- **Public**: `/`, `/register`, `/login`, `/verify-email`, `/forgot-password`, `/reset-password`, `/invite/:shareCode`
- **Learner (Authenticated)**: `/dashboard`, `/assessments`, `/configure-exam`, `/pre-exam`, `/exam/:sessionId`, `/results/:sessionId`, `/personality/:sessionId`, `/personality/report/:sessionId`, `/profile`, `/history`
- **Administrator (`role=admin`)**: `/admin`, `/admin/questions`, `/admin/users`, `/admin/assessments`, `/admin/proctoring`, `/admin/settings`

### Backend API Prefixes (`/api/v1`)
- `/api/v1/auth/*` — Registration, email verification, login, refresh rotation, logout, password change/reset, profile, active sessions, single-use `POST /auth/ws-ticket`
- `/api/v1/assessments/*` — Public catalog/stats (`273+` verified questions, `12` personality modules) and configured assessment templates (`16+` seeded papers)
- `/api/v1/shares/*` — Create, list, revoke share links (`ShareExamModal`), browse answer-free picker questions, and resolve public invite previews (`GET /shares/{share_code}`)
- `/api/v1/exams/*` — Start session (validating `camera_check_token` & optional `share_code`), autosave answers (enforcing `423` lock if camera missing), submit, JSON results, summary history (answer keys excluded), PDF scorecard export
- `/api/v1/personality/*` — `12` personality inventories (`5`-pt & `7`-pt scales, `12` statements each), start/save/submit, trait profile, PDF report export
- `/api/v1/proctoring/*` — Pre-exam camera check, explicit consent logging, browser & background audio events, CV frame telemetry & presence locking
- `/api/v1/analytics/dashboard` — Learner performance trends, milestone progress, and KPI summaries
- `/api/v1/notifications/*` — User alerts and read status management
- `/api/v1/admin/*` — Admin KPIs, users, questions (CRUD/import/sync), assessments, proctoring review, audit logs, system settings
- `/api/v1/ws/proctoring/{exam_session_id}` & `/api/v1/ws/admin/proctoring` — Ticket-authenticated live WebSocket telemetry streams
- `/health` — Service liveness probe

---

## Database Collections (MongoDB)

QUIZVERSE persists data across **16 indexed MongoDB collections** (with `$jsonSchema` validators on `users`, `questions`, and `examination_sessions`, TTL indexes on `refresh_tokens`, `proctoring_events`, `notifications`, and `shared_links`, and ACID transaction support when connected to a MongoDB replica set):

`users` · `refresh_tokens` · `assessments` · `questions` · `examination_sessions` · `examination_answers` · `examination_results` · `personality_responses` · `personality_profiles` · `proctoring_sessions` · `proctoring_events` · `audit_logs` · `notifications` · `question_sources` · `system_settings` · `shared_links`

See [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md) for the schema overview and index strategy.

---

## Quick Start (Local Development)

### Prerequisites
- **Python** 3.12+
- **Node.js** 20+
- **MongoDB** 8.x running on `127.0.0.1:27017` (or Docker Desktop to use `docker-compose.yml`)

### Option 1: One-Click Windows Startup
Double-click [`START_QUIZVERSE.bat`](START_QUIZVERSE.bat) to:
1. Ensure `.env` exists from `.env.example` (`scripts/ensure_env.py`) with generated dev secrets.
2. Verify MongoDB connectivity and idempotently seed collections, assessments, and the 273-question bank (`scripts/seed_db.py`).
3. Launch the FastAPI backend (`http://127.0.0.1:8000`) and Vite frontend (`http://localhost:5173`), opening the browser automatically.

Double-click [`STOP_QUIZVERSE.bat`](STOP_QUIZVERSE.bat) to stop the local background servers.

### Option 2: Manual Local Setup
1. **Configure Environment**:
   ```powershell
   Copy-Item .env.example .env
   # Update JWT_SECRET_KEY, JWT_REFRESH_SECRET_KEY, CSRF_SECRET_KEY, CV_SERVICE_API_KEY, and SEED_ADMIN_PASSWORD
   ```
2. **Dataset Build, Backend & Seeding**:
   ```powershell
   python -m venv .venv --system-site-packages
   .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   $env:PYTHONPATH = "$PWD\backend;$PWD"
   .venv\Scripts\python.exe scripts\build_seed_dataset.py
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
| `CV_SERVICE_MODE`, `CV_SERVICE_URL`, `CV_SERVICE_API_KEY` | Choose `embedded` (in-process) or `service` (HTTP calls to `computer_vision` container authenticated via `X-CV-Key`) |
| `YOLO_ENABLED`, `YOLO_MODEL_PATH`, `YOLO_CONFIDENCE_THRESHOLD` | Toggle optional Ultralytics YOLO electronic device detection |
| `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD` | Initial administrator account seeded by `scripts/seed_db.py` |

---

## Automated Testing

```powershell
# Computer Vision + Backend API / Security / Proctoring / Share Link suites (21 tests via Pytest)
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPATH = "$PWD\backend;$PWD"
.venv\Scripts\python.exe -m pytest -p no:cacheprovider computer_vision/tests backend/tests -v

# Frontend UI, Camera Lock, Personality & Share Invite suite (7 tests via Vitest + RTL)
cd frontend
npm test -- --run
npm run build
```

---

## AWS Production Deployment

QUIZVERSE includes an automated AWS CloudFormation + Docker Compose + Caddy HTTPS stack under [`deploy/aws/`](deploy/aws/):
- Provisions an EC2 instance (`c7i-flex.large`, encrypted `40 GiB` GP3 EBS, Elastic IP, IMDSv2 enforced, no open SSH by default — managed via AWS Systems Manager).
- Reads encrypted admin and SMTP parameters cleanly from AWS Systems Manager Parameter Store (`/quizverse/prod/*`).
- Terminates Let's Encrypt HTTPS and WebSockets via Caddy (`deploy/aws/Caddyfile`) for either a custom domain or automatic `https://quizverse.<ElasticIP>.sslip.io` with `Permissions-Policy: camera=(self), microphone=(self), geolocation=()` and `Content-Security-Policy` headers.

See [`docs/AWS_DEPLOYMENT.md`](docs/AWS_DEPLOYMENT.md) for AWS instructions or [`docs/FREE_STUDENT_DEPLOYMENT.md`](docs/FREE_STUDENT_DEPLOYMENT.md) for the **$0/month student setup** (Vercel Free + Render Free / Hugging Face Spaces Docker + MongoDB Atlas M0 Free, no credit card).

---

## Documentation Index

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Modular 4-layer architecture
- [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md) — MongoDB collections, indexes, and transaction support
- [`docs/SECURITY_AND_BACKUP.md`](docs/SECURITY_AND_BACKUP.md) — Security controls, production checklist, and MongoDB backup/restore runbook
- [`docs/PROCTORING_LIMITATIONS.md`](docs/PROCTORING_LIMITATIONS.md) — Proctoring signal weights, privacy defaults, and honest limitations
- [`docs/AWS_DEPLOYMENT.md`](docs/AWS_DEPLOYMENT.md) — CloudFormation + SSM + Caddy HTTPS deployment guide
- [`docs/FREE_STUDENT_DEPLOYMENT.md`](docs/FREE_STUDENT_DEPLOYMENT.md) — Free Vercel + Render/Hugging Face Docker + MongoDB Atlas M0 student deployment guide
