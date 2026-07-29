"""
app.py
------
The main Flask application file for the Finance Compliance Tracker.

This file contains:
- App configuration and session setup
- Login / Logout routes
- Dashboard route (with statistics for cards + charts)
- Compliance CRUD routes (Add / Edit / Delete / Complete / Reopen)
- Calendar route
- Reports routes + Excel/PDF export
- Notifications route
- Settings & Profile routes

The database logic itself lives in database/db_setup.py to keep this file focused
on request handling (this is a common, clean pattern used in real Flask projects).
"""

from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_file, flash
from datetime import datetime, date
from functools import wraps
import io
import os

from database.db_setup import get_connection, initialize_database, DB_PATH
from werkzeug.security import check_password_hash

# openpyxl -> used to generate Excel (.xlsx) report files
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

# reportlab -> used to generate PDF report files
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm

app = Flask(__name__)
app.secret_key = "finance-compliance-tracker-secret-key-2026"  # Used to sign session cookies

# Fixed lists used across the app (dropdowns, filters, etc.)
CATEGORIES = ["GST", "TDS", "Salary", "PF", "ESI", "Professional Tax", "Income Tax",
              "Bank Stock Statement", "ROC Filing", "Vendor Payment", "Audit", "MSME", "Other"]
FREQUENCIES = ["Daily", "Weekly", "Monthly", "Quarterly", "Half-Yearly", "Yearly", "One Time"]
PRIORITIES = ["Low", "Medium", "High", "Critical"]
STATUSES = ["Pending", "In Progress", "Completed", "Overdue"]


# ---------------------------------------------------------------------------
# Helper: login_required decorator
# ---------------------------------------------------------------------------
def login_required(f):
    """
    A decorator that protects a route so it can only be accessed by a logged-in user.
    If 'user_id' is not in the session, the user is redirected to the login page.
    """
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


# ---------------------------------------------------------------------------
# Helper: compute reminder info (days remaining / overdue) for a task
# ---------------------------------------------------------------------------
def compute_reminder(due_date_str, status):
    """
    Given a due date (string 'YYYY-MM-DD') and the task status, returns a dict with:
    - days: number of days remaining (positive) or overdue (negative)
    - label: human readable text, e.g. "3 days left" or "5 days overdue"
    - urgency: 'red' | 'orange' | 'green' | 'done' -> used for badge colors
    """
    if status == "Completed":
        return {"days": None, "label": "Completed", "urgency": "done"}

    due = datetime.strptime(due_date_str, "%Y-%m-%d").date()
    today = date.today()
    delta = (due - today).days

    if delta < 0:
        return {"days": delta, "label": f"{abs(delta)} day(s) overdue", "urgency": "red"}
    elif delta <= 3:
        return {"days": delta, "label": f"{delta} day(s) left", "urgency": "red"}
    elif delta <= 7:
        return {"days": delta, "label": f"{delta} day(s) left", "urgency": "orange"}
    else:
        return {"days": delta, "label": f"{delta} day(s) left", "urgency": "green"}


def refresh_overdue_statuses(conn):
    """
    Auto-updates any task whose due date has passed and is still 'Pending' or
    'In Progress' to 'Overdue'. This runs once at the start of key requests so
    the status shown always reflects today's date, not just the date it was created.
    """
    today_str = date.today().isoformat()
    conn.execute("""
        UPDATE compliance_tasks
        SET status = 'Overdue'
        WHERE status IN ('Pending', 'In Progress') AND due_date < ?
    """, (today_str,))
    conn.commit()


def row_to_dict(row):
    """Converts a sqlite3.Row into a plain dictionary and attaches reminder info."""
    d = dict(row)
    d["reminder"] = compute_reminder(d["due_date"], d["status"])
    return d


