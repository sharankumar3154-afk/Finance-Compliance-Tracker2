# Finance Compliance Tracker

A production-style, modern ERP-inspired web application for an Accounts Department
to track GST, TDS, Salary, PF, ESI, Income Tax, ROC filings, Vendor Payments, and
other statutory compliance deadlines.

Built with **Flask (Python)**, **SQLite**, and **vanilla HTML/CSS/JavaScript** —
no frontend framework required.

---

## 1. Installation Guide

### Requirements
- Python 3.9 or higher

### Steps

```bash
# 1. Go into the project folder
cd finance_compliance_tracker

# 2. (Recommended) create a virtual environment
python3 -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Initialize the database (creates tables + sample data)
python database/db_setup.py

# 5. Run the app
python app.py
```

The app will start at: **http://127.0.0.1:5000**

### Demo Login
| Field    | Value      |
|----------|------------|
| Username | `admin`    |
| Password | `admin123` |

To reset the database (wipe all data and reload sample records), delete
`database/compliance.db` and run `python database/db_setup.py` again.

---

## 2. Folder Structure

```
finance_compliance_tracker/
│
├── app.py                     # Main Flask application (all routes/logic)
├── requirements.txt            # Python dependencies
├── README.md                   # This file
│
├── database/
│   ├── db_setup.py             # Creates tables + inserts sample data
│   └── compliance.db           # SQLite database file (auto-generated)
│
├── templates/                  # Jinja2 HTML templates
│   ├── base.html               # Shared layout: sidebar + topbar
│   ├── login.html
│   ├── dashboard.html
│   ├── compliance.html
│   ├── calendar.html
│   ├── reports.html
│   ├── notifications.html
│   ├── settings.html
│   └── profile.html
│
└── static/
    ├── css/
    │   └── style.css           # All styling (ERP theme, responsive design)
    └── js/
        ├── main.js              # Sidebar toggle + modal helpers
        ├── compliance.js        # Add/Edit modal logic
        └── calendar.js          # Custom month calendar rendering
```

---

## 3. Database Schema

### `users`
| Column         | Type    | Notes                          |
|----------------|---------|---------------------------------|
| id             | INTEGER | Primary key                    |
| username       | TEXT    | Unique                          |
| password_hash  | TEXT    | Hashed with Werkzeug            |
| full_name      | TEXT    |                                  |
| role           | TEXT    | e.g. "Accounts Assistant"       |
| created_at     | TEXT    | Auto timestamp                  |

### `compliance_tasks`
| Column               | Type    | Notes                                              |
|----------------------|---------|-----------------------------------------------------|
| id                   | INTEGER | Primary key                                          |
| task_name            | TEXT    |                                                       |
| department           | TEXT    |                                                       |
| category             | TEXT    | GST, TDS, Salary, PF, ESI, etc.                      |
| description          | TEXT    |                                                       |
| frequency            | TEXT    | Daily / Weekly / Monthly / Quarterly / Half-Yearly / Yearly / One Time |
| due_date             | TEXT    | ISO format YYYY-MM-DD                                |
| completed_date       | TEXT    | NULL until marked completed                          |
| responsible_person   | TEXT    |                                                       |
| priority             | TEXT    | Low / Medium / High / Critical                       |
| status               | TEXT    | Pending / In Progress / Completed / Overdue          |
| remarks              | TEXT    |                                                       |
| created_at/updated_at| TEXT    | Auto timestamps                                      |
| created_by           | INTEGER | Foreign key -> users.id                              |

### `notification_reads`
Tracks read/unread state per user per task (foundation for a future
"mark notification as read" feature).

---

## 4. Feature Explanation

- **Authentication** — Session-based login with hashed passwords, show/hide
  password toggle, and "Remember Me" (extends the session cookie lifetime).
- **Dashboard** — 6 summary cards (Total, Pending, Completed, Overdue, Upcoming,
  Today) plus 3 Chart.js charts: status doughnut, department-wise bar chart,
  and a monthly completion trend line chart.
- **Compliance CRUD** — Add/Edit via modal forms, Delete with confirmation,
  Complete/Reopen toggle. Every list changes are recalculated live from the
  database — statuses that pass their due date are auto-flagged "Overdue"
  on every page load (`refresh_overdue_statuses()` in `app.py`).
- **Search & Filters** — Search box (name/department/category/person) plus
  dropdown filters for status, priority, frequency, category, department and
  month — all combined server-side as one SQL query.
- **Reminder System** — `compute_reminder()` calculates days remaining/overdue
  for every task and assigns a red/orange/green urgency color used for badges
  throughout the dashboard, compliance table, and notifications page.
- **Calendar** — A dependency-free custom month calendar (built in
  `calendar.js`) that color-codes each due date (green/yellow/red/blue) and
  opens a popup with task details when a day is clicked.
- **Reports** — Five report types (Pending, Completed, Overdue, Monthly,
  Department) each exportable to **Excel** (via `openpyxl`, with styled
  headers and auto-sized columns) and **PDF** (via `reportlab`, formatted as
  a clean landscape table).
- **Notifications** — A dedicated page plus a live-updating bell badge (via
  Flask's `context_processor`, so the unread count is available on every page
  without repeating the query).
- **Responsive Design** — Sidebar collapses behind a hamburger menu on tablet
  and mobile; stat cards and chart grids reflow at 1200px, 900px, and 600px
  breakpoints.

---

## 5. Future Enhancement Suggestions

1. **Role-based access control** — restrict Add/Edit/Delete to certain roles
   (e.g. only "Accounts Manager" can delete tasks).
2. **Recurring task auto-generation** — when a Monthly/Quarterly task is
   completed, automatically create the next occurrence.
3. **Email/SMS reminders** — integrate with an email service to send actual
   reminder emails 3 days before a due date.
4. **File attachments** — allow uploading proof-of-filing documents (e.g. GST
   acknowledgment PDF) against each compliance task.
5. **Multi-user audit trail** — log every edit/delete with who made the
   change and when (an `activity_log` table).
6. **Read/unread notifications** — fully wire up the existing
   `notification_reads` table so users can dismiss individual alerts.
7. **PostgreSQL migration path** — swap SQLite for PostgreSQL for
   multi-user, production-grade concurrent access.
