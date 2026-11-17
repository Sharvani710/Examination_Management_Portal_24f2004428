import os
import sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE = BASE_DIR / "instance" / "emp.sqlite3"
DATABASE = Path(os.environ.get("EMP_DATABASE", DEFAULT_DATABASE)).expanduser().resolve()
SCHEMA_FILE = BASE_DIR / "schema.sql"

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("EMP_SECRET_KEY", "change-this-development-key"),
    DATABASE=str(DATABASE),
)


def get_db():
    if "db" not in g:
        Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(app.config["DATABASE"], isolation_level=None)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
        migrate_evaluations(g.db)
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, params=(), one=False):
    cur = get_db().execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, params=()):
    return get_db().execute(sql, params)


def init_db():
    db = get_db()
    db.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    migrate_evaluations(db)


def migrate_evaluations(db):
    """Upgrade the original one-evaluation-per-booking table safely."""
    columns = {row["name"] for row in db.execute("PRAGMA table_info(evaluations)").fetchall()}
    if "rubric_id" in columns:
        return
    db.execute("ALTER TABLE evaluations RENAME TO evaluations_legacy")
    db.execute(
        """CREATE TABLE evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
            examiner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
            rubric_id INTEGER REFERENCES rubrics(id) ON DELETE RESTRICT,
            marks REAL NOT NULL CHECK (marks >= 0),
            remarks TEXT NOT NULL DEFAULT '',
            submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (booking_id, rubric_id)
        )"""
    )
    db.execute(
        """INSERT INTO evaluations
           (id, booking_id, examiner_id, marks, remarks, submitted_at)
           SELECT id, booking_id, examiner_id, marks, remarks, submitted_at
           FROM evaluations_legacy"""
    )
    db.execute("DROP TABLE evaluations_legacy")


def setup_admin(email, password, name="System Administrator"):
    init_db()
    existing = query("SELECT id FROM users WHERE role = 'admin' LIMIT 1", one=True)
    if existing:
        return False
    execute(
        "INSERT INTO users(role,name,email,password_hash,approved,active) VALUES ('admin',?,?,?,?,?)",
        (name, email, generate_password_hash(password), 1, 1),
    )
    return True


@app.cli.command("init-db")
def init_db_command():
    init_db()
    print(f"Database initialized at {app.config['DATABASE']}")


@app.cli.command("setup-admin")
def setup_admin_command():
    import getpass

    email = input("Admin email: ").strip().lower()
    password = getpass.getpass("Admin password: ")
    if not email or not password:
        raise SystemExit("Email and password are required.")
    if setup_admin(email, password):
        print("Admin account created.")
    else:
        print("An admin account already exists.")


@app.context_processor
def inject_user():
    current = query("SELECT * FROM users WHERE id = ?", (session["user_id"],), one=True) if session.get("user_id") else None
    return {"current_user": current, "now": datetime.now().strftime("%Y-%m-%dT%H:%M")}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login"))
            user = query("SELECT * FROM users WHERE id = ? AND active = 1", (session["user_id"],), one=True)
            if not user or user["role"] not in roles:
                abort(403)
            if user["role"] == "examiner" and not user["approved"]:
                session.clear()
                flash("Your examiner account is awaiting Admin approval.", "warning")
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped

    return decorator


def validate_dates(form):
    names = ("slot_start", "slot_end", "booking_start", "booking_end")
    values = {name: form.get(name, "").strip() for name in names}
    if any(not value for value in values.values()):
        raise ValueError("All timeline fields are required.")
    if values["slot_start"] > values["slot_end"] or values["booking_start"] > values["booking_end"]:
        raise ValueError("Timeline end dates must not be before start dates.")
    return values


def update_slot_status(slot_id):
    slot = query("SELECT capacity, status FROM slots WHERE id = ?", (slot_id,), one=True)
    if not slot or slot["status"] == "cancelled":
        return
    booked = query("SELECT COUNT(*) AS count FROM bookings WHERE slot_id = ? AND status = 'booked'", (slot_id,), one=True)["count"]
    execute("UPDATE slots SET status = ? WHERE id = ?", ("full" if booked >= slot["capacity"] else "available", slot_id))