# ---------------------------------------------------------------------------
# AUTH ROUTES
# ---------------------------------------------------------------------------
@app.route("/", methods=["GET"])
def index():
    """Root URL redirects to dashboard (if logged in) or login page."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        remember = request.form.get("remember_me")

        conn = get_connection()
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            # session.permanent controls how long the cookie lasts (Remember Me)
            session.permanent = True if remember else False
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid username or password.", "error")
            return render_template("login.html")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# DASHBOARD
# ---------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_connection()
    refresh_overdue_statuses(conn)

    today_str = date.today().isoformat()

    # ---- Card statistics ----
    total = conn.execute("SELECT COUNT(*) c FROM compliance_tasks").fetchone()["c"]
    pending = conn.execute("SELECT COUNT(*) c FROM compliance_tasks WHERE status='Pending'").fetchone()["c"]
    completed = conn.execute("SELECT COUNT(*) c FROM compliance_tasks WHERE status='Completed'").fetchone()["c"]
    overdue = conn.execute("SELECT COUNT(*) c FROM compliance_tasks WHERE status='Overdue'").fetchone()["c"]
    upcoming = conn.execute(
        "SELECT COUNT(*) c FROM compliance_tasks WHERE status NOT IN ('Completed') AND due_date > ?",
        (today_str,)
    ).fetchone()["c"]
    due_today = conn.execute(
        "SELECT COUNT(*) c FROM compliance_tasks WHERE due_date = ? AND status != 'Completed'",
        (today_str,)
    ).fetchone()["c"]

    stats = {
        "total": total, "pending": pending, "completed": completed,
        "overdue": overdue, "upcoming": upcoming, "due_today": due_today
    }

    # ---- Chart 1: Compliance status breakdown (pie chart) ----
    status_rows = conn.execute(
        "SELECT status, COUNT(*) c FROM compliance_tasks GROUP BY status"
    ).fetchall()
    status_chart = {"labels": [r["status"] for r in status_rows], "data": [r["c"] for r in status_rows]}

    # ---- Chart 2: Monthly completion (bar chart, last 6 months by due_date month) ----
    month_rows = conn.execute("""
        SELECT strftime('%Y-%m', due_date) AS ym,
               SUM(CASE WHEN status='Completed' THEN 1 ELSE 0 END) AS completed,
               COUNT(*) AS total
        FROM compliance_tasks
        GROUP BY ym ORDER BY ym
    """).fetchall()
    monthly_chart = {
        "labels": [r["ym"] for r in month_rows],
        "completed": [r["completed"] for r in month_rows],
        "total": [r["total"] for r in month_rows],
    }

    # ---- Chart 3: Department-wise completion ----
    dept_rows = conn.execute("""
        SELECT department,
               SUM(CASE WHEN status='Completed' THEN 1 ELSE 0 END) AS completed,
               COUNT(*) AS total
        FROM compliance_tasks GROUP BY department
    """).fetchall()
    dept_chart = {
        "labels": [r["department"] for r in dept_rows],
        "completed": [r["completed"] for r in dept_rows],
        "total": [r["total"] for r in dept_rows],
    }

    # ---- Today's / upcoming / overdue tasks list for the notification-style widgets ----
    todays_tasks = [row_to_dict(r) for r in conn.execute(
        "SELECT * FROM compliance_tasks WHERE due_date = ? AND status != 'Completed' ORDER BY priority",
        (today_str,)
    ).fetchall()]

    overdue_tasks = [row_to_dict(r) for r in conn.execute(
        "SELECT * FROM compliance_tasks WHERE status = 'Overdue' ORDER BY due_date"
    ).fetchall()]

    upcoming_tasks = [row_to_dict(r) for r in conn.execute(
        "SELECT * FROM compliance_tasks WHERE status NOT IN ('Completed') AND due_date > ? ORDER BY due_date LIMIT 8",
        (today_str,)
    ).fetchall()]

    conn.close()

    return render_template(
        "dashboard.html",
        stats=stats,
        status_chart=status_chart,
        monthly_chart=monthly_chart,
        dept_chart=dept_chart,
        todays_tasks=todays_tasks,
        overdue_tasks=overdue_tasks,
        upcoming_tasks=upcoming_tasks,
        active_page="dashboard"
    )


# ---------------------------------------------------------------------------
# COMPLIANCE MANAGEMENT (CRUD)
# ---------------------------------------------------------------------------
@app.route("/compliance")
@login_required
def compliance_list():
    conn = get_connection()
    refresh_overdue_statuses(conn)

    # ---- Read filter/search parameters from the query string ----
    search = request.args.get("search", "").strip()
    status_filter = request.args.get("status", "")
    priority_filter = request.args.get("priority", "")
    frequency_filter = request.args.get("frequency", "")
    department_filter = request.args.get("department", "")
    month_filter = request.args.get("month", "")   # format YYYY-MM
    category_filter = request.args.get("category", "")

    query = "SELECT * FROM compliance_tasks WHERE 1=1"
    params = []

    if search:
        query += " AND (task_name LIKE ? OR department LIKE ? OR category LIKE ? OR responsible_person LIKE ?)"
        like = f"%{search}%"
        params += [like, like, like, like]

    if status_filter:
        query += " AND status = ?"
        params.append(status_filter)
    if priority_filter:
        query += " AND priority = ?"
        params.append(priority_filter)
    if frequency_filter:
        query += " AND frequency = ?"
        params.append(frequency_filter)
    if department_filter:
        query += " AND department = ?"
        params.append(department_filter)
    if category_filter:
        query += " AND category = ?"
        params.append(category_filter)
    if month_filter:
        query += " AND strftime('%Y-%m', due_date) = ?"
        params.append(month_filter)

    query += " ORDER BY due_date ASC"

    rows = conn.execute(query, params).fetchall()
    tasks = [row_to_dict(r) for r in rows]

    departments = [r["department"] for r in conn.execute("SELECT DISTINCT department FROM compliance_tasks").fetchall()]
    conn.close()

    return render_template(
        "compliance.html",
        tasks=tasks,
        categories=CATEGORIES,
        frequencies=FREQUENCIES,
        priorities=PRIORITIES,
        statuses=STATUSES,
        departments=departments,
        filters={
            "search": search, "status": status_filter, "priority": priority_filter,
            "frequency": frequency_filter, "department": department_filter,
            "month": month_filter, "category": category_filter
        },
        active_page="compliance"
    )


@app.route("/compliance/add", methods=["POST"])
@login_required
def compliance_add():
    form = request.form
    conn = get_connection()
    conn.execute("""
        INSERT INTO compliance_tasks
        (task_name, department, category, description, frequency, due_date,
         responsible_person, priority, status, remarks, created_by)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?)
    """, (
        form["task_name"], form["department"], form["category"], form.get("description", ""),
        form["frequency"], form["due_date"], form["responsible_person"], form["priority"],
        form.get("remarks", ""), session["user_id"]
    ))
    conn.commit()
    conn.close()
    flash("Compliance task added successfully.", "success")
    return redirect(url_for("compliance_list"))


@app.route("/compliance/edit/<int:task_id>", methods=["POST"])
@login_required
def compliance_edit(task_id):
    form = request.form
    conn = get_connection()
    conn.execute("""
        UPDATE compliance_tasks SET
            task_name=?, department=?, category=?, description=?, frequency=?,
            due_date=?, responsible_person=?, priority=?, remarks=?, updated_at=datetime('now')
        WHERE id=?
    """, (
        form["task_name"], form["department"], form["category"], form.get("description", ""),
        form["frequency"], form["due_date"], form["responsible_person"], form["priority"],
        form.get("remarks", ""), task_id
    ))
    conn.commit()
    conn.close()
    flash("Compliance task updated successfully.", "success")
    return redirect(url_for("compliance_list"))


@app.route("/compliance/delete/<int:task_id>", methods=["POST"])
@login_required
def compliance_delete(task_id):
    conn = get_connection()
    conn.execute("DELETE FROM compliance_tasks WHERE id=?", (task_id,))
    conn.commit()
    conn.close()
    flash("Compliance task deleted.", "success")
    return redirect(url_for("compliance_list"))


@app.route("/compliance/complete/<int:task_id>", methods=["POST"])
@login_required
def compliance_complete(task_id):
    conn = get_connection()
    conn.execute(
        "UPDATE compliance_tasks SET status='Completed', completed_date=?, updated_at=datetime('now') WHERE id=?",
        (date.today().isoformat(), task_id)
    )
    conn.commit()
    conn.close()
    flash("Task marked as completed.", "success")
    return redirect(request.referrer or url_for("compliance_list"))


@app.route("/compliance/reopen/<int:task_id>", methods=["POST"])
@login_required
def compliance_reopen(task_id):
    conn = get_connection()
    conn.execute(
        "UPDATE compliance_tasks SET status='Pending', completed_date=NULL, updated_at=datetime('now') WHERE id=?",
        (task_id,)
    )
    conn.commit()
    conn.close()
    flash("Task reopened.", "success")
    return redirect(request.referrer or url_for("compliance_list"))


@app.route("/api/task/<int:task_id>")
@login_required
def api_get_task(task_id):
    """Returns a single task as JSON. Used by the calendar day-click popup and edit modal."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM compliance_tasks WHERE id=?", (task_id,)).fetchone()
    conn.close()
    if row is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify(row_to_dict(row))


