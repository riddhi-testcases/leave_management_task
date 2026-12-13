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
| --- | --- | --- |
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

Set `.env` values before starting the applications. Here `.env` file has not been committed.
`HTTPS_ENABLED=false` is only for local classroom use. HTTP is development-only; deploy behind HTTPS and set `HTTPS_ENABLED=true`.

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

To see cache behavior: load an Employee list twice and inspect `event=CACHE_HIT`/`event=CACHE_MISS` in `api_app\instance\logs\api.log`; make a leave mutation and verify the next list is a cache miss.

## Logging

Both applications use rotating log files and a 1 MB / 5-backup retention policy. Logs contain timestamp and level plus authentication, authorization, ownership, leave activity and cache events. Passwords, hashes, JWTs, cookies and secrets are not logged.

## Tests

Run all tests from `leave_management`:

```powershell
pytest -v
```

Tests use independent SQLite in-memory databases and Flask test clients. There is no dependency on the running development servers.

### Start both applications

Open two PowerShell terminals in VS Code. In the first:

```powershell
cd C:\Users\KIIT\Desktop\Assignment5\leave_management
python api_app\run.py
```

In the second:

```powershell
cd C:\Users\KIIT\Desktop\Assignment5\leave_management
python client_app\run.py
```

Open `http://127.0.0.1:5000` in the browser. Capture each terminal showing the API on port `5001` and Client on port `5000`.

### The database tables and relationship

Open `leave_management\leave.db` with DB Browser for SQLite. Select **Database Structure** and capture the `employee` and `leave_request` tables.

### To get a 403 ownership denial

The database setup creates one demo Employee. To create another, run this once from a third terminal (it adds a row, not a table):

```powershell
cd leave_management\api_app
@'
from app import create_app
from app.extensions import db
from app.models import Employee
app = create_app()
with app.app_context():
    if not Employee.query.filter_by(email="second@example.com").first():
        person = Employee(full_name="Second Demo Employee", email="second@example.com", role="Employee")
        person.set_password("Second@123456")
        db.session.add(person)
        db.session.commit()
        print("Second demo Employee created.")
    else:
        print("Second demo Employee already exists.")
'@ | python -
```

Sign into the Client as `second@example.com` / `Second@123456`. This 2nd employee cant edit the first employee's request.

### Admin filtering and decisions

Log out and sign in as the Admin you configured during database initialization. In the Admin dashboard, one can choose a status, Employee ID, and date range; capture the filtered results. Approve one Pending request with a comment and reject another; capture each changed status.

### Logout and protected-route denial

Select **Logout**, then manually navigate to `http://127.0.0.1:5000/employee/dashboard` and see the redirect to login. To show the API itself rejects missing authentication, run:

```powershell
curl.exe -i http://127.0.0.1:5001/api/leaves
```

The expected response is `401 Unauthorized`.

### Cache hits, invalidation and logs

Visit the Employee dashboard twice (or refresh request list twice). In a third terminal, read the API log:

Capture `event=CACHE_MISS` followed by `event=CACHE_HIT`. Create, edit, cancel, approve or reject a request, load the list again, and capture the new cache miss and updated information. The Client log is at `client_app\instance\logs\client.log`.

### Real test run

From a third PowerShell terminal at the project root:

```powershell
cd leave_management
python -m pytest -v
```
