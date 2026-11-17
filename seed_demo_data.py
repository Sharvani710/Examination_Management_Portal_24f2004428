"""Seed realistic, repeatable demonstration data for the Examination Portal."""

from datetime import date, datetime, time, timedelta

from app import app, execute, get_db, init_db, query


COURSES = (
    ("52001", "CSE", "Computer Science and Engineering"),
    ("52002", "CSM", "Computer Science and Engineering (AI and ML)"),
    ("52003", "IT", "Information Technology"),
)

EXAMINATIONS = (
    {
        "name": "Python Programming Practical",
        "exam_type": "Practical",
        "duration": 30,
        "course": "52001",
        "rubrics": (
            ("Problem Understanding", 20),
            ("Code Implementation", 30),
            ("Output Accuracy", 30),
            ("Explanation", 20),
        ),
    },
    {
        "name": "Database Management System Viva",
        "exam_type": "Viva",
        "duration": 20,
        "course": "52002",
        "rubrics": (
            ("SQL Knowledge", 30),
            ("Database Concepts", 25),
            ("Query Understanding", 25),
            ("Communication", 20),
        ),
    },
    {
        "name": "Web Development Project Demonstration",
        "exam_type": "Project Demo",
        "duration": 30,
        "course": "52003",
        "rubrics": (
            ("Functionality", 30),
            ("Frontend Design", 20),
            ("Backend Implementation", 25),
            ("Project Explanation", 25),
        ),
    },
    {
        "name": "Data Structures and Algorithms Assessment",
        "exam_type": "Assessment",
        "duration": 45,
        "course": "52001",
        "rubrics": (
            ("Algorithm Selection", 25),
            ("Data Structure Usage", 25),
            ("Solution Correctness", 30),
            ("Complexity Analysis", 20),
        ),
    },
    {
        "name": "Flask Application Development Viva",
        "exam_type": "Viva",
        "duration": 20,
        "course": "52003",
        "rubrics": (
            ("Flask Fundamentals", 30),
            ("Routing and Templates", 25),
            ("Database Integration", 25),
            ("Communication", 20),
        ),
    },
)


def ensure_courses():
    """Return course IDs, creating only the configured missing courses."""
    course_ids = {}
    for code, name, description in COURSES:
        course = query("SELECT id FROM courses WHERE code=?", (code,), one=True)
        if not course:
            execute(
                "INSERT INTO courses(code,name,description,active) VALUES (?,?,?,1)",
                (code, name, description),
            )
            course = query("SELECT id FROM courses WHERE code=?", (code,), one=True)
        course_ids[code] = course["id"]
    return course_ids


def timeline_for(first_slot_date, last_slot_date):
    """Return a booking-open timeline that ends before the first slot."""
    slot_start = f"{first_slot_date.isoformat()}T09:00"
    slot_end = f"{last_slot_date.isoformat()}T17:00"
    booking_start = f"{date.today().isoformat()}T00:00"
    booking_end = f"{(first_slot_date - timedelta(days=1)).isoformat()}T23:59"
    return slot_start, slot_end, booking_start, booking_end


def ensure_exam(exam_data, course_id, first_slot_date, last_slot_date):
    exam = query(
        "SELECT id FROM examinations WHERE name=?",
        (exam_data["name"],),
        one=True,
    )
    if exam:
        return exam["id"]

    timeline = timeline_for(first_slot_date, last_slot_date)
    execute(
        """INSERT INTO examinations
           (course_id,name,exam_type,duration_minutes,max_marks,
            slot_start,slot_end,booking_start,booking_end,status)
           VALUES (?,?,?,?,?,?,?,?,?,'booking_open')""",
        (
            course_id,
            exam_data["name"],
            exam_data["exam_type"],
            exam_data["duration"],
            100,
            *timeline,
        ),
    )
    return query(
        "SELECT id FROM examinations WHERE name=?",
        (exam_data["name"],),
        one=True,
    )["id"]


