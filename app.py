from flask import Flask, render_template, request, redirect, url_for
import sqlite3
from pathlib import Path
app = Flask(__name__, template_folder='.')

DATABASE = Path(__file__).with_name("students.db")

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            group_id INTEGER,
            FOREIGN KEY (group_id) REFERENCES groups(id)
        )
    """)
    conn.commit()
    conn.close()

@app.route("/")
def index():
    conn = get_db_connection()
    students_count = conn.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]
    groups_count = conn.execute(
        "SELECT COUNT(*) FROM groups"
    ).fetchone()[0]
    lessons_count = conn.execute(
        "SELECT COUNT(*) FROM lessons"
    ).fetchone()[0] if conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='lessons'"
    ).fetchone() else 0
    lessons = []
    if lessons_count > 0:
        lessons = conn.execute("""
            SELECT subject, lesson_date, teacher
            FROM lessons
            ORDER BY lesson_date DESC, id DESC
            LIMIT 5
        """).fetchall()
    conn.close()
    return render_template(
        "index.html",
        students_count=students_count,
        groups_count=groups_count,
        lessons_count=lessons_count,
        lessons=lessons
    )

@app.route("/attendance", methods=["GET", "POST"])
def attendance_page():
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            lesson_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            UNIQUE(student_id, lesson_id),
            FOREIGN KEY (student_id) REFERENCES students(id),
            FOREIGN KEY (lesson_id) REFERENCES lessons(id)
        )
    """)
    if request.method == "POST":
        lesson_id = request.form.get("lesson_id", "").strip()
        if lesson_id.isdigit():
            students_list = conn.execute(
                "SELECT id FROM students"
            ).fetchall()
            for student in students_list:
                student_id = student["id"]
                status = request.form.get(
                    f"status_{student_id}", "Присутствовал"
                )
                if status not in ("Присутствовал", "Отсутствовал"):
                    status = "Присутствовал"
                conn.execute("""
                    INSERT INTO attendance (student_id, lesson_id, status)
                    VALUES (?, ?, ?)
                    ON CONFLICT(student_id, lesson_id)
                    DO UPDATE SET status = excluded.status
                """, (student_id, int(lesson_id), status))
            conn.commit()
        conn.close()
        return redirect(url_for("attendance_page", lesson_id=lesson_id))
    lessons_list = conn.execute("""
        SELECT id, subject, lesson_date
        FROM lessons
        ORDER BY lesson_date DESC
    """).fetchall()
    selected_lesson_id = request.args.get("lesson_id", "")
    students_list = []
    attendance_data = {}
    if selected_lesson_id.isdigit():
        students_list = conn.execute("""
            SELECT students.id, students.full_name, groups.name AS group_name
            FROM students
            LEFT JOIN groups ON students.group_id = groups.id
            ORDER BY students.full_name
        """).fetchall()
        records = conn.execute("""
            SELECT student_id, status
            FROM attendance
            WHERE lesson_id = ?
        """, (int(selected_lesson_id),)).fetchall()
        attendance_data = {
            record["student_id"]: record["status"]
            for record in records
        }
    conn.close()
    return render_template(
        "attendance.html",
        lessons=lessons_list,
        students=students_list,
        selected_lesson_id=selected_lesson_id,
        attendance=attendance_data
    )

@app.route("/students", methods=["GET", "POST"])
def students():
    conn = get_db_connection()
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        group_name = request.form.get("group_name", "").strip()
        if full_name:
            group_id = None
            if group_name:
                conn.execute(
                    "INSERT OR IGNORE INTO groups (name) VALUES (?)",
                    (group_name,)
                )
                group = conn.execute(
                    "SELECT id FROM groups WHERE name = ?",
                    (group_name,)
                ).fetchone()
                group_id = group["id"]
            conn.execute(
                "INSERT INTO students (full_name, group_id) VALUES (?, ?)",
                (full_name, group_id)
            )
            conn.commit()
        conn.close()
        return redirect(url_for("students"))
    students_list = conn.execute("""
        SELECT students.id, students.full_name, groups.name AS group_name
        FROM students
        LEFT JOIN groups ON students.group_id = groups.id
        ORDER BY students.full_name
    """).fetchall()
    conn.close()
    return render_template(
        "students.html",
        students=students_list
    )

@app.route("/students/delete/<int:student_id>", methods=["POST"])
def delete_student(student_id):
    conn = get_db_connection()
    conn.execute(
        "DELETE FROM students WHERE id = ?",
        (student_id,)
    )
    conn.commit()
    conn.close()
    return redirect(url_for("students"))

