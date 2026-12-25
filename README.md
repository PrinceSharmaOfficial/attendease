# AttendEase — Student Attendance Management System

A clean, full-stack **Student Attendance Manager** built with **FastAPI**, **SQLite**, and responsive **HTML/CSS/JS**.

## Features
- **One-click daily attendance marking** (`Present`, `Absent`, `Late`) with **Mark All Present** shortcut
- **Automatic attendance percentage calculation** & **< 75% Low Attendance** alert badge
- **Manage Students** (add new students, delete students)
- **Live dashboard counters** (`Total Students`, `Present Today`, `Absent Today`, `Below 75%`)
- **CSV Report Export** (`/api/report/csv`)
- **Dark / Light theme** toggle saved in `localStorage`
- Auto-generated Swagger API docs at `/docs`

## Run Locally
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open `http://127.0.0.1:8000` (API docs at `http://127.0.0.1:8000/docs`).

## API Endpoints
| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Health check |
| `GET` | `/api/stats?date=YYYY-MM-DD` | Dashboard counters |
| `GET` | `/api/students` | List all students |
| `POST` | `/api/students` | Add a new student |
| `DELETE` | `/api/students/{id}` | Delete a student |
| `GET` | `/api/attendance?date=YYYY-MM-DD` | Attendance sheet for a date |
| `POST` | `/api/attendance/bulk` | Save/update attendance for a date |
| `GET` | `/api/report` | Overall attendance % report |
| `GET` | `/api/report/csv` | Download attendance report CSV |

## Deploy on Render (Free Tier)
1. Fork this repo on GitHub.
2. Go to [Render](https://render.com) → **New +** → **Web Service** → Connect your fork.
3. Choose **Docker** runtime and **Free** plan.
4. Click **Deploy Web Service**.
