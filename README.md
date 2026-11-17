# Examination Management Portal (EMP)

A Flask and SQLite implementation of the IIT Madras BS Degree MAD-I Examination
Management Portal project. The application uses server-side Flask routes, Jinja2,
HTML forms, Bootstrap 5 and custom CSS. No JavaScript is used for core workflows.

## Requirements

- Python 3.10 or newer
- Windows PowerShell
- Internet access is useful for the Bootstrap stylesheet, but the application logic
  and database are local.

## Run locally

```powershell
cd E:\Examination_Management_Portal_24f2004428\Examination_Management_Portal_24f2004428
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:EMP_SECRET_KEY = "replace-with-a-long-random-local-value"
python -m flask --app app init-db
python -m flask --app app setup-admin
python -m flask --app app run --debug
```

Open `http://127.0.0.1:5000`. `setup-admin` prompts for the first Admin email and
password; no password is stored in source code. Passwords are stored as Werkzeug
hashes. The SQLite database is created at `instance\emp.sqlite3`. The application resolves
this to an absolute path based on the project folder, so starting Flask from a
different current directory still uses the same database. Set `EMP_DATABASE` only
when intentionally selecting another database file.

The Admin should create a course and examination, set the examination status to
`slot_creation`, approve an examiner, assign that examiner, and then ask the
examiner to create slots. Set status to `booking_open` before testing student
booking. This ordering mirrors the official business rules.

## Test

```powershell
python -m pytest -q
```

The test suite covers login and hashing behavior, access control, registration and
approval, Admin CRUD, booking windows, duplicate booking prevention, capacity,
cancellation, examiner ownership, and evaluation submission.

## Project layout

- `app.py` â€” application factory configuration, schema initialization, routes,
  authorization decorators, validation and transactions.
- `schema.sql` â€” programmatic SQLite schema with foreign keys and constraints.
- `templates\` â€” role-specific Jinja2 pages and accessible HTML forms.
- `static\css\style.css` â€” small custom visual layer on Bootstrap 5.
- `tests\test_portal.py` â€” automated functional tests.
- `REQUIREMENTS.md` â€” official requirement-to-file/test checklist.
- `MILESTONE_TRACKER.md` â€” implementation status for the six core milestones.
- `REPORT_OUTLINE.md` â€” five-page report outline including the AI/LLM declaration.

## Safe demo setup

There are no hardcoded demo passwords. Create the first Admin interactively with
`setup-admin`, register a student and examiner through the UI, approve the examiner,
and use non-personal local values for any demonstration records.

## Implemented mandatory workflows

The current implementation includes examiner profile editing and slot updates,
admin examination/course/rubric editing, admin booking rescheduling and examiner
reassignment, rubric-based evaluation, result publication controls, and
student-only visibility of published results. Run `python -m pytest -q` to
verify the automated workflow tests.

## Known limitations

- Email notifications, downloadable scorecards, charts, and API endpoints are
  optional features from the official statement and are not included.
- The database is intended for a local viva/demo, not concurrent production hosting.
- Bootstrap is referenced from its CDN; download and serve it locally if the viva
  environment has no network access.

## Submission and viva

Zip a single project folder, with no unrelated files at the zip root. The official
MAD-I instructions also require a report no longer than five pages, a 5 to 10 minute
video, and an honest AI/LLM declaration. See `REPORT_OUTLINE.md`. Be able to
explain password hashing, session authorization, SQLite transactions, the booking
invariants, and the examiner ownership query during the viva.

