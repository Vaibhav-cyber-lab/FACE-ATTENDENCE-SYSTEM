# Face Attendance System

A modular Flask + SQLite backend and React/Vite dashboard for student records, webcam face-sample collection, OpenCV LBPH model training, attendance, and CSV reports.

> **Important:** Face recognition is not infallible. LBPH is a traditional appearance-based recognizer and is sensitive to lighting, pose, camera quality, and demographic differences. Its output is a distance score, not a calibrated probability. Validate thresholds with your own users and camera before relying on automated attendance. Keep a manual correction process and obtain appropriate consent before collecting biometric data.

## Project layout

```text
face-attendance-system/
├── backend/
│   ├── app.py, config.py, extensions.py, models.py, init_db.py
│   ├── routes/       # auth, students, classes, faces, attendance, dashboard, reports
│   ├── services/     # audit, attendance, face engine
│   ├── utils/
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/          # React UI, API client, styling
│   └── package.json
├── .gitignore
└── README.md
```

## Windows setup (PowerShell)

### 1. Backend

```powershell
cd path\to\face-attendance-system\backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Set a long random `SECRET_KEY`, a strong `ADMIN_PASSWORD` (at least 10 characters), and the intended `DATABASE_URL` in `backend/.env`. Do not share `.env` or commit it to source control. Then initialize and start:

```powershell
python init_db.py
python app.py
```

Backend: `http://127.0.0.1:5000/api/health`

### 2. Frontend (open a second PowerShell window)

```powershell
cd path\to\face-attendance-system\frontend
npm install
npm run dev
```

Frontend: `http://127.0.0.1:5173`

Sign in with the administrator credentials set in `backend/.env`.

## First-use workflow

1. Add classes if you need class assignment (the `/api/classes` API supports create/list).
2. Register students in the Students page.
3. Open **Add face** for each student and capture a range of clear samples. The configured target is 20 samples per student; a face is marked ready after that target is reached.
4. Train the recognition model from the camera page or dashboard.
5. Start the camera in Live Attendance. The frontend captures frames locally and posts still images for recognition. Five consecutive time-bounded matches of the same student are required before check-in. Each student can have multiple sessions per day; sessions close after five minutes without detection.
6. Review Attendance and export CSV from Reports.

## CSRF and sessions

The API uses Flask session cookies and Flask-WTF CSRF protection. The frontend first obtains `/api/auth/csrf`, includes its token in the `X-CSRFToken` header for every state-changing request, and sends cookies using `credentials: include`. Do not disable CSRF globally to work around missing-token errors.

## Multi-session attendance migration

The upgraded schema removes the one-record-per-student-per-day restriction and adds `last_seen` so a student can have multiple entry/exit sessions on the same date. Before running against an existing SQLite database, stop the backend and back up the database. Confirm `DATABASE_URL` points to the intended database, then run:

```powershell
python migrate_attendance_sessions.py
python init_db.py
```

The migration creates a timestamped backup beside the database and preserves existing attendance rows. Do not run it against production until you have a separate verified backup. For PostgreSQL, use Flask-Migrate/Alembic migrations rather than this SQLite script.

## Production deployment

- Build the React app from `frontend/` with `npm ci && npm run build`; deploy the `frontend/dist` directory to Vercel. Set `VITE_API_BASE_URL` to the HTTPS URL of the Flask API. `frontend/vercel.json` provides SPA routing.
- Run Flask as a persistent Python web service (the supplied `render.yaml` is a starting point). Face model files, uploaded face samples, and SQLite files are local filesystem data; serverless instances may be ephemeral and may scale to multiple isolated instances. Use PostgreSQL for records and durable object storage for face samples/model artifacts before production use.
- Set a long random `SECRET_KEY`, `COOKIE_SECURE=true`, `SESSION_COOKIE_SAMESITE=None` when frontend and API are on different HTTPS domains, and `CORS_ORIGINS` to the exact frontend origin(s). Use Redis for rate-limit storage in a multi-instance deployment.
- Do not store secrets in GitHub or frontend environment variables. The frontend may contain only the public API base URL.

## Existing database warning

The default local configuration uses SQLite under `backend/instance/attendance.db`. On Vercel without an external database, the fallback is under `/tmp` and is ephemeral; it must not be used as the permanent production database. This package does not include or overwrite your previous `attendance.db`. Back up your old database before attempting any migration or data import. `db.create_all()` creates missing tables; it does not automatically alter old table schemas. Import existing records only after comparing the old and new schemas.

## Optional API smoke test from PowerShell

Run the backend first. In a second PowerShell window, use the same host for frontend and API (the default frontend address is `http://127.0.0.1:5173`). Replace the password with the value from your local `.env`:

```powershell
$base = "http://127.0.0.1:5000"
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$csrf = Invoke-RestMethod -Uri "$base/api/auth/csrf" -WebSession $session
$headers = @{ "X-CSRFToken" = $csrf.csrfToken }

Invoke-RestMethod -Uri "$base/api/auth/login" -Method POST -WebSession $session `
  -Headers $headers -ContentType "application/json" `
  -Body '{"username":"admin","password":"YOUR_LOCAL_ADMIN_PASSWORD"}'

Invoke-RestMethod -Uri "$base/api/students" -WebSession $session
```

For student creation, send JSON with the same `$session` and `$headers` to `POST /api/students`. Do not paste your password, session cookie, or CSRF token into chat.

## Tests

```powershell
cd backend
pytest -q
```

The test suite covers health, login/session, student creation, and duplicate student-ID rejection. It does not verify a specific webcam, biometric accuracy, or your deployment environment.

## API highlights

- `GET /api/auth/csrf`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
- `GET/POST /api/students`, `GET/PUT/DELETE /api/students/<id>`
- `POST /api/faces/students/<id>/samples`, `POST /api/faces/train`, `GET /api/faces/model-status`, `POST /api/faces/recognize`
- `GET /api/attendance`, `GET /api/attendance/today`, `POST /api/attendance/manual`, `POST /api/attendance/close-stale`, `GET /api/attendance/student/<id>`
- `GET /api/dashboard/stats`, `GET /api/reports/daily`, `GET /api/reports/export`

## Notes and limitations

- Camera access is handled by the browser via `getUserMedia`; localhost is considered a secure context by modern browsers. Grant camera permission when prompted.
- Training currently runs synchronously in the request. For a large campus, move it to a managed background-job queue and persist training progress.
- The supplied UI uses today's attendance to calculate an operational absent count. It does not create explicit `Absent` rows for all students.
- The UI collects one valid face per sample request. Capture repeated samples with varied, consented poses and lighting.
- Configure HTTPS, `COOKIE_SECURE=true`, a production WSGI server, backups, retention policies, role management, and institution-specific privacy controls before production use.
