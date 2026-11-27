# QUIZVERSE — Secure Intelligent Assessment Platform

QUIZVERSE is a full-stack online assessment platform unifying adaptive **General Knowledge & IQ examinations**, **non-clinical Personality & Behavioral self-assessments**, **server-authoritative examination timing**, and **consent-driven Computer Vision proctoring**.

## Architecture

- **`frontend/`**: React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, TanStack Query, React Router, Recharts.
- **`backend/`**: FastAPI, Pydantic v2, Motor (MongoDB), Argon2id password hashing, rotating JWT + refresh reuse detection, WebSockets, ReportLab PDF export.
- **`computer_vision/`**: Independent Python OpenCV + MediaPipe (Face Detection & FaceMesh 3D Head Pose / Gaze) + optional Ultralytics YOLO visible-device detector.
- **`datasets/`**: Curated offline seed dataset (`126` validated questions spanning all `21` GK/IQ subcategories, Easy/Medium/Hard tiers, and `7` question formats including inline SVG spatial tasks).
- **`docs/`**: Architecture, MongoDB schema, security/backup runbook, and honest proctoring scope notes.

## Quick Start (Local Development)

### One-Click Startup (Windows)
Double-click [`START_QUIZVERSE.bat`](START_QUIZVERSE.bat) in the project root to verify MongoDB/seeding, start both the Backend API (`:8000`) and Frontend UI (`:5173`), and open `http://localhost:5173` automatically. Double-click [`STOP_QUIZVERSE.bat`](STOP_QUIZVERSE.bat) to stop the background servers.

### Prerequisites
- Python 3.12+
- Node.js 20+
- MongoDB 8.x running on `127.0.0.1:27017`

### 1. Environment Configuration
```bash
cp .env.example .env
# Update JWT_SECRET_KEY, JWT_REFRESH_SECRET_KEY, CSRF_SECRET_KEY, and SEED_ADMIN_PASSWORD in .env
```

### 2. Backend & Computer Vision Setup
```powershell
python -m venv .venv --system-site-packages
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
$env:PYTHONPATH = "$PWD\backend;$PWD"
.venv\Scripts\python.exe scripts\seed_db.py
.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```
Optional standalone CV microservice (when `CV_SERVICE_MODE=service`):
```powershell
.venv\Scripts\python.exe -m uvicorn computer_vision.services.server:app --host 127.0.0.1 --port 8001
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 4. Docker Compose Deployment
```bash
cp .env.example .env
docker compose up --build
```

## Automated Testing

```powershell
# Computer Vision tests
.venv\Scripts\python.exe -m pytest computer_vision/tests -v

# Backend API, Exam Engine & Security tests
.venv\Scripts\python.exe -m pytest backend/tests -v

# Frontend Vitest + React Testing Library tests
cd frontend && npm test
```

## Documentation
- [Architecture Overview](docs/ARCHITECTURE.md)
- [MongoDB Database Schema & Indexes](docs/DATABASE_SCHEMA.md)
- [Security, Backup & Recovery Guide](docs/SECURITY_AND_BACKUP.md)
- [Proctoring Capabilities & Technical Limitations](docs/PROCTORING_LIMITATIONS.md)
