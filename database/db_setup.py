"""
database/db_setup.py
---------------------
This file is responsible for:
1. Creating the SQLite database file.
2. Creating all required tables (users, compliance_tasks).
3. Inserting sample/demo data so the app is usable immediately.

Run this file directly (python database/db_setup.py) to (re)initialize the database.
"""

import sqlite3
import os
from datetime import date, timedelta
from werkzeug.security import generate_password_hash

# Path to the SQLite database file. It will live inside the database/ folder.
DB_PATH = os.path.join(os.path.dirname(__file__), "compliance.db")


def get_connection():
    """
    Creates and returns a connection to the SQLite database.
    row_factory = sqlite3.Row lets us access columns by name (like a dictionary)
    instead of only by index number. This makes the code in app.py much cleaner.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables(conn):
    """Creates the 'users' and 'compliance_tasks' tables if they do not exist."""
    cursor = conn.cursor()

    # ---------------- USERS TABLE ----------------
    # Stores login credentials for Accounts Department staff.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT DEFAULT 'Accounts Assistant',
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    # ---------------- COMPLIANCE TASKS TABLE ----------------
    # This is the main table of the whole application.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS compliance_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_name TEXT NOT NULL,
            department TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            frequency TEXT NOT NULL,
            due_date TEXT NOT NULL,
            completed_date TEXT,
            responsible_person TEXT NOT NULL,
            priority TEXT NOT NULL DEFAULT 'Medium',
            status TEXT NOT NULL DEFAULT 'Pending',
            remarks TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now')),
            created_by INTEGER,
            FOREIGN KEY (created_by) REFERENCES users(id)
        )
    """)

    # ---------------- NOTIFICATIONS TABLE ----------------
    # Tracks which notifications the user has already read (for unread count).
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notification_reads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            read_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (task_id) REFERENCES compliance_tasks(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    conn.commit()


def seed_users(conn):
    """Inserts one default login user, only if the users table is empty."""
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as count FROM users")
    if cursor.fetchone()["count"] == 0:
        cursor.execute(
            "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
            ("admin", generate_password_hash("admin123"), "Sharan", "Accounts Assistant")
        )
        conn.commit()
        print("Default user created -> username: admin | password: admin123")


def seed_compliance_tasks(conn):
    """Inserts sample compliance records, only if the table is empty."""
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as count FROM compliance_tasks")
    if cursor.fetchone()["count"] > 0:
        return  # Already has data, don't duplicate

    today = date.today()

    # Each tuple = (task_name, department, category, description, frequency,
    #               due_date offset in days, completed(bool), responsible_person,
    #               priority, remarks)
    sample_data = [
        ("GST Return Filing (GSTR-3B)", "Accounts", "GST", "Monthly GST summary return filing", "Monthly", -5, True, "Sharan", "High", "Filed on time"),
        ("TDS Payment - Salary", "Accounts", "TDS", "TDS deducted on employee salaries", "Monthly", 3, False, "Priya", "Critical", ""),
        ("Salary Processing", "HR & Payroll", "Salary", "Monthly salary disbursement to all employees", "Monthly", 2, False, "Ramesh", "High", "Awaiting attendance data"),
        ("PF Return Filing", "Accounts", "PF", "Provident Fund monthly return (ECR)", "Monthly", -2, True, "Sharan", "Medium", "Submitted via EPFO portal"),
        ("ESI Return Filing", "Accounts", "ESI", "Employee State Insurance monthly contribution", "Monthly", 7, False, "Sharan", "Medium", ""),
        ("Bank Stock Statement", "Accounts", "Bank Stock Statement", "Monthly stock statement submission to bank for CC limit", "Monthly", 1, False, "Sharan", "High", "Data being compiled"),
        ("Vendor Payment - Raw Materials", "Purchase", "Vendor Payment", "Payment to key raw material vendors", "Monthly", -10, True, "Kavitha", "Medium", "Paid via NEFT"),
        ("Income Tax Advance Payment", "Accounts", "Income Tax", "Quarterly advance tax installment", "Quarterly", 15, False, "Sharan", "Critical", ""),
        ("Professional Tax Payment", "Accounts", "Professional Tax", "Monthly professional tax remittance", "Monthly", -1, True, "Sharan", "Low", "Paid"),
        ("ROC Annual Filing (AOC-4)", "Compliance", "ROC Filing", "Annual filing of financial statements with ROC", "Yearly", 45, False, "Sharan", "High", "Draft under preparation"),
        ("MSME Return (Form MSME-1)", "Compliance", "MSME", "Half yearly return for outstanding MSME dues", "Half-Yearly", -20, True, "Sharan", "Medium", "Filed"),
        ("Internal Audit Review", "Accounts", "Audit", "Quarterly internal audit review meeting", "Quarterly", 0, False, "Sharan", "Medium", "Scheduled for today"),
        ("GST Annual Return (GSTR-9)", "Accounts", "GST", "Annual GST reconciliation and return", "Yearly", 60, False, "Sharan", "Low", ""),
        ("TDS Return (Form 26Q)", "Accounts", "TDS", "Quarterly TDS return filing", "Quarterly", -3, True, "Priya", "High", "Filed with digital signature"),
        ("Vendor Payment - Services", "Purchase", "Vendor Payment", "Payment to service vendors and contractors", "Monthly", 4, False, "Kavitha", "Medium", ""),
    ]

    for row in sample_data:
        task_name, department, category, description, frequency, offset, completed, person, priority, remarks = row
        due = today + timedelta(days=offset)

        if completed:
            status = "Completed"
            completed_date = due.isoformat()
        elif due < today:
            status = "Overdue"
            completed_date = None
        else:
            status = "Pending"
            completed_date = None

        cursor.execute("""
            INSERT INTO compliance_tasks
            (task_name, department, category, description, frequency, due_date,
             completed_date, responsible_person, priority, status, remarks, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task_name, department, category, description, frequency, due.isoformat(),
              completed_date, person, priority, status, remarks, 1))

    conn.commit()
    print(f"Inserted {len(sample_data)} sample compliance records.")


def initialize_database():
    """Main entry point: creates tables and seeds data if needed."""
    conn = get_connection()
    create_tables(conn)
    seed_users(conn)
    seed_compliance_tasks(conn)
    conn.close()
    print("Database initialized successfully at:", DB_PATH)


if __name__ == "__main__":
    initialize_database()