@app.route("/")
def home():
    if session.get("user_id"):
        return redirect(url_for(f"{query('SELECT role FROM users WHERE id = ?', (session['user_id'],), one=True)['role']}_dashboard"))
    return render_template("home.html")


@app.route("/register/<role>", methods=("GET", "POST"))
def register(role):
    if role not in ("student", "examiner"):
        abort(404)
    if request.method == "POST":
        name, email, password = request.form.get("name", "").strip(), request.form.get("email", "").strip().lower(), request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Name, email, and a password of at least 8 characters are required.", "danger")
        else:
            try:
                execute(
                    "INSERT INTO users(role,name,email,password_hash,phone,department,approved) VALUES (?,?,?,?,?,?,?)",
                    (role, name, email, generate_password_hash(password), request.form.get("phone", "").strip(), request.form.get("department", "").strip(), 0 if role == "examiner" else 1),
                )
                flash("Registration successful. Examiners must wait for Admin approval.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("An account with that email already exists.", "danger")
    return render_template("auth/register.html", role=role)


@app.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        user = query("SELECT * FROM users WHERE email = ?", (request.form.get("email", "").strip().lower(),), one=True)
        if not user or not user["active"] or not check_password_hash(user["password_hash"], request.form.get("password", "")):
            flash("Invalid credentials or inactive account.", "danger")
        elif user["role"] == "examiner" and not user["approved"]:
            flash("Your examiner registration is awaiting Admin approval.", "warning")
        else:
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for(f"{user['role']}_dashboard"))
    return render_template("auth/login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


@app.route("/admin")
@role_required("admin")
def admin_dashboard():
    stats = {}
    for table in ("courses", "examinations", "slots", "bookings"):
        stats[table] = query(f"SELECT COUNT(*) AS count FROM {table}", one=True)["count"]
    stats["examiners"] = query("SELECT COUNT(*) AS count FROM users WHERE role='examiner'", one=True)["count"]
    stats["students"] = query("SELECT COUNT(*) AS count FROM users WHERE role='student'", one=True)["count"]
    return render_template("admin/dashboard.html", stats=stats)


@app.route("/admin/courses", methods=("GET", "POST"))
@role_required("admin")
def admin_courses():
    if request.method == "POST":
        course_id = request.form.get("id")
        values = (request.form.get("code", "").strip().upper(), request.form.get("name", "").strip(), request.form.get("description", "").strip())
        if not values[0] or not values[1]:
            flash("Course code and name are required.", "danger")
        else:
            try:
                if course_id:
                    execute("UPDATE courses SET code=?, name=?, description=? WHERE id=?", (*values, course_id))
                else:
                    execute("INSERT INTO courses(code,name,description) VALUES (?,?,?)", values)
                flash("Course saved.", "success")
            except sqlite3.IntegrityError:
                flash("Course code must be unique.", "danger")
    return render_template("admin/courses.html", courses=query("SELECT * FROM courses ORDER BY code"))


@app.post("/admin/courses/<int:course_id>/delete")
@role_required("admin")
def delete_course(course_id):
    execute("DELETE FROM courses WHERE id=?", (course_id,))
    flash("Course removed.", "success")
    return redirect(url_for("admin_courses"))


@app.route("/admin/examinations", methods=("GET", "POST"))
@role_required("admin")
def admin_examinations():
    courses = query("SELECT * FROM courses WHERE active=1 ORDER BY code")
    edit_exam = query("SELECT * FROM examinations WHERE id=?", (request.args.get("edit"),), one=True) if request.args.get("edit") else None
    if request.method == "POST":
        try:
            timeline = validate_dates(request.form)
            values = (
                request.form.get("course_id"), request.form.get("name", "").strip(), request.form.get("exam_type", "").strip(),
                int(request.form.get("duration_minutes", 0)), int(request.form.get("max_marks", 0)), *timeline.values(),
            )
            if not values[1] or values[3] <= 0 or values[4] <= 0:
                raise ValueError("Name, duration, and maximum marks are required.")
            exam_id = request.form.get("id")
            if exam_id:
                execute("UPDATE examinations SET course_id=?,name=?,exam_type=?,duration_minutes=?,max_marks=?,slot_start=?,slot_end=?,booking_start=?,booking_end=? WHERE id=?", (*values, exam_id))
            else:
                execute("INSERT INTO examinations(course_id,name,exam_type,duration_minutes,max_marks,slot_start,slot_end,booking_start,booking_end,status) VALUES (?,?,?,?,?,?,?,?,?,'draft')", values)
            flash("Examination saved.", "success")
        except (ValueError, sqlite3.IntegrityError) as error:
            flash(str(error), "danger")
    exams = query("SELECT e.*, c.code AS course_code FROM examinations e JOIN courses c ON c.id=e.course_id ORDER BY e.slot_start")
    return render_template("admin/examinations.html", examinations=exams, courses=courses, edit_exam=edit_exam)


@app.post("/admin/examinations/<int:exam_id>/status")
@role_required("admin")
def examination_status(exam_id):
    status = request.form.get("status")
    if status not in ("draft", "slot_creation", "booking_open", "closed", "completed"):
        abort(400)
    execute("UPDATE examinations SET status=? WHERE id=?", (status, exam_id))
    flash("Examination timeline status updated.", "success")
    return redirect(url_for("admin_examinations"))


@app.post("/admin/examinations/<int:exam_id>/publication")
@role_required("admin")
def examination_publication(exam_id):
    examination = query("SELECT id, status FROM examinations WHERE id=?", (exam_id,), one=True)
    if not examination:
        abort(404)
    published = 1 if request.form.get("published") == "1" else 0
    execute("UPDATE examinations SET results_published=? WHERE id=?", (published, exam_id))
    flash("Result publication status updated.", "success")
    return redirect(url_for("admin_examinations"))


@app.post("/admin/examinations/<int:exam_id>/delete")
@role_required("admin")
def delete_examination(exam_id):
    execute("DELETE FROM examinations WHERE id=?", (exam_id,))
    flash("Examination removed.", "success")
    return redirect(url_for("admin_examinations"))


@app.route("/admin/examinations/<int:exam_id>/assign", methods=("GET", "POST"))
@role_required("admin")
def assign_examiner(exam_id):
    exam = query("SELECT * FROM examinations WHERE id=?", (exam_id,), one=True)
    if not exam:
        abort(404)
    if request.method == "POST":
        examiner_id = request.form.get("examiner_id")
        examiner = query("SELECT id FROM users WHERE id=? AND role='examiner' AND approved=1 AND active=1", (examiner_id,), one=True)
        if not examiner:
            flash("Only approved active examiners can be assigned.", "danger")
        else:
            execute("INSERT OR IGNORE INTO examiner_examinations(examination_id,examiner_id) VALUES (?,?)", (exam_id, examiner_id))
            flash("Examiner assigned.", "success")
    examiners = query("SELECT u.* FROM users u JOIN examiner_examinations x ON x.examiner_id=u.id WHERE x.examination_id=?", (exam_id,))
    available = query("SELECT * FROM users WHERE role='examiner' AND approved=1 AND active=1 AND id NOT IN (SELECT examiner_id FROM examiner_examinations WHERE examination_id=?) ORDER BY name", (exam_id,))
    return render_template("admin/assign.html", examination=exam, examiners=examiners, available=available)


@app.route("/admin/rubrics/<int:exam_id>", methods=("GET", "POST"))
@role_required("admin")
def admin_rubrics(exam_id):
    exam = query("SELECT * FROM examinations WHERE id=?", (exam_id,), one=True)
    if not exam:
        abort(404)
    if request.method == "POST":
        try:
            rubric_id = request.form.get("id")
            values = (request.form["criterion"].strip(), int(request.form["max_marks"]), float(request.form.get("weightage", 0)), request.form.get("description", "").strip())
            if not values[0] or values[1] <= 0 or values[2] < 0:
                raise ValueError
            if rubric_id:
                execute("UPDATE rubrics SET criterion=?,max_marks=?,weightage=?,description=? WHERE id=? AND examination_id=?", (*values, rubric_id, exam_id))
            else:
                execute("INSERT INTO rubrics(examination_id,criterion,max_marks,weightage,description) VALUES (?,?,?,?,?)", (exam_id, *values))
            flash("Rubric criterion added.", "success")
        except (KeyError, ValueError, sqlite3.IntegrityError):
            flash("Enter valid rubric values.", "danger")
    return render_template("admin/rubrics.html", examination=exam, rubrics=query("SELECT * FROM rubrics WHERE examination_id=? ORDER BY id", (exam_id,)))


@app.post("/admin/rubrics/<int:rubric_id>/delete")
@role_required("admin")
def delete_rubric(rubric_id):
    exam = query("SELECT examination_id FROM rubrics WHERE id=?", (rubric_id,), one=True)
    if not exam:
        abort(404)
    execute("DELETE FROM rubrics WHERE id=?", (rubric_id,))
    return redirect(url_for("admin_rubrics", exam_id=exam["examination_id"]))


@app.route("/admin/users")
@role_required("admin")
def admin_users():
    term = request.args.get("q", "").strip()
    like = f"%{term}%"
    users = query("SELECT * FROM users WHERE role != 'admin' AND (name LIKE ? OR email LIKE ? OR id LIKE ?) ORDER BY role,name", (like, like, like))
    return render_template("admin/users.html", users=users, term=term)


@app.post("/admin/users/<int:user_id>/toggle")
@role_required("admin")
def toggle_user(user_id):
    execute("UPDATE users SET approved=CASE approved WHEN 1 THEN 0 ELSE 1 END, active=CASE approved WHEN 1 THEN 0 ELSE 1 END WHERE id=? AND role='examiner'", (user_id,))
    flash("Examiner account status updated.", "success")
    return redirect(url_for("admin_users"))


@app.route("/admin/slots")
@role_required("admin")
def admin_slots():
    slots = query("SELECT s.*, e.name AS exam_name, u.name AS examiner, (SELECT COUNT(*) FROM bookings b WHERE b.slot_id=s.id AND b.status='booked') AS booked FROM slots s JOIN examinations e ON e.id=s.examination_id JOIN users u ON u.id=s.examiner_id ORDER BY s.slot_date,s.start_time")
    return render_template("admin/slots.html", slots=slots)


@app.route("/admin/bookings")
@role_required("admin")
def admin_bookings():
    term = request.args.get("q", "").strip()
    like = f"%{term}%"
    bookings = query("SELECT b.*, st.name AS student, e.name AS exam_name, s.slot_date,s.start_time,s.end_time,u.name AS examiner FROM bookings b JOIN users st ON st.id=b.student_id JOIN slots s ON s.id=b.slot_id JOIN examinations e ON e.id=s.examination_id JOIN users u ON u.id=s.examiner_id WHERE st.name LIKE ? OR st.email LIKE ? OR e.name LIKE ? OR CAST(b.id AS TEXT) LIKE ? ORDER BY s.slot_date,s.start_time", (like, like, like, like))
    exams = query("SELECT * FROM examinations ORDER BY name")
    slots = query("SELECT s.*, e.name AS exam_name FROM slots s JOIN examinations e ON e.id=s.examination_id WHERE s.status IN ('available','full') ORDER BY s.slot_date,s.start_time")
    examiners = query("SELECT id,name FROM users WHERE role='examiner' AND approved=1 AND active=1 ORDER BY name")
    return render_template("admin/bookings.html", bookings=bookings, examinations=exams, slots=slots, examiners=examiners, term=term)


@app.post("/admin/bookings/<int:booking_id>/reschedule")
@role_required("admin")
def reschedule_booking(booking_id):
    slot_id = request.form.get("slot_id")
    booking = query("SELECT * FROM bookings WHERE id=? AND status='booked'", (booking_id,), one=True)
    target = query("SELECT * FROM slots WHERE id=?", (slot_id,), one=True)
    if not booking or not target:
        abort(404)
    original_exam = query("SELECT examination_id FROM slots WHERE id=?", (booking["slot_id"],), one=True)
    if target["examination_id"] != original_exam["examination_id"]:
        flash("A booking can only be moved within the same examination.", "danger")
    elif target["status"] not in ("available", "full"):
        flash("The target slot is not available.", "danger")
    elif query("SELECT COUNT(*) AS count FROM bookings WHERE slot_id=? AND status='booked'", (slot_id,), one=True)["count"] >= target["capacity"]:
        flash("The target slot is full.", "danger")
    elif query("SELECT 1 FROM bookings b JOIN slots s ON s.id=b.slot_id WHERE b.student_id=? AND s.examination_id=? AND b.status='booked' AND b.id!=?", (booking["student_id"], target["examination_id"], booking_id), one=True):
        flash("The student already has another booking for this examination.", "danger")
    else:
        execute("UPDATE bookings SET slot_id=? WHERE id=?", (slot_id, booking_id))
        update_slot_status(booking["slot_id"])
        update_slot_status(slot_id)
        flash("Booking rescheduled.", "success")
    return redirect(url_for("admin_bookings"))


@app.post("/admin/bookings/<int:booking_id>/reassign")
@role_required("admin")
def reassign_booking(booking_id):
    examiner_id = request.form.get("examiner_id")
    booking = query("SELECT b.id, s.examination_id FROM bookings b JOIN slots s ON s.id=b.slot_id WHERE b.id=?", (booking_id,), one=True)
    examiner = query(
        """SELECT u.id FROM users u
           JOIN examiner_examinations x ON x.examiner_id=u.id
           WHERE u.id=? AND x.examination_id=? AND u.role='examiner'
             AND u.approved=1 AND u.active=1""",
        (examiner_id, booking["examination_id"] if booking else None),
        one=True,
    )
    if not booking or not examiner:
        flash("The examiner is not approved or is not assigned to this examination.", "danger")
    else:
        execute("UPDATE slots SET examiner_id=? WHERE id=(SELECT slot_id FROM bookings WHERE id=?)", (examiner_id, booking_id))
        flash("Examiner assignment changed.", "success")
    return redirect(url_for("admin_bookings"))


@app.route("/examiner")
@role_required("examiner")
def examiner_dashboard():
    examiner_id = session["user_id"]
    assigned = query("SELECT e.*, c.code FROM examinations e JOIN courses c ON c.id=e.course_id JOIN examiner_examinations x ON x.examination_id=e.id WHERE x.examiner_id=?", (examiner_id,))
    slots = query("SELECT s.*, e.name AS exam_name, (SELECT COUNT(*) FROM bookings b WHERE b.slot_id=s.id AND b.status='booked') booked FROM slots s JOIN examinations e ON e.id=s.examination_id WHERE s.examiner_id=? ORDER BY s.slot_date", (examiner_id,))
    pending = query("SELECT COUNT(*) AS count FROM bookings b JOIN slots s ON s.id=b.slot_id WHERE s.examiner_id=? AND b.status='booked'", (examiner_id,), one=True)["count"]
    return render_template("examiner/dashboard.html", assigned=assigned, slots=slots, pending=pending)


@app.route("/examiner/slots", methods=("GET", "POST"))
@role_required("examiner")
def examiner_slots():
    examiner_id = session["user_id"]
    assigned = query("SELECT e.* FROM examinations e JOIN examiner_examinations x ON x.examination_id=e.id WHERE x.examiner_id=?", (examiner_id,))
    if request.method == "POST":
        exam = query(
            """SELECT e.* FROM examinations e
               JOIN examiner_examinations x ON x.examination_id=e.id
               WHERE e.id=? AND x.examiner_id=? AND e.slot_start<=? AND e.slot_end>=?""",
            (request.form.get("examination_id"), examiner_id, request.form.get("slot_date"), request.form.get("slot_date")),
            one=True,
        )
        if not exam or exam["status"] != "slot_creation":
            flash("Slots can only be created for assigned examinations during slot creation.", "danger")
        else:
            try:
                values = (request.form["slot_date"], request.form["start_time"], request.form["end_time"], int(request.form["capacity"]))
                slot_id = request.form.get("id")
                if values[1] >= values[2] or values[3] <= 0:
                    raise ValueError
                if slot_id:
                    existing = query("SELECT * FROM slots WHERE id=? AND examiner_id=?", (slot_id, examiner_id), one=True)
                    if not existing or existing["status"] != "available" or query("SELECT 1 FROM bookings WHERE slot_id=? AND status='booked'", (slot_id,), one=True):
                        raise ValueError
                    execute("UPDATE slots SET slot_date=?,start_time=?,end_time=?,capacity=? WHERE id=?", (*values, slot_id))
                    update_slot_status(slot_id)
                    flash("Slot updated.", "success")
                else:
                    execute("INSERT INTO slots(examination_id,examiner_id,slot_date,start_time,end_time,capacity) VALUES (?,?,?,?,?,?)", (exam["id"], examiner_id, *values))
                    flash("Slot created.", "success")
            except (ValueError, sqlite3.IntegrityError):
                flash("Enter a valid unique slot with no existing bookings.", "danger")
    slots = query("SELECT s.*, e.name AS exam_name FROM slots s JOIN examinations e ON e.id=s.examination_id WHERE s.examiner_id=? ORDER BY s.slot_date,s.start_time", (examiner_id,))
    return render_template("examiner/slots.html", assigned=assigned, slots=slots)


@app.route("/examiner/profile", methods=("GET", "POST"))
@role_required("examiner")
def examiner_profile():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Name is required.", "danger")
        else:
            execute("UPDATE users SET name=?,phone=?,department=? WHERE id=?", (name, request.form.get("phone", "").strip(), request.form.get("department", "").strip(), session["user_id"]))
            flash("Profile updated.", "success")
    return render_template("examiner/profile.html", user=query("SELECT * FROM users WHERE id=?", (session["user_id"],), one=True))


@app.post("/examiner/slots/<int:slot_id>/delete")
@role_required("examiner")
def examiner_delete_slot(slot_id):
    slot = query("SELECT s.*, e.status FROM slots s JOIN examinations e ON e.id=s.examination_id WHERE s.id=? AND s.examiner_id=?", (slot_id, session["user_id"]), one=True)
    if not slot:
        abort(404)
    if slot["status"] != "slot_creation" or query("SELECT 1 FROM bookings WHERE slot_id=? AND status='booked'", (slot_id,), one=True):
        flash("A slot can only be removed before booking starts and before it has bookings.", "danger")
    else:
        execute("DELETE FROM slots WHERE id=?", (slot_id,))
        flash("Slot removed.", "success")
    return redirect(url_for("examiner_slots"))


@app.route("/examiner/evaluations")
@role_required("examiner")
def examiner_evaluations():
    bookings = query(
        """SELECT b.id, st.name AS student, e.id AS examination_id, e.name AS exam_name,
                  e.max_marks, s.slot_date
           FROM bookings b
           JOIN users st ON st.id=b.student_id
           JOIN slots s ON s.id=b.slot_id
           JOIN examinations e ON e.id=s.examination_id
           WHERE s.examiner_id=? AND b.status='booked'
           ORDER BY s.slot_date""",
        (session["user_id"],),
    )
    rows = []
    for booking in bookings:
        rubrics = query(
            """SELECT r.*, ev.marks
               FROM rubrics r
               LEFT JOIN evaluations ev ON ev.rubric_id=r.id AND ev.booking_id=?
               WHERE r.examination_id=? ORDER BY r.id""",
            (booking["id"], booking["examination_id"]),
        )
        previous = query("SELECT remarks FROM evaluations WHERE booking_id=? ORDER BY submitted_at DESC LIMIT 1", (booking["id"],), one=True)
        rows.append({"booking": booking, "rubrics": rubrics, "remarks": previous["remarks"] if previous else ""})
    return render_template("examiner/evaluations.html", rows=rows)


@app.post("/examiner/evaluations/<int:booking_id>")
@role_required("examiner")
def save_evaluation(booking_id):
    booking = query(
        """SELECT b.id, e.id AS examination_id, e.max_marks
           FROM bookings b JOIN slots s ON s.id=b.slot_id
           JOIN examinations e ON e.id=s.examination_id
           WHERE b.id=? AND s.examiner_id=? AND b.status='booked'""",
        (booking_id, session["user_id"]),
        one=True,
    )
    if not booking:
        abort(404)
    try:
        rubrics = query("SELECT id, max_marks FROM rubrics WHERE examination_id=? ORDER BY id", (booking["examination_id"],))
        if not rubrics:
            raise ValueError("Add at least one rubric before evaluating students.")
        values = []
        total = 0
        for rubric in rubrics:
            marks = float(request.form.get(f"marks_{rubric['id']}", ""))
            if marks < 0 or marks > rubric["max_marks"]:
                raise ValueError("Marks must not exceed the rubric maximum.")
            values.append((booking_id, session["user_id"], rubric["id"], marks, request.form.get("remarks", "").strip()))
            total += marks
        if total > booking["max_marks"]:
            raise ValueError("The total marks must not exceed the examination maximum.")
        execute("DELETE FROM evaluations WHERE booking_id=?", (booking_id,))
        for values_row in values:
            execute("INSERT INTO evaluations(booking_id,examiner_id,rubric_id,marks,remarks) VALUES (?,?,?,?,?)", values_row)
        execute("UPDATE bookings SET status='completed' WHERE id=?", (booking_id,))
        flash("Evaluation submitted.", "success")
    except (ValueError, sqlite3.IntegrityError) as error:
        flash(str(error) or "Enter valid marks.", "danger")
    return redirect(url_for("examiner_evaluations"))


@app.route("/student")
@role_required("student")
def student_dashboard():
    student_id = session["user_id"]
    available = query("SELECT e.*, c.code FROM examinations e JOIN courses c ON c.id=e.course_id WHERE e.status='booking_open' AND e.booking_start<=? AND e.booking_end>=? ORDER BY e.booking_end", (datetime.now().strftime("%Y-%m-%dT%H:%M"), datetime.now().strftime("%Y-%m-%dT%H:%M")))
    bookings = query(
        """SELECT b.*, e.name AS exam_name, e.results_published, s.slot_date,
                  s.start_time, s.end_time, u.name AS examiner,
                  CASE WHEN e.results_published=1 THEN SUM(ev.marks) END AS marks,
                  CASE WHEN e.results_published=1 THEN MAX(ev.remarks) END AS remarks
           FROM bookings b
           JOIN slots s ON s.id=b.slot_id
           JOIN examinations e ON e.id=s.examination_id
           JOIN users u ON u.id=s.examiner_id
           LEFT JOIN evaluations ev ON ev.booking_id=b.id
           WHERE b.student_id=?
           GROUP BY b.id
           ORDER BY s.slot_date DESC""",
        (student_id,),
    )
    return render_template("student/dashboard.html", available=available, bookings=bookings)


@app.route("/student/examinations")
@role_required("student")
def student_examinations():
    term = request.args.get("q", "").strip()
    like = f"%{term}%"
    exams = query("SELECT e.*, c.code FROM examinations e JOIN courses c ON c.id=e.course_id WHERE e.status='booking_open' AND (e.name LIKE ? OR c.code LIKE ?) ORDER BY e.booking_end", (like, like))
    return render_template("student/examinations.html", examinations=exams, term=term)


@app.route("/student/examinations/<int:exam_id>")
@role_required("student")
def student_exam(exam_id):
    exam = query("SELECT e.*,c.code,c.name AS course_name FROM examinations e JOIN courses c ON c.id=e.course_id WHERE e.id=? AND e.status='booking_open'", (exam_id,), one=True)
    if not exam:
        abort(404)
    slots = query("SELECT s.*,u.name AS examiner,(SELECT COUNT(*) FROM bookings b WHERE b.slot_id=s.id AND b.status='booked') AS booked FROM slots s JOIN users u ON u.id=s.examiner_id WHERE s.examination_id=? AND s.status='available'", (exam_id,))
    return render_template("student/examination.html", examination=exam, slots=slots)


@app.post("/student/slots/<int:slot_id>/book")
@role_required("student")
def book_slot(slot_id):
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        slot = query("SELECT s.*,s.status AS slot_status,e.status AS exam_status,e.booking_start,e.booking_end FROM slots s JOIN examinations e ON e.id=s.examination_id WHERE s.id=?", (slot_id,), one=True)
        current = datetime.now().strftime("%Y-%m-%dT%H:%M")
        if not slot or slot["exam_status"] != "booking_open" or not (slot["booking_start"] <= current <= slot["booking_end"]):
            raise ValueError("Booking is not open for this slot.")
        if query("SELECT 1 FROM bookings b JOIN slots s ON s.id=b.slot_id WHERE b.student_id=? AND s.examination_id=? AND b.status='booked'", (session["user_id"], slot["examination_id"]), one=True):
            raise ValueError("You already have a booking for this examination.")
        if slot["slot_status"] != "available":
            raise ValueError("This slot is full.")
        if query("SELECT COUNT(*) AS count FROM bookings WHERE slot_id=? AND status='booked'", (slot_id,), one=True)["count"] >= slot["capacity"]:
            raise ValueError("This slot is full.")
        execute("INSERT INTO bookings(student_id,slot_id) VALUES (?,?)", (session["user_id"], slot_id))
        update_slot_status(slot_id)
        db.execute("COMMIT")
        flash("Slot booked successfully.", "success")
    except (ValueError, sqlite3.IntegrityError) as error:
        db.execute("ROLLBACK")
        flash(str(error) or "The slot could not be booked.", "danger")
    return redirect(url_for("student_exam", exam_id=query("SELECT examination_id FROM slots WHERE id=?", (slot_id,), one=True)["examination_id"]))


@app.post("/student/bookings/<int:booking_id>/cancel")
@role_required("student")
def cancel_booking(booking_id):
    booking = query("SELECT b.*,e.booking_end FROM bookings b JOIN slots s ON s.id=b.slot_id JOIN examinations e ON e.id=s.examination_id WHERE b.id=? AND b.student_id=? AND b.status='booked'", (booking_id, session["user_id"]), one=True)
    if not booking:
        abort(404)
    if datetime.now().strftime("%Y-%m-%dT%H:%M") > booking["booking_end"]:
        flash("Cancellation is closed after the booking deadline.", "danger")
    else:
        execute("UPDATE bookings SET status='cancelled' WHERE id=?", (booking_id,))
        update_slot_status(booking["slot_id"])
        flash("Booking cancelled.", "success")
    return redirect(url_for("student_dashboard"))


@app.route("/student/profile", methods=("GET", "POST"))
@role_required("student")
def student_profile():
    if request.method == "POST":
        execute("UPDATE users SET name=?,phone=?,department=? WHERE id=?", (request.form.get("name", "").strip(), request.form.get("phone", "").strip(), request.form.get("department", "").strip(), session["user_id"]))
        flash("Profile updated.", "success")
    return render_template("student/profile.html", user=query("SELECT * FROM users WHERE id=?", (session["user_id"],), one=True))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