# ---------------------------------------------------------------------------
# CALENDAR
# ---------------------------------------------------------------------------
@app.route("/calendar")
@login_required
def calendar_view():
    conn = get_connection()
    refresh_overdue_statuses(conn)
    rows = conn.execute("SELECT * FROM compliance_tasks").fetchall()
    conn.close()

    today_str = date.today().isoformat()
    events = []
    for r in rows:
        if r["status"] == "Completed":
            color = "#16A34A"  # green
        elif r["due_date"] == today_str:
            color = "#2563EB"  # blue
        elif r["due_date"] < today_str:
            color = "#DC2626"  # red (overdue)
        else:
            color = "#F59E0B"  # yellow/orange (upcoming)

        events.append({
            "id": r["id"],
            "title": r["task_name"],
            "start": r["due_date"],
            "color": color,
            "status": r["status"]
        })

    return render_template("calendar.html", events=events, active_page="calendar")


# ---------------------------------------------------------------------------
# REPORTS
# ---------------------------------------------------------------------------
REPORT_TYPES = {
    "pending": "Pending Report",
    "completed": "Completed Report",
    "overdue": "Overdue Report",
    "monthly": "Monthly Report",
    "department": "Department Report",
}


def get_report_rows(conn, report_type, month=None, department=None):
    """Returns the list of rows for a given report type."""
    if report_type == "pending":
        return conn.execute("SELECT * FROM compliance_tasks WHERE status='Pending' ORDER BY due_date").fetchall()
    elif report_type == "completed":
        return conn.execute("SELECT * FROM compliance_tasks WHERE status='Completed' ORDER BY completed_date DESC").fetchall()
    elif report_type == "overdue":
        return conn.execute("SELECT * FROM compliance_tasks WHERE status='Overdue' ORDER BY due_date").fetchall()
    elif report_type == "monthly":
        month = month or date.today().strftime("%Y-%m")
        return conn.execute(
            "SELECT * FROM compliance_tasks WHERE strftime('%Y-%m', due_date)=? ORDER BY due_date", (month,)
        ).fetchall()
    elif report_type == "department":
        if department:
            return conn.execute(
                "SELECT * FROM compliance_tasks WHERE department=? ORDER BY due_date", (department,)
            ).fetchall()
        return conn.execute("SELECT * FROM compliance_tasks ORDER BY department, due_date").fetchall()
    return []


