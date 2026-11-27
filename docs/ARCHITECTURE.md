# QUIZVERSE Architecture Overview

## Layered Separation of Concerns

1. **Presentation Layer (`frontend/`)**
   - Stateless SPA communicating exclusively with `/api/v1/*` REST and WebSocket endpoints.
   - Zero answer keys, scoring algorithms, or canonical question banks are stored or shipped in frontend bundles.
   - `useBrowserProctor` and `useWebcamProctor` hooks stream consent-gated telemetry events without buffering raw video.

2. **API & Security Layer (`backend/app/api/`, `backend/app/middleware/`, `backend/app/security/`)**
   - `SecurityHeadersMiddleware` injects strict CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, and `Permissions-Policy`.
   - `RequestGuardMiddleware` validates request payload byte limits and scans JSON bodies and query parameters for NoSQL operator injection (`$` / `.` keys).
   - `SlidingWindowRateLimiter` protects authentication and public routes against brute-force abuse.
   - `deps.py` enforces JWT access validation, active status verification, and `admin` vs `user` RBAC.

3. **Domain Services (`backend/app/services/`)**
   - `auth_service.py`: Argon2id hashing, email verification tokens, account lockout, refresh token rotation with family reuse revocation, and password reset.
   - `question_service.py`: Duplicate detection (`content_hash`), CSV/JSON bulk validation, and hybrid acquisition (`OpenTDBProvider`, `CuratedDatasetProvider`, optional `AIExtensionProvider` forcing `pending_review`).
   - `exam_service.py`: Server-authoritative countdowns, per-session question/option randomization, adaptive difficulty progression, atomic submission locking, and difficulty-weighted scoring.
   - `personality_service.py`: Non-clinical 5-point Likert inventory scoring across 8 behavioral domains with reverse scoring and `0–100` normalization.
   - `proctoring_service.py`: Configurable risk weighting, cooldown deduplication, time-based decay, WebSocket fanout, and admin review decisions.

4. **Computer Vision Service (`computer_vision/`)**
   - Can run embedded in-process (`CV_SERVICE_MODE=embedded`) or as a standalone FastAPI + WebSocket microservice (`CV_SERVICE_MODE=service`).
   - Ephemeral frame analysis via OpenCV (`CameraIntegrityDetector`), MediaPipe (`FaceDetector`, `HeadAndGazeEstimator` via `solvePnP` + iris landmarks), and optional Ultralytics YOLO (`ElectronicDeviceDetector`).