@app.route("/lessons", methods=["GET", "POST"])
def lessons():
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            lesson_date TEXT NOT NULL,
            teacher TEXT
        )
    """)
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        lesson_date = request.form.get("lesson_date", "").strip()
        teacher = request.form.get("teacher", "").strip()
        if subject and lesson_date:
            conn.execute(
                "INSERT INTO lessons (subject, lesson_date, teacher) VALUES (?, ?, ?)",
                (subject, lesson_date, teacher)
            )
            conn.commit()
        conn.close()
        return redirect(url_for("lessons"))
    lessons_list = conn.execute("""
        SELECT * FROM lessons
        ORDER BY lesson_date DESC, id DESC
    """).fetchall()
    conn.close()
    return render_template("lessons.html", lessons=lessons_list)

@app.route("/grades", methods=["GET", "POST"])
def grades_page():
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS grades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            lesson_id INTEGER NOT NULL,
            grade INTEGER NOT NULL CHECK (grade BETWEEN 2 AND 5),
            UNIQUE(student_id, lesson_id),
            FOREIGN KEY (student_id) REFERENCES students(id),
            FOREIGN KEY (lesson_id) REFERENCES lessons(id)
        )
    """)
    if request.method == "POST":
        lesson_id = request.form.get("lesson_id", "").strip()
        if lesson_id.isdigit():
            students_list = conn.execute(
                "SELECT id FROM students"
            ).fetchall()
            for student in students_list:
                student_id = student["id"]
                value = request.form.get(f"grade_{student_id}", "").strip()
                if value == "":
                    conn.execute(
                        "DELETE FROM grades WHERE student_id = ? AND lesson_id = ?",
                        (student_id, int(lesson_id))
                    )
                elif value in ("2", "3", "4", "5"):
                    conn.execute("""
                        INSERT INTO grades (student_id, lesson_id, grade)
                        VALUES (?, ?, ?)
                        ON CONFLICT(student_id, lesson_id)
                        DO UPDATE SET grade = excluded.grade
                    """, (student_id, int(lesson_id), int(value)))
            conn.commit()
        conn.close()
        return redirect(url_for("grades_page", lesson_id=lesson_id))
    lessons_list = conn.execute("""
        SELECT id, subject, lesson_date
        FROM lessons
        ORDER BY lesson_date DESC
    """).fetchall()
    selected_lesson_id = request.args.get("lesson_id", "")
    students_list = []
    grades_data = {}
    if selected_lesson_id.isdigit():
        students_list = conn.execute("""
            SELECT students.id, students.full_name,
                   groups.name AS group_name
            FROM students
            LEFT JOIN groups ON students.group_id = groups.id
            ORDER BY students.full_name
        """).fetchall()
        records = conn.execute("""
            SELECT student_id, grade
            FROM grades
            WHERE lesson_id = ?
        """, (int(selected_lesson_id),)).fetchall()
        grades_data = {
            record["student_id"]: record["grade"]
            for record in records
        }
    conn.close()
    return render_template(
        "grades.html",
        lessons=lessons_list,
        students=students_list,
        selected_lesson_id=selected_lesson_id,
        grades=grades_data
    )

@app.route("/reports")
def reports_page():
    conn = get_db_connection()
    # Создаём таблицы, если их ещё нет
    conn.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            lesson_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            UNIQUE(student_id, lesson_id),
            FOREIGN KEY (student_id) REFERENCES students(id),
            FOREIGN KEY (lesson_id) REFERENCES lessons(id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS grades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            lesson_id INTEGER NOT NULL,
            grade INTEGER NOT NULL CHECK (grade BETWEEN 2 AND 5),
            UNIQUE(student_id, lesson_id),
            FOREIGN KEY (student_id) REFERENCES students(id),
            FOREIGN KEY (lesson_id) REFERENCES lessons(id)
        )
    """)
    total_students = conn.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]
    total_lessons = conn.execute("""
        SELECT COUNT(*) FROM sqlite_master
        WHERE type = 'table' AND name = 'lessons'
    """).fetchone()[0]
    if total_lessons:
        total_lessons = conn.execute(
            "SELECT COUNT(*) FROM lessons"
        ).fetchone()[0]
    else:
        total_lessons = 0
    total_attendance = conn.execute(
        "SELECT COUNT(*) FROM attendance"
    ).fetchone()[0]
    total_grades = conn.execute(
        "SELECT COUNT(*) FROM grades"
    ).fetchone()[0]
    report = conn.execute("""
    SELECT
        s.id,
        s.full_name,
        g.name AS group_name,
        COALESCE(a.present_count, 0) AS present_count,
        COALESCE(a.absent_count, 0) AS absent_count,
        gr.average_grade
    FROM students s
    LEFT JOIN groups g ON s.group_id = g.id
    LEFT JOIN (
        SELECT
            student_id,
            SUM(CASE
                WHEN status = 'Присутствовал' THEN 1
                ELSE 0
            END) AS present_count,
            SUM(CASE
                WHEN status = 'Отсутствовал' THEN 1
                ELSE 0
            END) AS absent_count
        FROM attendance
        GROUP BY student_id
    ) a ON s.id = a.student_id
    LEFT JOIN (
        SELECT
            student_id,
            AVG(grade) AS average_grade
        FROM grades
        GROUP BY student_id
    ) gr ON s.id = gr.student_id
    ORDER BY s.full_name
""").fetchall()
    conn.close()
    return render_template(
        "reports.html",
        total_students=total_students,
        total_lessons=total_lessons,
        total_attendance=total_attendance,
        total_grades=total_grades,
        report=report
    )

init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
