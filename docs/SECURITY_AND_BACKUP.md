# Security, Backup & Recovery Runbook

## Security Controls Implemented
- **Password Security**: Argon2id (`time_cost=3`, `memory_cost=65536`, `parallelism=2`) with automatic rehash detection.
- **Token Security**: Short-lived access JWTs (15 min) paired with SHA-256-hashed rotating refresh tokens (`family_id` reuse detection revokes compromised session families).
- **CSRF & Cookie Security**: Refresh cookies use `HttpOnly`, `SameSite`, and `Secure` (enforced in production) paired with HMAC-SHA256 `X-CSRF-Token` validation.
- **NoSQL & XSS Protections**: Recursive JSON/query scanning blocks `$` operators and dotted field paths; strings are sanitized while preserving mathematical comparison expressions.
- **Examination Security**: Answer keys and explanations never leave the backend during `in_progress` exams; submission uses atomic `find_one_and_update` locking.
- **Secret Hygiene**: Zero secrets hardcoded in application source. Production boot refuses weak/placeholder secrets (`APP_ENV=production`).

## Production Deployment Checklist
1. Generate unique 64-character CSPRNG secrets for `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, and `CSRF_SECRET_KEY`.
2. Set `APP_ENV=production`, `COOKIE_SECURE=true`, and configure TLS termination (HTTPS + WSS) at your reverse proxy.
3. Configure least-privilege MongoDB user credentials (`readWrite` scoped solely to the `quizverse` database) and bind MongoDB to private/VPC interfaces.
4. Set `EMAIL_TRANSPORT=smtp` with verified SMTP TLS credentials.

## Backup & Recovery Guidance
- **Automated Daily Snapshots**:
  ```bash
  mongodump --uri="$MONGODB_URI" --db=quizverse --archive="/backups/quizverse_$(date +%F).gz" --gzip
  ```
- **Verification Restore Test**:
  ```bash
  mongorestore --uri="$STAGING_MONGODB_URI" --archive="/backups/quizverse_YYYY-MM-DD.gz" --gzip --nsInclude="quizverse.*"
  ```
- Encrypt off-site backups at rest and verify index restoration (`scripts/seed_db.py` safely ensures all indexes exist idempotently).