@app.route("/reports")
@login_required
def reports():
    conn = get_connection()
    refresh_overdue_statuses(conn)

    report_type = request.args.get("type", "pending")
    month = request.args.get("month", date.today().strftime("%Y-%m"))
    department = request.args.get("department", "")

    rows = get_report_rows(conn, report_type, month, department)
    tasks = [row_to_dict(r) for r in rows]
    departments = [r["department"] for r in conn.execute("SELECT DISTINCT department FROM compliance_tasks").fetchall()]
    conn.close()

    return render_template(
        "reports.html",
        tasks=tasks,
        report_type=report_type,
        report_title=REPORT_TYPES.get(report_type, "Report"),
        report_types=REPORT_TYPES,
        month=month,
        department=department,
        departments=departments,
        active_page="reports"
    )


@app.route("/reports/export/excel")
@login_required
def export_excel():
    conn = get_connection()
    report_type = request.args.get("type", "pending")
    month = request.args.get("month", date.today().strftime("%Y-%m"))
    department = request.args.get("department", "")

    rows = get_report_rows(conn, report_type, month, department)
    conn.close()

    wb = Workbook()
    ws = wb.active
    ws.title = REPORT_TYPES.get(report_type, "Report")[:31]  # Excel sheet names max 31 chars

    headers = ["Task Name", "Department", "Category", "Frequency", "Due Date",
               "Completed Date", "Responsible Person", "Priority", "Status", "Remarks"]
    ws.append(headers)

    # Style the header row
    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    for col_num, _ in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_num)
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    for r in rows:
        ws.append([
            r["task_name"], r["department"], r["category"], r["frequency"], r["due_date"],
            r["completed_date"] or "-", r["responsible_person"], r["priority"], r["status"],
            r["remarks"] or ""
        ])

    # Auto-fit column widths (approximate, based on content length)
    for col in ws.columns:
        max_len = max(len(str(cell.value)) if cell.value else 0 for cell in col)
        ws.column_dimensions[col[0].column_letter].width = max_len + 4

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    filename = f"{REPORT_TYPES.get(report_type, 'report').replace(' ', '_')}.xlsx"
    return send_file(buffer, as_attachment=True, download_name=filename,
                      mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.route("/reports/export/pdf")
@login_required
def export_pdf():
    conn = get_connection()
    report_type = request.args.get("type", "pending")
    month = request.args.get("month", date.today().strftime("%Y-%m"))
    department = request.args.get("department", "")

    rows = get_report_rows(conn, report_type, month, department)
    conn.close()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), topMargin=1.2 * cm, bottomMargin=1.2 * cm)
    styles = getSampleStyleSheet()
    elements = []

    title = REPORT_TYPES.get(report_type, "Report")
    elements.append(Paragraph(f"<b>Finance Compliance Tracker - {title}</b>", styles["Title"]))
    elements.append(Paragraph(f"Generated on: {date.today().strftime('%d-%b-%Y')}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    data = [["Task Name", "Department", "Category", "Due Date", "Person", "Priority", "Status"]]
    for r in rows:
        data.append([r["task_name"], r["department"], r["category"], r["due_date"],
                     r["responsible_person"], r["priority"], r["status"]])

    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    elements.append(table)
    doc.build(elements)
    buffer.seek(0)

    filename = f"{title.replace(' ', '_')}.pdf"
    return send_file(buffer, as_attachment=True, download_name=filename, mimetype="application/pdf")


# ---------------------------------------------------------------------------
# NOTIFICATIONS
# ---------------------------------------------------------------------------
@app.route("/notifications")
@login_required
def notifications():
    conn = get_connection()
    refresh_overdue_statuses(conn)
    today_str = date.today().isoformat()

    todays = [row_to_dict(r) for r in conn.execute(
        "SELECT * FROM compliance_tasks WHERE due_date = ? AND status != 'Completed'", (today_str,)
    ).fetchall()]
    upcoming = [row_to_dict(r) for r in conn.execute(
        "SELECT * FROM compliance_tasks WHERE status NOT IN ('Completed') AND due_date > ? ORDER BY due_date LIMIT 15",
        (today_str,)
    ).fetchall()]
    overdue = [row_to_dict(r) for r in conn.execute(
        "SELECT * FROM compliance_tasks WHERE status = 'Overdue' ORDER BY due_date"
    ).fetchall()]
    conn.close()

    return render_template("notifications.html", todays=todays, upcoming=upcoming,
                            overdue=overdue, active_page="notifications")


@app.context_processor
def inject_notification_count():
    """
    Makes the unread notification count available to EVERY template automatically
    (used for the bell icon badge in the top navbar), without repeating this
    query in every single route.
    """
    if "user_id" not in session:
        return {}
    conn = get_connection()
    today_str = date.today().isoformat()
    count = conn.execute(
        "SELECT COUNT(*) c FROM compliance_tasks WHERE status='Overdue' OR due_date <= ?",
        (today_str,)
    ).fetchone()["c"]
    conn.close()
    return {"notification_count": count}


# ---------------------------------------------------------------------------
# SETTINGS & PROFILE
# ---------------------------------------------------------------------------
@app.route("/settings")
@login_required
def settings():
    return render_template("settings.html", categories=CATEGORIES, frequencies=FREQUENCIES,
                            active_page="settings")


@app.route("/profile")
@login_required
def profile():
    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
    task_count = conn.execute(
        "SELECT COUNT(*) c FROM compliance_tasks WHERE responsible_person=?", (user["full_name"],)
    ).fetchone()["c"]
    conn.close()
    return render_template("profile.html", user=user, task_count=task_count, active_page="profile")


# ---------------------------------------------------------------------------
# APP ENTRY POINT
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Make sure the database exists and has sample data before the server starts.
    if not os.path.exists(DB_PATH):
        initialize_database()
    else:
        # Still safe to call - it only creates tables/seeds if they don't already exist.
        initialize_database()

    app.run(debug=True, host="0.0.0.0", port=5000)
