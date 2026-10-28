import sqlite3
from datetime import datetime, timedelta

import pytest
from werkzeug.security import generate_password_hash

from app import app, init_db


@pytest.fixture()
def client(tmp_path):
    app.config.update(TESTING=True, SECRET_KEY="test-key", DATABASE=str(tmp_path / "test.sqlite3"))
    with app.app_context():
        init_db()
        db = sqlite3.connect(app.config["DATABASE"])
        db.execute("INSERT INTO users(role,name,email,password_hash) VALUES ('admin','Admin','admin@test.local',?)", (generate_password_hash("admin-pass"),))
        db.execute("INSERT INTO users(role,name,email,password_hash) VALUES ('student','Student','student@test.local',?)", (generate_password_hash("student-pass"),))
        db.execute("INSERT INTO users(role,name,email,password_hash,approved) VALUES ('examiner','Examiner','examiner@test.local',?,1)", (generate_password_hash("examiner-pass"),))
        db.execute("INSERT INTO courses(code,name) VALUES ('MAD1','Modern Application Development I')")
        now = datetime.now()
        start = (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        end = (now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        db.execute("INSERT INTO examinations(course_id,name,exam_type,duration_minutes,max_marks,slot_start,slot_end,booking_start,booking_end,status) VALUES (1,'Viva','Viva',30,40,?,?,?,?, 'booking_open')", (start, end, start, end))
        db.execute("INSERT INTO examiner_examinations(examination_id,examiner_id) VALUES (1,3)")
        db.execute("INSERT INTO slots(examination_id,examiner_id,slot_date,start_time,end_time,capacity) VALUES (1,3,?,?,?,1)", (now.strftime("%Y-%m-%d"), "10:00", "10:30"))
        db.commit()
        db.close()
    yield app.test_client()


def login(client, email, password):
    return client.post("/login", data={"email": email, "password": password}, follow_redirects=True)


def test_home_and_login(client):
    assert b"Examination Management Portal" in client.get("/").data
    response = login(client, "student@test.local", "student-pass")
    assert response.status_code == 200
    assert b"Student dashboard" in response.data


def test_student_registration_persists_to_configured_database(client):
    response = client.post(
        "/register/student",
        data={
            "name": "Registered Student",
            "email": "registered@test.local",
            "password": "student-pass",
            "phone": "0000000000",
            "department": "Testing",
        },
    )
    assert response.status_code == 302
    with sqlite3.connect(client.application.config["DATABASE"]) as db:
        row = db.execute(
            "SELECT role, name, email, approved, active FROM users WHERE email=?",
            ("registered@test.local",),
        ).fetchone()
    assert row == ("student", "Registered Student", "registered@test.local", 1, 1)


def test_admin_setup_and_login(client):
    assert client.get("/admin").status_code == 302
    assert b"Admin dashboard" in login(client, "admin@test.local", "admin-pass").data


def test_access_control(client):
    assert client.get("/admin").status_code == 302
    login(client, "student@test.local", "student-pass")
    assert client.get("/admin").status_code == 403
    assert client.get("/examiner").status_code == 403


def test_registration_and_approval(client):
    response = client.post("/register/examiner", data={"name": "New Examiner", "email": "new@test.local", "password": "long-password"})
    assert response.status_code == 302
    assert b"awaiting" in login(client, "new@test.local", "long-password").data
    login(client, "admin@test.local", "admin-pass")
    client.post("/admin/users/4/toggle")
    assert b"Examiner dashboard" in login(client, "new@test.local", "long-password").data


def test_admin_crud(client):
    login(client, "admin@test.local", "admin-pass")
    assert client.post("/admin/courses", data={"code": "PY1", "name": "Python", "description": "Basics"}).status_code == 200
    assert b"PY1" in client.get("/admin/courses").data
    assert client.post("/admin/rubrics/1", data={"criterion": "Clarity", "max_marks": "10", "weightage": "25"}).status_code == 200


def test_booking_capacity_duplicate_and_cancel(client):
    login(client, "student@test.local", "student-pass")
    assert client.post("/student/slots/1/book", follow_redirects=True).status_code == 200
    assert b"booking" in client.post("/student/slots/1/book", follow_redirects=True).data.lower()
    booking_id = client.application.config["DATABASE"]
    with sqlite3.connect(booking_id) as db:
        row = db.execute("SELECT id FROM bookings").fetchone()
    assert row
    assert client.post(f"/student/bookings/{row[0]}/cancel", follow_redirects=True).status_code == 200


def test_booking_window(client):
    with sqlite3.connect(client.application.config["DATABASE"]) as db:
        db.execute("UPDATE examinations SET booking_start='2099-01-01T00:00', booking_end='2099-01-02T00:00' WHERE id=1")
        db.commit()
    login(client, "student@test.local", "student-pass")
    assert b"Booking is not open" in client.post("/student/slots/1/book", follow_redirects=True).data


def test_examiner_ownership_and_evaluation(client):
    with sqlite3.connect(client.application.config["DATABASE"]) as db:
        db.execute("INSERT INTO bookings(student_id,slot_id) VALUES (2,1)")
        db.commit()
    login(client, "examiner@test.local", "examiner-pass")
    assert client.post("/examiner/evaluations/1", data={"marks": "10", "remarks": "Good"}, follow_redirects=True).status_code == 200
    login(client, "student@test.local", "student-pass")
    assert client.post("/examiner/evaluations/1", data={"marks": "10"}).status_code == 403
