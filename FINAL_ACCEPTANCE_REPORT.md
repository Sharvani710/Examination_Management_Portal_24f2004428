# Final Acceptance Report

## Scope and verdict

The existing Examination Management Portal was tested against the mandatory
MAD-I requirements. No Git commits or pushes were performed.

**Functional verdict:** PASS for the mandatory backend workflows tested below.

**Overall acceptance verdict:** PASS with manual verification still required for
visual responsiveness and a complete click-through demonstration using local
accounts. These items cannot be fully certified by automated route tests alone.

## Test evidence

- Complete automated suite: **12 passed**.
- Python compilation: **PASS**.
- Flask route loading: **PASS**.
- Flask smoke test: **HTTP 200**.
- Fresh SQLite initialization and existing-database migration: **PASS**.
- Template `url_for` endpoint validation: **PASS**; no missing endpoint references.
- Browser smoke checks:
  - Home page rendered: **PASS**.
  - Login page rendered with registration links: **PASS**.
- No Git commit or push performed.

## Requirement acceptance

### Application and database

- **PASS** — Flask, Jinja2, HTML, CSS, Bootstrap, and SQLite are used.
- **PASS** — Database is created programmatically.
- **PASS** — Admin account can be created through `setup-admin`.
- **PASS** — Passwords are stored as Werkzeug hashes.
- **PASS** — Required tables exist: users, courses, examinations, rubrics,
  examiner assignments, slots, bookings, and evaluations.
- **PASS** — Foreign keys and SQLite constraints are enabled.
- **PASS** — Existing evaluation data is migrated safely when the rubric column
  is introduced.

### Admin functionality

- **PASS** — Dashboard statistics.
- **PASS** — Course creation, editing, and deletion.
- **PASS** — Examination creation, editing, deletion, and status transitions.
- **PASS** — Rubric creation, editing, and deletion.
- **PASS** — Examiner approval, deactivation, search, and assignment.
- **PASS** — Timeline management.
- **PASS** — Slot viewing.
- **PASS** — Booking viewing and booking-ID search.
- **PASS** — Booking rescheduling within the same examination.
- **PASS** — Examiner reassignment with assignment/approval validation.
- **PASS** — Result publication and unpublication.
- **PASS** — Historical booking records remain stored.

### Examiner functionality

- **PASS** — Examiner registration.
- **PASS** — Approval-gated login.
- **PASS** — Profile editing.
- **PASS** — Assigned examination viewing.
- **PASS** — Dashboard statistics, including pending evaluations.
- **PASS** — Slot creation, editing, and deletion restrictions.
- **PASS** — Booked-student viewing.
- **PASS** — Rubric-based marks submission.
- **PASS** — Remarks submission.
- **PASS** — Marks cannot exceed rubric or examination maximums.

### Student functionality

- **PASS** — Student registration, login, logout, and profile editing.
- **PASS** — Examination search/filtering by name or course code.
- **PASS** — Available slot viewing.
- **PASS** — Booking.
- **PASS** — Cancellation before the booking deadline.
- **PASS** — Duplicate booking prevention.
- **PASS** — Slot capacity enforcement and full-slot status.
- **PASS** — Booking history.
- **PASS** — Published results and evaluation feedback.
- **PASS** — Student records are filtered by the logged-in student.

### Security and access restrictions

- **PASS** — Students cannot access Admin routes.
- **PASS** — Students cannot access Examiner routes.
- **PASS** — Unapproved examiners cannot access Examiner functionality.
- **PASS** — Examiner slot operations require ownership.
- **PASS** — Evaluation operations require ownership of the booked slot.
- **PASS** — Students cannot see unpublished results.
- **PASS** — Student booking and history queries are scoped to the logged-in user.

## Frontend acceptance

- **PASS** — All 19 HTML templates are present.
- **PASS** — All referenced `url_for` endpoint names exist in the Flask route map.
- **PASS** — Forms exist for registration, login, profile editing, course
  management, examinations, rubrics, examiner approval, slots, bookings,
  evaluations, and publication.
- **PASS** — Bootstrap grid, responsive table, form, card, and spacing classes
  are used throughout the role pages.
- **PASS** — Flash success/error messages and empty states are present.
- **NEEDS MANUAL VERIFICATION** — Full browser click-through of every action
  and visual responsive behavior at desktop, tablet, and mobile widths.
- **NEEDS MANUAL VERIFICATION** — Bootstrap CDN rendering in an offline viva
  environment.

## Documentation acceptance

- **PASS** — `README.md` documents setup, testing, workflows, limitations, and
  viva guidance.
- **PASS** — `REQUIREMENTS.md` maps requirements to implementation and tests.
- **PASS** — `MILESTONE_TRACKER.md` records all six core milestones and states
  that commits remain with the project owner.
- **PASS** — Documentation now reports the current 12-test suite.

## Files changed during final acceptance

- `app.py` — duplicate-booking validation message ordering.
- `tests/test_portal.py` — assertion for the duplicate-booking message.
- `README.md` — corrected local path and implementation documentation.
- `MILESTONE_TRACKER.md` — corrected test count.
- `FINAL_ACCEPTANCE_REPORT.md` — this report.

## Remaining bugs and limitations

No mandatory functional defect remains from the automated acceptance checks.

Known non-mandatory limitations:

- Bootstrap is loaded from a CDN.
- Email notifications, charts, downloadable scorecards, and APIs are not included.
- The application is intended for local academic demonstration rather than
  concurrent production hosting.

## Manual demonstration instructions

### Admin workflow

1. Start the application and create the first Admin with `setup-admin`.
2. Log in as Admin.
3. Create a course and examination.
4. Add examination rubric criteria.
5. Register an Examiner in another browser/session.
6. Approve and assign the Examiner.
7. Set status to `slot_creation`.
8. Review created slots and bookings from the Admin pages.
9. Set status to `booking_open`.
10. Reschedule a booking or reassign its examiner.
11. After evaluation, publish results.

### Examiner workflow

1. Register as an Examiner.
2. Wait for Admin approval.
3. Log in after approval.
4. Edit the Examiner profile.
5. Open assigned examinations and create slots during `slot_creation`.
6. Edit or delete an unbooked slot.
7. After a Student books a slot, open evaluations.
8. Enter marks for every rubric criterion and add remarks.
9. Submit the evaluation.

### Student workflow

1. Register as a Student and log in.
2. Search available examinations.
3. Open an examination and select an available slot.
4. Book the slot.
5. Verify duplicate booking and full-slot protections.
6. View the booking in the dashboard history.
7. Cancel before the booking deadline if needed.
8. After Examiner evaluation and Admin publication, verify marks and remarks.
9. Confirm that another Student cannot see the account's records.

## Source files

- [app.py](./app.py)
- [schema.sql](./schema.sql)
- [tests/test_portal.py](./tests/test_portal.py)
- [README.md](./README.md)
- [REQUIREMENTS.md](./REQUIREMENTS.md)
- [MILESTONE_TRACKER.md](./MILESTONE_TRACKER.md)
