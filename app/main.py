import csv
import io
import os
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
DB_PATH = DATA_DIR / "attendease.db"

DATA_DIR.mkdir(parents=True, exist_ok=True)
VALID_STATUSES = {"Present", "Absent", "Late"}


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                roll_no TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                semester TEXT NOT NULL DEFAULT 'BCA 5th Sem',
                subject TEXT NOT NULL DEFAULT 'Python & FastAPI'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                att_date TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('Present', 'Absent', 'Late')),
                UNIQUE(student_id, att_date),
                FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        if count == 0:
            demo_students = [
                ("24001201", "Aarav Sharma", "BCA 5th Sem", "Python & FastAPI"),
                ("24001202", "Diya Verma", "BCA 5th Sem", "Python & FastAPI"),
                ("24001203", "Kabir Singh", "BCA 5th Sem", "Python & FastAPI"),
                ("24001204", "Meera Nair", "BCA 5th Sem", "Python & FastAPI"),
                ("24001205", "Rohan Gupta", "BCA 5th Sem", "Python & FastAPI"),
                ("24001206", "Sanya Malik", "BCA 5th Sem", "Python & FastAPI"),
                ("24001207", "Vikram Yadav", "BCA 5th Sem", "Python & FastAPI"),
                ("24001208", "Ananya Joshi", "BCA 5th Sem", "Python & FastAPI"),
            ]
            conn.executemany(
                "INSERT INTO students (roll_no, name, semester, subject) VALUES (?, ?, ?, ?)",
                demo_students,
            )
            ids = [r["id"] for r in conn.execute("SELECT id FROM students ORDER BY id").fetchall()]
            today = date.today()
            sample_pattern = [
                ["Present", "Present", "Present", "Present", "Present"],
                ["Present", "Present", "Late", "Present", "Present"],
                ["Present", "Absent", "Absent", "Present", "Absent"],   # low attendance demo
                ["Present", "Present", "Present", "Absent", "Present"],
                ["Absent", "Present", "Absent", "Absent", "Present"],   # low attendance demo
                ["Present", "Present", "Present", "Present", "Late"],
                ["Present", "Absent", "Present", "Present", "Present"],
                ["Present", "Present", "Present", "Present", "Present"],
            ]
            records = []
            for s_idx, sid in enumerate(ids):
                for d_offset in range(5):
                    d_str = (today - timedelta(days=4 - d_offset)).isoformat()
                    records.append((sid, d_str, sample_pattern[s_idx][d_offset]))
            conn.executemany(
                "INSERT INTO attendance (student_id, att_date, status) VALUES (?, ?, ?)",
                records,
            )
        conn.commit()


class StudentCreate(BaseModel):
    roll_no: str
    name: str
    semester: str = "BCA 5th Sem"
    subject: str = "Python & FastAPI"


class AttendanceEntry(BaseModel):
    student_id: int
    status: str


class BulkAttendance(BaseModel):
    date: str
    records: List[AttendanceEntry]


app = FastAPI(
    title="AttendEase API",
    description="Student Attendance Management System powered by FastAPI and SQLite",
    version="1.0.0",
)

init_db()
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def compute_report_rows(conn: sqlite3.Connection) -> List[dict]:
    students = conn.execute(
        "SELECT id, roll_no, name, semester, subject FROM students ORDER BY roll_no"
    ).fetchall()
    out = []
    for s in students:
        rows = conn.execute(
            "SELECT status FROM attendance WHERE student_id = ?", (s["id"],)
        ).fetchall()
        total = len(rows)
        present = sum(1 for r in rows if r["status"] == "Present")
        late = sum(1 for r in rows if r["status"] == "Late")
        absent = sum(1 for r in rows if r["status"] == "Absent")
        # Late counts as present for percentage calculation
        pct = round(((present + late) / total) * 100, 1) if total > 0 else 0.0
        out.append(
            {
                "id": s["id"],
                "roll_no": s["roll_no"],
                "name": s["name"],
                "semester": s["semester"],
                "subject": s["subject"],
                "total_classes": total,
                "present": present,
                "late": late,
                "absent": absent,
                "percentage": pct,
                "low_attendance": total > 0 and pct < 75.0,
            }
        )
    return out


