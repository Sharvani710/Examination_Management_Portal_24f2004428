# EMP Requirement Checklist

The checklist below is derived from the official **Examination Management Portal** statement and
the **MAD-1 Project and Viva Instructions (T32026)** supplied for this project.

| Requirement | Implementation | Automated test |
|---|---|---|
| Flask, Jinja2, HTML/CSS/Bootstrap, SQLite; no JavaScript core flows | `app.py`, `templates/`, `static/css/style.css`, `schema.sql` | `tests/test_portal.py::test_home_and_login` |
| Programmatic database creation and pre-existing Admin | `app.py:init_db`, `setup_admin` CLI command | `tests/test_portal.py::test_admin_setup_and_login` |
| Admin/examiner/student authentication and registration | `app.py` auth routes and password hashing | `tests/test_portal.py::test_registration_and_approval` |
| Role-based authorization and approval-gated examiner access | `app.py::role_required` | `tests/test_portal.py::test_access_control` |
| Admin statistics, courses, examinations and rubrics | admin routes/templates | `tests/test_portal.py::test_admin_crud` |
| Examiner approval/deactivation and search | admin routes | `tests/test_portal.py::test_registration_and_approval` |
| Timelines, slot creation/booking controls | examination fields and admin controls | `tests/test_portal.py::test_booking_window` |
| Examiner profile/slot CRUD and booked-student rubric evaluation | examiner routes and `templates/examiner/` | `tests/test_portal.py::test_examiner_ownership_and_evaluation`, `test_examiner_profile_and_slot_update` |
| Student search, booking, duplicate prevention, capacity, cancellation/history/results | student routes and transactional SQL | `tests/test_portal.py::test_booking_capacity_duplicate_and_cancel` |
| Admin rescheduling/reassignment and historical data | admin booking routes and `templates/admin/bookings.html` | `tests/test_portal.py::test_admin_can_reschedule_and_reassign_booking` |
| Result publication and student-only published results | publication route and student dashboard query | `tests/test_portal.py::test_results_are_hidden_until_admin_publishes_them` |
| SQLite foreign keys, constraints, transactions and backend validation | `schema.sql`, `app.py` database helpers | booking and authorization tests |
| Responsive accessible Bootstrap UI, flash messages and empty states | `templates/`, `static/css/style.css` | manual local demo |
| Report, AI declaration, setup, demo accounts and viva support | `README.md`, `REPORT_OUTLINE.md` | documentation review |
| Project must be understandable and runnable in a local viva | small Flask modules, comments only where useful, PowerShell setup | `pytest -q` |

The second official document also requires a report of no more than five pages, an AI/LLM
declaration, a 5–10 minute video, and a single zip whose root contains the project folder.
Those submission requirements are documented in `README.md` and `REPORT_OUTLINE.md`.
