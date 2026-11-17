# EMP Milestone Tracker

This tracker records the implementation state. GitHub commits are intentionally
not created by this project pass; the project owner will create the milestone
commits after final review.

## Milestone 0: GitHub Repository Setup

- **Status:** Complete
- **Implemented:** Existing repository and project history preserved.
- **Files involved:** `.gitignore`, project source tree
- **Testing status:** Repository history inspected.
- **Missing requirements:** None identified for local development.
- **Commit message:** `Milestone-0 EMP-MAD-1`
- **Commit hash:** Managed by project owner.

## Core Milestone 1: Database Models and Schema Setup

- **Status:** Complete
- **Implemented:** Users, courses, examinations, rubrics, examiner assignments,
  slots, bookings, evaluations, foreign keys, constraints, and safe evaluation
  table migration.
- **Files involved:** `schema.sql`, `app.py`
- **Testing status:** Schema initialization and migration verified; automated tests pass.
- **Missing requirements:** None currently identified.
- **Commit message:** `MAD1-Core-01-Database-Models-and-Schema`
- **Commit hash:** Managed by project owner.

## Core Milestone 2: Authentication and Role-Based Access

- **Status:** Complete
- **Implemented:** Student/examiner registration, admin setup, hashed passwords,
  login/logout, role restrictions, and examiner approval.
- **Files involved:** `app.py`, `templates/auth/`, `tests/test_portal.py`
- **Testing status:** Automated authentication and access-control tests pass.
- **Missing requirements:** None currently identified.
- **Commit message:** `MAD1-Core-02-Authentication-and-Role-Based-Access`
- **Commit hash:** Managed by project owner.

## Core Milestone 3: Admin Dashboard and Examination Management

- **Status:** Complete
- **Implemented:** Dashboard statistics, course CRUD, examination CRUD/status
  management, rubric CRUD, examiner approval/assignment, and result publication.
- **Files involved:** `app.py`, `templates/admin/`, `tests/test_portal.py`
- **Testing status:** Admin CRUD, publication, and access tests pass.
- **Missing requirements:** None currently identified for the mandatory core scope.
- **Commit message:** `MAD1-Core-03-Admin-Dashboard-and-Examination-Management`
- **Commit hash:** Managed by project owner.

## Core Milestone 4: Examiner Dashboard and Examination Slot Management

- **Status:** Complete
- **Implemented:** Assigned examination view, pending evaluation count, profile
  editing, slot creation/update/deletion, ownership checks, and evaluation forms.
- **Files involved:** `app.py`, `templates/examiner/`, `tests/test_portal.py`
- **Testing status:** Examiner ownership, evaluation, profile, and slot tests pass.
- **Missing requirements:** None currently identified for the mandatory core scope.
- **Commit message:** `MAD1-Core-04-Examiner-Dashboard-and-Slot-Management`
- **Commit hash:** Managed by project owner.

## Core Milestone 5: Student Dashboard and Examination Slot Booking System

- **Status:** Complete
- **Implemented:** Examination search, available slots, transactional booking,
  duplicate prevention, capacity enforcement, cancellation, and student-only records.
- **Files involved:** `app.py`, `templates/student/`, `tests/test_portal.py`
- **Testing status:** Booking-window, capacity, duplicate, cancellation, and access tests pass.
- **Missing requirements:** None currently identified for the mandatory core scope.
- **Commit message:** `MAD1-Core-05-Student-Dashboard-and-Booking-System`
- **Commit hash:** Managed by project owner.

## Core Milestone 6: Booking History and Evaluation Tracking

- **Status:** Complete
- **Implemented:** Booking history, admin rescheduling/reassignment controls,
  rubric-linked marks and remarks, result publication, and published-result filtering.
- **Files involved:** `app.py`, `schema.sql`, `templates/admin/`, `templates/examiner/`,
  `templates/student/`, `tests/test_portal.py`
- **Testing status:** 12 automated tests pass, including publication and profile/slot update tests.
- **Missing requirements:** None currently identified for the mandatory core scope.
- **Commit message:** `MAD1-Core-06-Booking-History-and-Evaluation-Tracking`
- **Commit hash:** Managed by project owner.

