# Face Attendance System – Upgrade Summary

## Included changes

### Frontend
- Added date selection for attendance records and date-range CSV exports.
- Attendance table now shows entry time, exit time, session duration, and total duration for that student on the selected day.
- Updated live camera guidance to explain the five-frame identity confirmation requirement.
- Production frontend builds default to the supplied Vercel API URL; override it with `VITE_API_BASE_URL` for another API host.
- Added Vercel SPA rewrite configuration in `frontend/vercel.json`.

### Backend and attendance
- Removed the one-attendance-row-per-student-per-day database uniqueness rule.
- Added `last_seen` and persisted recognition confirmation state.
- A face must match the same registered student for five consecutive frames within the confirmation window before an attendance session is created.
- The session entry time is backdated to the first frame in that confirmed sequence.
- Repeated detections update the active session; a session closes at five minutes after the last detection. A later detection starts another session on the same day.
- Attendance APIs and CSV exports include session and daily duration totals.
- Dashboard attendance counts distinct students, not session rows.
- Face registration and recognition reject severely blurred, very dark, or overexposed crops.

### Security and deployment
- Login rotates the session while retaining the CSRF token needed by the existing frontend client.
- Login sessions are marked permanent with a configurable lifetime; secure cookie settings are configurable for cross-site HTTPS deployments.
- Production refuses the development-only secret key.
- PostgreSQL URLs are normalized for the psycopg 3 driver; the driver is included in requirements.
- Vercel's local file fallback uses `/tmp`, which is ephemeral. Production should use PostgreSQL and durable object storage for face samples and trained models.

## Existing SQLite database migration

1. Stop the backend and make a separate copy of the database.
2. Confirm `DATABASE_URL` points to the exact database you intend to migrate.
3. From `backend/`, run `python migrate_attendance_sessions.py`.
4. Run `python init_db.py` to create any new tables, including recognition confirmation state.

The migration script makes a timestamped backup and preserves existing attendance rows. It removes the old student/day unique constraint, adds `last_seen`, and backfills duration for old rows with entry and exit timestamps. The script supports SQLite only. For PostgreSQL, create and apply a Flask-Migrate/Alembic migration.

## Deployment environment variables

Backend:
- `SECRET_KEY`: long random secret; required in production.
- `DATABASE_URL`: persistent PostgreSQL URL recommended for production.
- `ADMIN_USERNAME` and `ADMIN_PASSWORD`: used only when creating the first admin account.
- `COOKIE_SECURE=true` and `SESSION_COOKIE_SAMESITE=None` when the frontend and API use different HTTPS origins.
- `CORS_ORIGINS`: comma-separated exact frontend origins.
- `WTF_CSRF_TRUSTED_ORIGINS`: comma-separated trusted origins if needed by the deployment.
- `RATELIMIT_STORAGE_URI`: use Redis for multi-instance deployments.

Frontend (Vercel project root `frontend`):
- Build command: `npm ci && npm run build`
- Output directory: `dist`
- `VITE_API_BASE_URL`: deployed Flask API base URL.

## Validation notes

- Python source passed `compileall` syntax validation.
- The SQLite migration was exercised against a temporary legacy database; the existing row was preserved and its duration backfilled.
- Full pytest and frontend production build could not be completed in this environment because Python packages were not installed and package installation was unavailable; run the documented test/build commands in your development environment before production deployment.
- LBPH remains a traditional appearance-based recognizer, not a calibrated biometric embedding model. Five-frame confirmation and image-quality checks reduce accidental matches but do not provide liveness/anti-spoof protection. Calibrate the distance threshold with consented samples and retain manual review/correction.
