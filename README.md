# Employee Leave Management System

A complete two-application Flask project for employee leave requests and administrator decisions.

## Technologies

- Python 3, Flask, Flask-SQLAlchemy, SQLAlchemy, SQLite
- Flask-JWT-Extended, Flask-Caching
- Flask-Session (filesystem server-side sessions), Flask-WTF CSRF protection
- Bootstrap 5, jQuery AJAX
- pytest

## Architecture

The browser communicates only with the Flask Client on port 5000. The Client communicates with the REST API on port 5001 and adds the JWT from the server-side session. JavaScript never receives or stores the JWT.

```text
Browser -> jQuery AJAX -> Client Flask (5000) -> Server-side HTTP -> REST API (5001) -> SQLite
```

## Folder structure

```text
leave_management/
  api_app/
    app/{routes,services,utils}/
    tests/
    run.py
  client_app/
    app/{templates,static}/
    tests/
    run.py
  pytest.ini
  README.md
```

## Database

There are exactly two business tables:

- `employee`: id, full_name, email unique, password_hash, role, is_active, created_at
- `leave_request`: id, employee_id foreign key, leave_type, start_date, end_date, reason, status, admin_comment, created_at

One Employee has many LeaveRequest rows. Passwords use Werkzeug PBKDF2 password hashes.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/login` | Login and return JWT plus minimum user data |
| GET | `/api/auth/me` | Current authenticated employee |
| GET | `/api/leaves` | Own requests for Employee, all requests for Admin |
| POST | `/api/leaves` | Employee creates request |
| GET | `/api/leaves/<id>` | Get authorized request |
| PATCH | `/api/leaves/<id>` | Update a Pending request owned by an Employee |
| DELETE | `/api/leaves/<id>` | Cancel a Pending request |
| PATCH | `/api/leaves/<id>/decision` | Admin approve/reject |

Admin filters use `status`, `employee_id`, `date_from`, and `date_to` query parameters. Dates use `YYYY-MM-DD`.

## Installation

From the project root:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r api_app\requirements.txt
pip install -r client_app\requirements.txt
Copy-Item .env.example .env
```

Set `.env` values before starting the applications. Never commit `.env`.
Keep `HTTPS_ENABLED=false` only for local classroom use. HTTP is development-only; deploy behind HTTPS and set `HTTPS_ENABLED=true`.

## Database initialization

Open PowerShell in `leave_management`:

```powershell
$env:ADMIN_EMAIL="admin@example.com"
$env:ADMIN_PASSWORD="choose-a-strong-temporary-password"
python api_app\init_db.py
```

The first run creates tables and, if supplied, the Admin account. The SQLite file is excluded from Git.
To create a reproducible demo Employee for the evaluation, also set `DEMO_EMPLOYEE_NAME`, `DEMO_EMPLOYEE_EMAIL`, and `DEMO_EMPLOYEE_PASSWORD` in `.env`, then run the initialization command again.

## Run

API terminal:

```powershell
cd leave_management\api_app
python run.py
```

Client terminal:

```powershell
cd leave_management\client_app
python run.py
```

Open `http://127.0.0.1:5000`. The API listens on `127.0.0.1:5001`.

## Security and sessions

The Client stores the JWT and user record in a Flask-Session filesystem session. The browser receives only an HttpOnly `session` cookie. The JWT is sent by the Client server to the API with `Authorization: Bearer`. CSRF protects Client state-changing routes. Cookies use SameSite=Lax and Secure is enabled when `HTTPS_ENABLED=true`.

The API uses JWT role claims and database ownership checks. Employees cannot change status or `admin_comment`, approve/reject, or access another Employee's request.

## Caching

API list responses use Flask-Caching with a 60-second TTL and keys containing role, Employee ID, status, employee filter, and date range. Admin and Employee cache keys are separate. Create, update, delete, approval, and rejection call cache clearing; cache hit/miss events are written to the API log.

To demonstrate cache behavior: load an Employee list twice and inspect `event=CACHE_HIT`/`event=CACHE_MISS` in `api_app\instance\logs\api.log`; make a leave mutation and verify the next list is a cache miss.

## Logging

Both applications use rotating log files and a 1 MB / 5-backup retention policy. Logs contain timestamp and level plus authentication, authorization, ownership, leave activity and cache events. Passwords, hashes, JWTs, cookies and secrets are not logged.

## Tests

Run all tests from `leave_management`:

```powershell
pytest -v
```

Tests use independent SQLite in-memory databases and Flask test clients. There is no dependency on the running development servers.

## Genuine demonstration checklist

Perform and capture these items after the applications are running:

1. Start API and Client independently.
2. Open SQLite and show `employee` and `leave_request`, including the foreign key relationship.
3. Log in as an Employee and create a leave request.
4. Update and cancel a Pending request with jQuery AJAX; confirm no full page reload.
5. Verify a crafted request cannot change status or admin comment.
6. Verify an Employee cannot open another Employee's request.
7. Log in as an Admin and filter, approve, and reject requests.
8. Logout, then confirm protected pages redirect to login.
9. Test missing, invalid and expired JWT calls against API endpoints.
10. Reload a leave list, demonstrate cache hit, then mutate and demonstrate cache invalidation.
11. Review API and Client log files for login, denied actions and business events.
12. Run `pytest -v` and record the genuine terminal output.

Do not use fabricated screenshots or test output.

## Creating demonstration evidence

Use your own screenshots or a short screen recording after starting both applications. Do not submit edited or fabricated evidence.

Capture:

1. API and Client terminal windows started on ports `5001` and `5000`.
2. The SQLite tables `employee` and `leave_request` and their relationship.
3. Employee login, leave creation, AJAX table refresh, edit, and cancel.
4. An ownership-denial attempt using another Employee's leave ID.
5. Admin login, status/employee/date filtering, approval, rejection, and updated status.
6. Logout followed by a protected-page redirect to `/login`.
7. Cache evidence: load a list twice, show a cache hit, mutate a leave, then show a fresh result.
8. Log entries for login, cache, created/updated/approved/rejected actions, and denied actions.
9. A terminal showing `python -m pytest -v` with the genuine final result.

To capture test evidence:

```powershell
cd C:\Users\KIIT\Desktop\Assignment5\leave_management
python -m pytest -v
```

Save the output as evidence only if it matches the result shown in the terminal.

## Git submission

Initialize and create meaningful commits during development:

```powershell
cd leave_management
git init
git add .
git commit -m "Build Flask leave management application"
git add .
git commit -m "Add API security tests and cache invalidation"
git add .
git commit -m "Complete client UI and documentation"
git status
git log -1 --format="%H"
git remote add origin <your-hosted-repository-url>
git branch -M main
git push -u origin main
```

Submit the hosted repository URL. The final commit ID is the `SHA-1` value printed by `git log`.