def ensure_rubrics(exam_id, rubric_data):
    existing = {
        row["criterion"]
        for row in query(
            "SELECT criterion FROM rubrics WHERE examination_id=?",
            (exam_id,),
        )
    }
    weightage = {criterion: marks for criterion, marks in rubric_data}
    for criterion, marks in rubric_data:
        if criterion not in existing:
            execute(
                """INSERT INTO rubrics
                   (examination_id,criterion,max_marks,weightage,description)
                   VALUES (?,?,?,?,?)""",
                (exam_id, criterion, marks, weightage[criterion], ""),
            )

    total = query(
        "SELECT COALESCE(SUM(max_marks),0) AS total FROM rubrics WHERE examination_id=?",
        (exam_id,),
        one=True,
    )["total"]
    if total != 100:
        raise RuntimeError(f"Rubrics for examination {exam_id} total {total}, not 100.")


def seed():
    course_ids = ensure_courses()
    examiners = query(
        """SELECT id FROM users
           WHERE role='examiner' AND approved=1 AND active=1
           ORDER BY id"""
    )
    if len(examiners) < 2:
        raise RuntimeError("At least two approved active examiners are required.")

    base_date = date.today() + timedelta(days=14)
    created_exam_ids = []
    for index, exam_data in enumerate(EXAMINATIONS):
        first_slot_date = base_date + timedelta(days=index * 2)
        last_slot_date = first_slot_date + timedelta(days=1)
        exam_id = ensure_exam(
            exam_data,
            course_ids[exam_data["course"]],
            first_slot_date,
            last_slot_date,
        )
        created_exam_ids.append(exam_id)
        ensure_rubrics(exam_id, exam_data["rubrics"])

        for slot_index, slot_date in enumerate((first_slot_date, last_slot_date)):
            examiner_id = examiners[(index + slot_index) % len(examiners)]["id"]
            start = time(9 + (index % 3) * 2, 0) if slot_index == 0 else time(13, 0)
            end_datetime = datetime.combine(date.today(), start) + timedelta(
                minutes=exam_data["duration"]
            )
            end = end_datetime.time()
            execute(
                """INSERT OR IGNORE INTO examiner_examinations
                   (examination_id,examiner_id) VALUES (?,?)""",
                (exam_id, examiner_id),
            )
            execute(
                """INSERT OR IGNORE INTO slots
                   (examination_id,examiner_id,slot_date,start_time,end_time,capacity,status)
                   VALUES (?,?,?,?,?,?, 'available')""",
                (
                    exam_id,
                    examiner_id,
                    slot_date.isoformat(),
                    start.strftime("%H:%M"),
                    end.strftime("%H:%M"),
                    5,
                ),
            )

    return created_exam_ids


def verify(exam_ids):
    """Print a concise verification summary for the seeded records."""
    for exam_id in exam_ids:
        exam = query(
            """SELECT e.name,e.status,c.code,
                      (SELECT COUNT(*) FROM rubrics WHERE examination_id=e.id) AS rubric_count,
                      (SELECT COALESCE(SUM(max_marks),0) FROM rubrics
                       WHERE examination_id=e.id) AS rubric_total,
                      (SELECT COUNT(*) FROM slots WHERE examination_id=e.id) AS slot_count
               FROM examinations e
               JOIN courses c ON c.id=e.course_id
               WHERE e.id=?
               """,
            (exam_id,),
            one=True,
        )
        print(
            f"{exam['name']}: course={exam['code']}, status={exam['status']}, "
            f"rubrics={exam['rubric_count']} ({exam['rubric_total']}/100), "
            f"slots={exam['slot_count']}"
        )


if __name__ == "__main__":
    with app.app_context():
        init_db()
        database = get_db()
        database.execute("BEGIN")
        try:
            exam_ids = seed()
            database.execute("COMMIT")
            verify(exam_ids)
            print("Demo data is ready for student booking.")
        except Exception:
            database.execute("ROLLBACK")
            raise
