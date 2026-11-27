# MongoDB Database Architecture & Indexing

QUIZVERSE organizes data across **15 dedicated collections** in MongoDB:

1. `users` — Credentials (`argon2id` hash), role (`user` | `admin`), verification & lockout metadata. Unique index: `email`.
2. `refresh_tokens` — Hashed refresh tokens bound to `family_id` for rotation & reuse revocation. Unique: `jti`, `token_hash`; TTL on `expires_at`.
3. `assessments` — Configurable exam templates, difficulty distributions, adaptive settings, and proctoring policies. Unique sparse index: `slug`.
4. `questions` — Multi-format questions with validation state (`verified` | `pending_review` | `rejected`) and seed flags. Unique: `content_hash`; compound: `(category, subcategory, difficulty, validation_status, is_active)`.
5. `examination_sessions` — Authoritative server start/expiry timestamps, selected question IDs, per-session option permutations, and adaptive pools. Unique: `session_token`; compound: `(user_id, status, started_at)`.
6. `examination_answers` — Autosaved per-question responses and time-spent counters. Unique compound: `(session_id, question_id)`.
7. `examination_results` — Finalized scorecards, topic/difficulty breakdowns, and integrity review status. Unique: `session_id`; compound: `(user_id, submitted_at)`.
8. `personality_responses` — In-progress Likert 1–5 item responses. Unique compound: `(session_id, item_id)`.
9. `personality_profiles` — Normalized 0–100 trait profiles, interpretations, and non-clinical disclaimers. Unique: `session_id`; compound: `(user_id, assessment_type, created_at)`.
10. `proctoring_sessions` — Live camera/face/head/gaze state, risk score, and review status. Unique: `exam_session_id`.
11. `proctoring_events` — Timestamped browser and CV telemetry events with 90-day TTL (`ttl_expires_at`).
12. `audit_logs` — Append-only administrative and security event log. Compound: `(actor_id, created_at)` & `(action, created_at)`.
13. `notifications` — In-app user notifications with 30-day TTL (`expires_at`).
14. `question_sources` — External question provider sync timestamps and statistics. Unique: `source_key`.
15. `system_settings` — Global risk weights, cooldown/decay parameters, custom difficulty tiers, and single-session toggles. Unique: `key`.

## Schema Validation & Transactions
- `$jsonSchema` validation rules are applied via `collMod` on `users`, `questions`, and `examination_sessions`.
- `run_in_transaction()` automatically uses ACID multi-document MongoDB transactions when connected to a replica set or `mongos`, and degrades cleanly on standalone development instances.
