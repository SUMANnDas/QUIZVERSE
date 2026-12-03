<div align="center">

# QUIZVERSE

**Secure Full-Stack Examination, Cognitive Benchmarking, Behavioral Profiling & Multimodal Proctoring Platform**

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18.3-61DAFB?style=for-the-badge&logo=react&logoColor=111827)
![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-8.0-47A248?style=for-the-badge&logo=mongodb&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV_%2B_MediaPipe-CV_Proctoring-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)
![Vercel](https://img.shields.io/badge/Vercel-Edge_Frontend-000000?style=for-the-badge&logo=vercel&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_%2B_AWS-Cloud_Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)

[Live Deployments](#-live-deployments) · [Core Capabilities](#-core-capabilities) · [Architecture](#-system-architecture) · [Proctoring & Security](#-proctoring--anti-cheating-enforcement) · [Quick Start](#-quick-start-local-development) · [Cloud Deployment](#-cloud--free-tier-deployment) · [API Reference](#-routes--api-reference)

</div>

---

QUIZVERSE unifies server-authoritative Knowledge & IQ testing, non-clinical Personality & Behavioral profiling, shareable candidate invite links, and privacy-first computer vision + Web Audio proctoring inside a clean modular architecture. Objective evaluation and psychometric self-reflection remain strictly separated while sharing enterprise-grade authentication, audit logging, and PDF scorecard generation.

---

## 🌐 Live Deployments

| Environment | URL | Role & Runtime Notes |
| --- | --- | --- |
| **AWS Full-Stack** | https://quizverse.13.237.134.49.sslip.io | Complete Docker Compose stack (`Caddy 2.8` HTTPS, `React/Nginx`, `FastAPI`, `CV Service`, `MongoDB 8.0` replica set) on EC2 (`ap-southeast-2`). |
| **Vercel Edge SPA** | https://frontend-two-swart-10.vercel.app | Vercel Free (Hobby) React/Vite deployment with `Permissions-Policy` security headers and `/api/*` rewrites ([`frontend/vercel.json`](frontend/vercel.json)). |

> **Zero-Cost Student Migration Path:** [`render.yaml`](render.yaml), [`deploy/free/Dockerfile.hf`](deploy/free/Dockerfile.hf), and [`docs/FREE_STUDENT_DEPLOYMENT.md`](docs/FREE_STUDENT_DEPLOYMENT.md) provide a complete **$0/month (no credit card)** deployment path on Vercel + Render/Hugging Face Spaces + MongoDB Atlas M0 once AWS credits expire.

---

## ✨ Core Capabilities

### 1. General Knowledge & Cognitive / IQ Engine
- **273 Validated Curated Seed Questions** ([`datasets/processed/gk_iq_seed.json`](datasets/processed/gk_iq_seed.json)): `143` General Knowledge items across `11` disciplines and `130` IQ & Reasoning items across `10` cognitive domains (`13` verified questions per subcategory across all `21` domains).
- **16 Pre-Configured Exam Templates + Custom Builder**: Includes balanced benchmarks, domain sprints, computer science & engineering sets, data interpretation, and customizable exam creation ([`AssessmentConfigPage.tsx`](frontend/src/pages/AssessmentConfigPage.tsx)).
- **7 Interactive Question Formats**: `single_choice`, `multiple_select`, `true_false`, `numerical` (configurable tolerance), `sequence`, `image_based` (inline SVG spatial/geometric puzzles), and `logical_puzzle`.
- **Calibrated Difficulty & Adaptive Routing**: Mixed distributions (`easy` `1.0x`, `medium` `1.35x`, `hard` `1.75x`, `expert` `2.0x`) or real-time **adaptive difficulty progression** adjusted after each answered question.
- **Server-Authoritative Integrity**: Cryptographic pre-exam camera tokens, server-enforced expiry clocks, per-session question/option shuffling, debounced + explicit answer saving, atomic submission locking (`find_one_and_update`), zero answer-key exposure before submission, and downloadable **ReportLab PDF scorecards**.

<details>
<summary><strong>View all 21 Knowledge & Cognitive Subcategories</strong></summary>

| Domain Track | Count | Subcategories |
| --- | --- | --- |
| **General Knowledge** | `11` domains (`143` Qs) | Indian General Knowledge · World General Knowledge · History · Geography · Science · Technology · Computer Science · Current Affairs · Sports · Politics and Economy · Art and Culture |
| **IQ & Logical Reasoning** | `10` domains (`130` Qs) | Numerical Reasoning · Logical Reasoning · Verbal Reasoning · Pattern Recognition · Spatial Reasoning · Mathematical Aptitude · Analytical Reasoning · Critical Thinking · Sequence Completion · Problem Solving |

</details>

---

### 2. Personality & Behavioral Assessment Studio
- **12 Validated Self-Reflection Frameworks (`144` Balanced Statements)**: Each inventory contains `12` forward- and reverse-scored statements normalized onto a **`0–100`** trait spectrum with **Low / Moderate / High** band interpretations, radar profiles, workplace recommendations, and clear non-clinical disclosures.
- **Dual Likert Spectrum**: Candidates can complete any inventory using either a **7-Point Spectrum** (`1–7`, default in Studio UI) or a **5-Point Classic** (`1–5`) scale.
- **Redesigned Dark High-Contrast Workspace** ([`PersonalityExamPage.tsx`](frontend/src/pages/PersonalityExamPage.tsx)): High-contrast dark tactile Likert cards (`bg-slate-900`/`bg-slate-950`), **Guided Focus** vs. **All Items** modes, self-context tags (`Consistent Habit`, `Depends on Context`, `Skill I'm Building`), item flagging to revisit, live trait coverage progress, and keyboard shortcuts (`1–7`, `←` / `→`).

<details>
<summary><strong>View all 12 Personality & Behavioral Frameworks</strong></summary>

| Slug | Framework | Measured Dimensions |
| --- | --- | --- |
| `big_five` | Big Five Personality Assessment | Openness, Conscientiousness, Extraversion, Agreeableness, Neuroticism |
| `work_style` | Work Style Assessment | Autonomy, Structure, Pace, Deep Focus, Adaptability |
| `leadership_style` | Leadership Style Assessment | Visionary, Coaching, Democratic, Analytical, Decisive |
| `communication_style` | Communication Style Assessment | Assertiveness, Active Listening, Clarity, Diplomacy, Expressiveness |
| `decision_making` | Decision-Making Style Assessment | Analytical, Intuitive, Collaborative, Decisive, Risk Tolerance |
| `emotional_intelligence` | Emotional Intelligence Self-Assessment | Self-Awareness, Self-Regulation, Empathy, Motivation, Social Skills |
| `career_interest` | Career Interest Assessment | Investigative, Artistic, Social, Enterprising, Conventional, Realistic |
| `teamwork` | Teamwork & Collaboration Assessment | Reliability, Constructive Feedback, Conflict Resolution, Shared Ownership, Inclusivity |
| `learning_style` | Cognitive & Learning Preference Inventory | Visual-Spatial, Conceptual Depth, Hands-On Practice, Structured Review, Collaborative Synthesis |
| `stress_resilience` | Stress Resilience & Composure Inventory | Emotional Recovery, Pressure Composure, Cognitive Reframing, Boundary Setting, Sustained Optimism |
| `creativity_innovation` | Creativity & Divergent Thinking Inventory | Idea Fluency, Curiosity & Exploration, Experimentation, Cross-Domain Synthesis, Originality |
| `conflict_negotiation` | Conflict Resolution & Negotiation Style | Collaborative Solving, Principled Assertiveness, Perspective Taking, De-escalation, Constructive Compromise |

</details>

---

### 3. Shareable Candidate Assessment & Question Links
- **Flexible Invite Creation** ([`ShareExamModal.tsx`](frontend/src/components/ShareExamModal.tsx) · [`shares.py`](backend/app/api/v1/shares.py)): Create tracked links for any curated exam template, custom configuration, hand-picked question bundle (via answer-free question picker), or personality inventory with optional expiration windows and attempt limits.
- **Zero Answer-Key Leakage**: Public invitation previews (`GET /api/v1/shares/{share_code}` & `/invite/:shareCode`) expose only title, pacing, topic/dimension previews, and proctoring policies—never correct answers, explanations, or raw question IDs.
- **Seamless Onboarding Redirect**: Recipients routed from `/invite/:shareCode` through Sign In, Registration, or Email Verification return automatically to their exact invitation (`qv_pending_invite`).

---

## 🛡 Proctoring & Anti-Cheating Enforcement

QUIZVERSE enforces **ephemeral, consent-first multimodal proctoring** (`PROCTORING_STORE_SNAPSHOTS=false` by default; no continuous video or audio recording is persisted).

| Signal Layer | Detection Mechanism | Automated Enforcement |
| --- | --- | --- |
| **Background Voice & Speech Guard** | Client Web Audio API bandpass RMS analyzer (`300–3400 Hz`) + pre-exam silent-room mic check ([`useAudioProctor.ts`](frontend/src/hooks/useAudioProctor.ts)) | **1st detection:** Warning popup modal (`1/2`) · **2nd detection:** Bypasses cooldown dedup and immediately cancels & auto-submits (`background_audio_violation`) |
| **Mandatory Live Camera Presence & Covered Lens Lock** | Fast local lens-cover check + backend/CV OpenCV integrity (darkness, Laplacian blur, frozen feed, decompression-bomb bounds) + MediaPipe single-face check with OpenCV Haar fallback | Locks exam UI (`camera-presence-lock-overlay`) and rejects answer writes with **HTTP `423 Locked`** until a single verified face returns (`camera_check_token` required before start) |
| **Tab Switch / Window Minimize** | Browser `visibilitychange` & `blur` telemetry ([`useBrowserProctor.ts`](frontend/src/hooks/useBrowserProctor.ts)) | Immediately terminates and auto-submits (`tab_switch_violation`) when `auto_submit_on_tab_switch: true` |
| **Camera Malpractice Threshold** | Multiple faces, prolonged absence, head-pose (`solvePnP`), iris gaze deviation, covered/revoked feed | Progressive on-screen warnings; cancels & auto-submits at **`3/3`** (`camera_malpractice_limit_exceeded`) |
| **Optional Device Detection** | Optional Ultralytics YOLOv8 (`cell_phone`, `laptop`, `tv_or_monitor`, `remote`, `keyboard`) when `YOLO_ENABLED=true` | Logged as high-severity integrity event with weighted repeat risk scoring |
| **Live Admin Review Stream** | Single-use WebSocket ticket auth (`POST /api/v1/auth/ws-ticket`) with owner/admin IDOR enforcement | Streams live events & risk classifications (`Normal`, `Low`, `Moderate`, `High`) to `/admin/proctoring` for `Approve`, `Flag`, or `Invalidate` decisions |

See [`docs/PROCTORING_LIMITATIONS.md`](docs/PROCTORING_LIMITATIONS.md) for signal weights and environmental boundaries.

---

## 🏛 System Architecture

```mermaid
flowchart LR
    Browser["Browser Client (React 18 + Tailwind + Webcam + Web Audio Guard)"]
    Edge["Edge / Reverse Proxy (Vercel Rewrites or Caddy 2.8 TLS)"]
    API["FastAPI Core API (REST + Auth + Exam Engine + WS Hub)"]
    CV["Computer Vision Service (OpenCV Integrity + MediaPipe + Haar Fallback)"]
    DB["MongoDB 8.0 (16 Indexed Collections + ACID Transactions)"]

    Browser -->|"HTTPS / WSS (First-Party Cookies + Bearer + WS Ticket)"| Edge
    Edge -->|"/api/* + /health"| API
    API -->|"POST /analyze-frame (X-CV-Key)"| CV
    API -->|"Motor Async + Schema Validation"| DB
```

### Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React `18.3`, TypeScript `5.7`, Vite `6`, Tailwind CSS `3.4`, React Router `6`, TanStack React Query `5`, Recharts, Framer Motion, Lucide React, jsPDF |
| **Backend API** | Python `3.12+`, FastAPI, Uvicorn, Pydantic v2, Motor + PyMongo (`4.x`), Argon2id (`argon2-cffi`), PyJWT (`HS256`), ReportLab (`PDF`), HTTPX, Bleach |
| **Computer Vision** | OpenCV Headless (`>=4.10.0`), MediaPipe (`0.10.14–0.10.21` `FaceDetection` + `FaceMesh`), OpenCV Haar Cascade fallback, optional Ultralytics YOLOv8 |
| **Database** | MongoDB `8.0` (`16` collections, `$jsonSchema` validators, TTL indexes, replica-set transactions) |
| **Infrastructure & Security** | Docker & Docker Compose, Caddy `2.8` (automatic Let's Encrypt HTTPS), Vercel (`frontend/vercel.json`), Render (`render.yaml`), Hugging Face Spaces (`Dockerfile.hf`), AWS CloudFormation + SSM |
| **Automated Testing** | Pytest + `pytest-asyncio` + `mongomock-motor` (`22` backend/CV tests), Vitest + React Testing Library + JSDOM (`7` frontend tests) |

### Repository Layout

```text
QUIZVERSE/
├── backend/                     # FastAPI REST & WebSocket application
│   ├── app/
│   │   ├── api/v1/              # admin, analytics, assessments, auth, exams, notifications, personality, proctoring, shares, ws
│   │   ├── core/                # config, database (16 collections & validators), logging, seed (16 templates, 273 Qs)
│   │   ├── middleware/          # SecurityHeadersMiddleware, RequestGuardMiddleware, SlidingWindowRateLimiter
│   │   ├── repositories/        # Pagination, projection & ObjectId helpers
│   │   ├── schemas/             # Strict Pydantic v2 models (extra="forbid") & domain constants
│   │   ├── security/            # Argon2id hashing, JWT/WS-ticket/camera-token helpers, fixed-point sanitizer
│   │   └── services/            # analytics, audit, auth, email, exam, pdf, personality, proctoring, question, share
│   ├── tests/                   # Auth/security, exam engine/personality/shares, and audio/camera-lock/WS IDOR tests
│   ├── Dockerfile               # Binds ${PORT:-8000} (Compose, Render, and Hugging Face compatible)
│   └── requirements.txt
├── computer_vision/             # Embedded or standalone FastAPI CV microservice (:8001)
│   ├── detectors/               # camera_integrity, face_detector, head_gaze, device_detector
│   ├── models/                  # CVConfig & FrameAnalysisResult schemas
│   ├── proctoring/              # Ephemeral ProctoringFramePipeline
│   ├── services/                # Standalone server with fail-closed X-CV-Key enforcement
│   ├── tracking/                # Thread-safe temporal tracker with stale session TTL eviction
│   └── tests/                   # Blurred/covered lens, decompression-bomb, Haar fallback, & X-CV-Key guard tests
├── frontend/                    # React + TypeScript + Vite SPA
│   ├── src/
│   │   ├── __tests__/           # Vitest suite (auth, catalog, exam autosave, tab switch, camera lock, invite, personality)
│   │   ├── components/          # Footer, Navbar, QuestionRenderer, QuizverseLogo, ShareExamModal
│   │   ├── context/             # AuthContext (with cross-tab logout sync), ToastContext
│   │   ├── hooks/               # useAudioProctor, useBrowserProctor, useWebcamProctor
│   │   ├── pages/               # Landing, Auth, Dashboard, Config, Pre-Exam Check, Live Exam, Personality, Invite, Admin
│   │   └── services/            # API client (401 refresh, FormData upload, resolveWsBaseUrl for single/split origins)
│   ├── nginx.conf
│   └── vercel.json              # Vercel Edge SPA rewrites, /api proxy, Permissions-Policy & CSP headers
├── datasets/processed/          # Curated 273-question GK/IQ dataset & bulk CSV sample
├── deploy/
│   ├── aws/                     # CloudFormation EC2, Caddyfile, PowerShell deployer
│   └── free/                    # Dockerfile.hf for Hugging Face Docker Spaces (16 GB RAM Free)
├── docs/                        # Architecture, DB Schema, Security, Limitations, AWS & Free Student Guides
├── scripts/                     # build_seed_dataset.py, seed_db.py, import_dataset.py, ensure_env.py, local scripts
├── render.yaml                  # One-click Render Free Web Service Blueprint
├── docker-compose.yml           # Local containerized dev stack (MongoDB rs0 + CV + Backend + Frontend)
├── docker-compose.prod.yml      # Production stack adding Caddy 2.8 reverse proxy
├── START_QUIZVERSE.bat          # One-click Windows local startup
└── STOP_QUIZVERSE.bat           # One-click Windows local shutdown
```

---

## 🔒 Security Highlights

- **Password & Token Security**: Argon2id hashing (`time_cost=3`, `memory_cost=65536`, `parallelism=2`), `15m` access JWTs, atomic `find_one_and_update` refresh token rotation with `family_id` reuse revocation, rate-limited password changes, and automatic token revocation upon role updates.
- **Transport & Request Hardening**: `HttpOnly`/`SameSite`/`Secure` cookies + double-submit HMAC `X-CSRF-Token`, fail-closed `CV_SERVICE_API_KEY` (`hmac.compare_digest`), single-use `45s` WebSocket tickets (`POST /api/v1/auth/ws-ticket`), untrusted `X-Forwarded-For` protection, recursive fixed-point XSS + NoSQL (`$` / `.`) sanitization, and ReportLab XML escaping.
- **Browser & Proxy Policies**: Coordinated `Permissions-Policy: camera=(self), microphone=(self), geolocation=()`, `Strict-Transport-Security`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and strict `Content-Security-Policy` headers across FastAPI middleware, Caddy, Nginx, and Vercel.

---

## 🧭 Routes & API Reference

### Frontend Routes ([`frontend/src/App.tsx`](frontend/src/App.tsx))
- **Public**: `/` · `/register` · `/login` · `/verify-email` · `/forgot-password` · `/reset-password` · `/invite/:shareCode`
- **Learner (Authenticated)**: `/dashboard` · `/assessments` · `/configure-exam` · `/pre-exam` · `/exam/:sessionId` · `/results/:sessionId` · `/personality/:sessionId` · `/personality/report/:sessionId` · `/profile` · `/history`
- **Administrator (`role=admin`)**: `/admin` · `/admin/questions` · `/admin/users` · `/admin/assessments` · `/admin/proctoring` · `/admin/settings`

### Backend API Prefixes (`/api/v1`)
- `/api/v1/auth/*` — Registration, email verification, login, atomic refresh, logout, password change/reset, active session revocation, `POST /auth/ws-ticket`
- `/api/v1/assessments/*` — Public stats (`273` Qs, `21` subcategories, `12` personality frameworks), catalog metadata, and `16` curated templates
- `/api/v1/shares/*` — Create, list, revoke share links; browse answer-free picker questions; resolve public invites (`GET /shares/{share_code}`)
- `/api/v1/exams/*` — Start exam (validates `camera_check_token` & `share_code`), autosave (`423 Locked` when camera missing), atomic submit, JSON & PDF scorecards, history summaries (excluding `question_breakdown`)
- `/api/v1/personality/*` — Start/save/submit across `12` inventories (`5`-pt & `7`-pt scales, context tags, flags), `0–100` trait profile, PDF export
- `/api/v1/proctoring/*` — Pre-exam camera verification, consent logging, browser & background audio events, CV frame analysis & presence lock control
- `/api/v1/analytics/dashboard` · `/api/v1/notifications/*` · `/api/v1/admin/*` · `/api/v1/ws/proctoring/{exam_session_id}` · `/api/v1/ws/admin/proctoring` · `/health`

### Database Collections (`16` Indexed Collections)
`users` · `refresh_tokens` · `assessments` · `questions` · `examination_sessions` · `examination_answers` · `examination_results` · `personality_responses` · `personality_profiles` · `proctoring_sessions` · `proctoring_events` · `audit_logs` · `notifications` · `question_sources` · `system_settings` · `shared_links`

See [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md) for validators, composite indexes, and TTL policies.

---

## ⚡ Quick Start (Local Development)

### Prerequisites
- **Python** `3.12+`
- **Node.js** `20+`
- **MongoDB** `8.x` running on `127.0.0.1:27017` (or Docker Desktop for Compose)

### Option 1: One-Click Windows Launcher
Double-click [`START_QUIZVERSE.bat`](START_QUIZVERSE.bat) to generate `.env` from [`.env.example`](.env.example), initialize/seed all `273` questions & `16` templates, start FastAPI (`:8000`) and Vite (`:5173`), and open the browser automatically. Use [`STOP_QUIZVERSE.bat`](STOP_QUIZVERSE.bat) to shut down local background processes.

### Option 2: Manual Setup
```powershell
# 1. Configure secrets in .env
Copy-Item .env.example .env

# 2. Setup Python virtual environment, rebuild dataset & seed MongoDB
python -m venv .venv --system-site-packages
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
$env:PYTHONPATH = "$PWD\backend;$PWD"
.venv\Scripts\python.exe scripts\build_seed_dataset.py
.venv\Scripts\python.exe scripts\seed_db.py
.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload

# 3. Run Vite frontend in another terminal
cd frontend
npm install
npm run dev
```

### Option 3: Docker Compose
```bash
cp .env.example .env
# Local dev stack (Frontend :5173, Backend :8000, CV :8001, MongoDB rs0)
docker compose up --build

# Production stack with Caddy 2.8 HTTPS (:80/:443)
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec -T backend python /app/scripts/seed_db.py
```

---

## ☁ Cloud & Free-Tier Deployment

| Target | Entry Config | Documentation |
| --- | --- | --- |
| **Vercel Free (Frontend)** | [`frontend/vercel.json`](frontend/vercel.json) | Set Root Directory to `frontend` and deploy via `vercel --prod` (configure `/api/*` rewrite destination + optional `VITE_WS_BASE_URL`). |
| **Render Free (Backend + CV)** | [`render.yaml`](render.yaml) | Blueprint Docker web service with `CV_SERVICE_MODE=embedded` (requires free MongoDB Atlas M0 URI). |
| **Hugging Face Docker Free** | [`deploy/free/Dockerfile.hf`](deploy/free/Dockerfile.hf) | Single-container `16 GB RAM / 2 vCPU` Space binding port `7860` (`CV_SERVICE_MODE=embedded`). |
| **AWS EC2 + Caddy Production** | [`deploy/aws/`](deploy/aws/) | Automated CloudFormation + SSM Parameter Store + Caddy Let's Encrypt HTTPS deployment (`deploy_aws.ps1`). |

---

## ⚙ Environment Variables (`.env`)

Copy [`.env.example`](.env.example) to `.env` (never commit real secrets):

| Variable Group | Purpose |
| --- | --- |
| `APP_ENV`, `COOKIE_SECURE`, `COOKIE_SAMESITE` | Enforces strict secret checks (`min 32 chars`) and `Secure` cookies when `APP_ENV=production`. |
| `FRONTEND_URL`, `CORS_ORIGINS`, `CORS_ORIGIN_REGEX` | Exact allowed browser origins plus optional regex (e.g., `^https://.*\.vercel\.app$`). |
| `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, `CSRF_SECRET_KEY` | Signing keys for access tokens, refresh tokens, `camera_check_token`, `ws_ticket`, and CSRF tokens. |
| `MONGODB_URI`, `MONGODB_DB_NAME` | Local MongoDB, Compose replica set (`?replicaSet=rs0`), or MongoDB Atlas M0 (`mongodb+srv://...`). |
| `EMAIL_TRANSPORT`, `SMTP_*`, `FROM_EMAIL` | `local_outbox` writes dev emails to `backend/local_outbox/`; `smtp` delivers via SSL (`465`) or STARTTLS (`587`). |
| `CV_SERVICE_MODE`, `CV_SERVICE_URL`, `CV_SERVICE_API_KEY` | `embedded` (single-container) or `service` (microservice calls authenticated via `X-CV-Key`). |
| `YOLO_ENABLED`, `PROCTORING_STORE_SNAPSHOTS` | Controls optional YOLO object detection and privacy snapshot retention (`false` by default). |
| `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD` | Initial administrator credentials created by `scripts/seed_db.py`. |

---

## 🧪 Automated Testing & Verification

```powershell
# Computer Vision + Backend API, Proctoring Safety, Share Links & Security (22 Pytest tests)
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPATH = "$PWD\backend;$PWD"
.venv\Scripts\python.exe -m pytest -p no:cacheprovider computer_vision/tests backend/tests -v

# Frontend UI, Camera Lock Overlay, Personality Studio & Invite Flow (7 Vitest tests + Production Build)
cd frontend
npm test -- --run
npm run build
```

---

## 📚 Documentation Index

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Modular 4-layer architecture and request lifecycle
- [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md) — 16 MongoDB collections, validators, indexes, and transaction design
- [`docs/SECURITY_AND_BACKUP.md`](docs/SECURITY_AND_BACKUP.md) — Security hardening controls, production checklist, and MongoDB backup runbook
- [`docs/PROCTORING_LIMITATIONS.md`](docs/PROCTORING_LIMITATIONS.md) — Signal weights, privacy guarantees, and known technical boundaries
- [`docs/AWS_DEPLOYMENT.md`](docs/AWS_DEPLOYMENT.md) — CloudFormation + SSM Parameter Store + Caddy HTTPS deployment guide
- [`docs/FREE_STUDENT_DEPLOYMENT.md`](docs/FREE_STUDENT_DEPLOYMENT.md) — Step-by-step `$0/month` student deployment guide (Vercel + Render/Hugging Face + Atlas M0)