@app.get("/", include_in_schema=False)
def serve_home():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
def health():
    return {"status": "ok", "app": "AttendEase", "version": "1.0.0"}


@app.get("/api/stats")
def get_stats(att_date: Optional[str] = Query(default=None, alias="date")):
    target_date = att_date or date.today().isoformat()
    with get_conn() as conn:
        total_students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        present_today = conn.execute(
            "SELECT COUNT(*) FROM attendance WHERE att_date = ? AND status IN ('Present', 'Late')",
            (target_date,),
        ).fetchone()[0]
        absent_today = conn.execute(
            "SELECT COUNT(*) FROM attendance WHERE att_date = ? AND status = 'Absent'",
            (target_date,),
        ).fetchone()[0]
        report = compute_report_rows(conn)
        defaulters = sum(1 for r in report if r["low_attendance"])
    return {
        "date": target_date,
        "total_students": total_students,
        "present_today": present_today,
        "absent_today": absent_today,
        "defaulters": defaulters,
    }


@app.get("/api/students")
def list_students():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, roll_no, name, semester, subject FROM students ORDER BY roll_no"
        ).fetchall()
    return [dict(r) for r in rows]


@app.post("/api/students", status_code=201)
def add_student(student: StudentCreate):
    roll = student.roll_no.strip()
    name = student.name.strip()
    sem = student.semester.strip() or "BCA 5th Sem"
    subj = student.subject.strip() or "Python & FastAPI"
    if not roll or not name:
        raise HTTPException(status_code=422, detail="Roll No and Name are required.")
    try:
        with get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO students (roll_no, name, semester, subject) VALUES (?, ?, ?, ?)",
                (roll, name, sem, subj),
            )
            conn.commit()
            row = conn.execute(
                "SELECT id, roll_no, name, semester, subject FROM students WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="Roll No already exists.")
    return dict(row)


@app.delete("/api/students/{student_id}")
def delete_student(student_id: int):
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Student not found.")
    return {"deleted": True, "id": student_id}


@app.get("/api/attendance")
def get_attendance_for_date(att_date: Optional[str] = Query(default=None, alias="date")):
    target_date = att_date or date.today().isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.id, s.roll_no, s.name, s.semester, s.subject,
                   COALESCE(a.status, '') AS status
            FROM students s
            LEFT JOIN attendance a
              ON a.student_id = s.id AND a.att_date = ?
            ORDER BY s.roll_no
            """,
            (target_date,),
        ).fetchall()
    return {"date": target_date, "records": [dict(r) for r in rows]}


@app.post("/api/attendance/bulk")
def save_bulk_attendance(payload: BulkAttendance):
    if not payload.date.strip():
        raise HTTPException(status_code=422, detail="Date is required.")
    for entry in payload.records:
        if entry.status not in VALID_STATUSES:
            raise HTTPException(
                status_code=422, detail=f"Invalid status: {entry.status}"
            )
    with get_conn() as conn:
        for entry in payload.records:
            conn.execute(
                """
                INSERT INTO attendance (student_id, att_date, status)
                VALUES (?, ?, ?)
                ON CONFLICT(student_id, att_date)
                DO UPDATE SET status = excluded.status
                """,
                (entry.student_id, payload.date.strip(), entry.status),
            )
        conn.commit()
    return {"saved": True, "date": payload.date.strip(), "count": len(payload.records)}


@app.get("/api/report")
def get_report():
    with get_conn() as conn:
        return compute_report_rows(conn)


@app.get("/api/report/csv")
def export_report_csv():
    with get_conn() as conn:
        rows = compute_report_rows(conn)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["Roll No", "Name", "Semester", "Subject", "Total Classes", "Present", "Late", "Absent", "Attendance %", "Status"]
    )
    for r in rows:
        flag = "Below 75% (Low)" if r["low_attendance"] else "OK"
        writer.writerow([
            r["roll_no"], r["name"], r["semester"], r["subject"],
            r["total_classes"], r["present"], r["late"], r["absent"],
            f"{r['percentage']}%", flag,
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="attendance_report.csv"'},
    )
