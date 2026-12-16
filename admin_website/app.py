from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
import mysql.connector
from mysql.connector import Error
from werkzeug.security import check_password_hash
import secrets, hashlib, smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from functools import wraps
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("ADMIN_SECRET_KEY", "change-this-admin-secret-key")
app.config["SESSION_COOKIE_NAME"] = "internship_admin_session"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "0") == "1"

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "internship_management"),
}


def get_db():
    return mysql.connector.connect(**DB_CONFIG)


def send_admin_reset_email(recipient, reset_url):
    host = os.environ.get("SMTP_HOST", "").strip()
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASSWORD", "")
    sender = os.environ.get("SMTP_FROM", user).strip()
    if not all((host, user, password, sender)):
        raise RuntimeError("SMTP is not configured")
    message = EmailMessage()
    message["Subject"] = "Reset your Internship Management password"
    message["From"] = sender
    message["To"] = recipient
    message.set_content("An administrator requested a password-reset link for your account. The link expires in 30 minutes:\n\n" + reset_url + "\n\nIf you did not expect this email, you can ignore it.")
    with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587")), timeout=20) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(message)


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_id") or session.get("admin_role") != "admin":
            flash("Please sign in with an administrator account.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/", methods=["GET"])
def home():
    if session.get("admin_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin_id"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not email or not password:
            flash("Enter your admin email and password.", "error")
            return render_template("login.html")
        try:
            db = get_db()
            cur = db.cursor(dictionary=True)
            cur.execute("SELECT id, name, email, password, role FROM users WHERE email=%s LIMIT 1", (email,))
            user = cur.fetchone()
            cur.close(); db.close()
        except Error:
            flash("Could not connect to the database. Check your DB settings.", "error")
            return render_template("login.html")
        if not user or user["role"] != "admin" or not check_password_hash(user["password"], password):
            flash("Invalid administrator credentials.", "error")
            return render_template("login.html")
        session.clear()
        session["admin_id"] = user["id"]
        session["admin_name"] = user["name"]
        session["admin_role"] = user["role"]
        return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/dashboard")
@admin_required
def dashboard():
    db = get_db(); cur = db.cursor(dictionary=True)
    cur.execute("SELECT COUNT(*) AS c FROM users WHERE role='student'"); student_count = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) AS c FROM users WHERE role='company'"); company_count = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) AS c FROM internships"); internship_count = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) AS c FROM applications"); application_count = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) AS c FROM company_profiles WHERE verification_status='pending'"); pending_company_count = cur.fetchone()["c"]
    cur.execute("SELECT status, COUNT(*) AS c FROM applications GROUP BY status")
    statuses = {r["status"]: r["c"] for r in cur.fetchall()}
    cur.execute("SELECT id, name, email, role, created_at FROM users ORDER BY id DESC LIMIT 100")
    users = cur.fetchall()
    cur.execute("""SELECT i.id, i.title, i.location, i.duration, i.stipend,
                   COALESCE(cp.company_name, u.name) AS company_name
                   FROM internships i JOIN users u ON u.id=i.company_id
                   LEFT JOIN company_profiles cp ON cp.user_id=u.id
                   ORDER BY i.id DESC LIMIT 100""")
    internships = cur.fetchall()
    cur.execute("""SELECT a.id, a.status, a.applied_date, s.name AS student_name,
                   i.title, COALESCE(cp.company_name, c.name) AS company_name
                   FROM applications a
                   JOIN users s ON s.id=a.student_id
                   JOIN internships i ON i.id=a.internship_id
                   JOIN users c ON c.id=i.company_id
                   LEFT JOIN company_profiles cp ON cp.user_id=c.id
                   ORDER BY a.id DESC LIMIT 100""")
    applications = cur.fetchall()
    cur.close(); db.close()
    return render_template("dashboard.html", student_count=student_count,
        company_count=company_count, internship_count=internship_count,
        application_count=application_count, pending_company_count=pending_company_count, pending_count=statuses.get("Pending", 0),
        selected_count=statuses.get("Selected", 0), rejected_count=statuses.get("Rejected", 0), viewed_count=statuses.get("Viewed", 0),
        users=users, internships=internships, applications=applications)


@app.route("/users")
@admin_required
def users():
    q = request.args.get("q", "").strip()
    db = get_db(); cur = db.cursor(dictionary=True)
    if q:
        like = f"%{q}%"
        cur.execute("SELECT id,name,email,role,created_at FROM users WHERE name LIKE %s OR email LIKE %s ORDER BY id DESC LIMIT 500", (like, like))
    else:
        cur.execute("SELECT id,name,email,role,created_at FROM users ORDER BY id DESC LIMIT 500")
    rows = cur.fetchall(); cur.close(); db.close()
    return render_template("users.html", users=rows, q=q)



@app.route("/users/<int:user_id>")
@admin_required
def user_detail(user_id):
    db = get_db(); cur = db.cursor(dictionary=True)
    cur.execute("SELECT id,name,email,role,created_at FROM users WHERE id=%s LIMIT 1", (user_id,))
    user = cur.fetchone()
    if not user:
        cur.close(); db.close(); abort(404)
    profile = None; internships = []; applications = []
    if user["role"] == "student":
        cur.execute("SELECT * FROM student_profiles WHERE user_id=%s LIMIT 1", (user_id,)); profile = cur.fetchone()
        cur.execute("""SELECT a.id,a.status,a.applied_date,i.title,i.location,
                       COALESCE(cp.company_name,c.name) AS company_name
                       FROM applications a JOIN internships i ON i.id=a.internship_id
                       JOIN users c ON c.id=i.company_id LEFT JOIN company_profiles cp ON cp.user_id=c.id
                       WHERE a.student_id=%s ORDER BY a.applied_date DESC""", (user_id,)); applications = cur.fetchall()
    elif user["role"] == "company":
        cur.execute("SELECT * FROM company_profiles WHERE user_id=%s LIMIT 1", (user_id,)); profile = cur.fetchone()
        cur.execute("SELECT id,title,location,duration,stipend,created_at FROM internships WHERE company_id=%s ORDER BY created_at DESC", (user_id,)); internships = cur.fetchall()
        cur.execute("""SELECT a.id,a.status,a.applied_date,s.name AS student_name,s.email AS student_email,
                       i.title AS internship_title FROM applications a
                       JOIN users s ON s.id=a.student_id JOIN internships i ON i.id=a.internship_id
                       WHERE i.company_id=%s ORDER BY a.applied_date DESC""", (user_id,)); applications = cur.fetchall()
    cur.close(); db.close()
    return render_template("user_detail.html", user=user, profile=profile, internships=internships, applications=applications)


@app.route("/users/<int:user_id>/send-reset", methods=["POST"])
@admin_required
def send_user_password_reset(user_id):
    db = get_db(); cur = db.cursor(dictionary=True)
    cur.execute("SELECT id,email,role FROM users WHERE id=%s LIMIT 1", (user_id,)); user = cur.fetchone()
    if not user or user["role"] == "admin":
        cur.close(); db.close()
        flash("Password reset is only available for student and company accounts.", "error")
        return redirect(url_for("user_detail", user_id=user_id))
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    cur.execute("DELETE FROM password_reset_tokens WHERE email=%s", (user["email"],))
    cur.execute("INSERT INTO password_reset_tokens(email,token_hash,expires_at) VALUES(%s,%s,%s)",
                (user["email"], token_hash, datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30)))
    db.commit(); cur.close(); db.close()
    base_url = os.environ.get("MAIN_WEBSITE_URL", "http://127.0.0.1:5000").rstrip("/")
    reset_url = f"{base_url}/reset-password/{raw_token}"
    try:
        send_admin_reset_email(user["email"], reset_url)
        flash("A secure password-reset link was sent to the user's registered email. It expires in 30 minutes.", "success")
    except Exception:
        app.logger.exception("Admin-triggered password reset email failed")
        flash("Could not send the reset email. Check the SMTP environment variables and try again.", "error")
    return redirect(url_for("user_detail", user_id=user_id))

@app.route("/internships")
@admin_required
def internships():
    q = request.args.get("q", "").strip()
    db = get_db(); cur = db.cursor(dictionary=True)
    if q:
        like = f"%{q}%"
        cur.execute("""SELECT i.id,i.title,i.location,i.duration,i.stipend,i.created_at,
                       COALESCE(cp.company_name,u.name) AS company_name
                       FROM internships i JOIN users u ON u.id=i.company_id
                       LEFT JOIN company_profiles cp ON cp.user_id=u.id
                       WHERE i.title LIKE %s OR i.location LIKE %s OR COALESCE(cp.company_name,u.name) LIKE %s
                       ORDER BY i.id DESC LIMIT 500""", (like,like,like))
    else:
        cur.execute("""SELECT i.id,i.title,i.location,i.duration,i.stipend,i.created_at,
                       COALESCE(cp.company_name,u.name) AS company_name
                       FROM internships i JOIN users u ON u.id=i.company_id
                       LEFT JOIN company_profiles cp ON cp.user_id=u.id
                       ORDER BY i.id DESC LIMIT 500""")
    rows=cur.fetchall(); cur.close(); db.close()
    return render_template("internships.html", internships=rows, q=q)


@app.route("/applications")
@admin_required
def applications():
    status = request.args.get("status", "").strip()
    db=get_db(); cur=db.cursor(dictionary=True)
    base="""SELECT a.id,a.status,a.applied_date,s.name AS student_name,s.email AS student_email,
            i.title,COALESCE(cp.company_name,c.name) AS company_name
            FROM applications a JOIN users s ON s.id=a.student_id
            JOIN internships i ON i.id=a.internship_id JOIN users c ON c.id=i.company_id
            LEFT JOIN company_profiles cp ON cp.user_id=c.id"""
    if status in {"Viewed","Pending","Selected","Rejected"}:
        cur.execute(base+" WHERE a.status=%s ORDER BY a.id DESC LIMIT 1000",(status,))
    else:
        cur.execute(base+" ORDER BY a.id DESC LIMIT 1000")
    rows=cur.fetchall(); cur.close(); db.close()
    return render_template("applications.html", applications=rows, status=status)


@app.route("/companies")
@admin_required
def companies():
    status = request.args.get("status", "pending").strip().lower()
    if status not in {"pending", "approved", "rejected", "all"}:
        status = "pending"
    db = get_db(); cur = db.cursor(dictionary=True)
    query = """SELECT u.id AS user_id,u.name,u.email,cp.company_name,cp.company_email,
                      cp.contact_details,cp.website,cp.address,cp.verification_status,
                      cp.verification_note,cp.created_at
               FROM users u LEFT JOIN company_profiles cp ON cp.user_id=u.id
               WHERE u.role='company'"""
    params = []
    if status != "all":
        query += " AND COALESCE(cp.verification_status,'pending')=%s"
        params.append(status)
    query += " ORDER BY CASE COALESCE(cp.verification_status,'pending') WHEN 'pending' THEN 0 WHEN 'rejected' THEN 1 ELSE 2 END,u.id DESC LIMIT 1000"
    cur.execute(query, params)
    rows = cur.fetchall(); cur.close(); db.close()
    return render_template("companies.html", companies=rows, status=status)


@app.route("/verify-company/<int:user_id>/<decision>", methods=["POST"])
@admin_required
def verify_company(user_id, decision):
    decision = decision.lower()
    if decision not in {"approved", "rejected", "pending"}:
        flash("Invalid verification decision.", "error")
        return redirect(url_for("companies"))
    note = request.form.get("verification_note", "").strip()[:1000]
    db = get_db(); cur = db.cursor()
    try:
        cur.execute("SELECT cp.user_id FROM company_profiles cp JOIN users u ON u.id=cp.user_id WHERE cp.user_id=%s AND u.role='company'", (user_id,))
        exists = cur.fetchone()
        if not exists:
            flash("Company profile was not found. Run the database migration if this is an existing account.", "error")
            return redirect(url_for("companies"))
        cur.execute("""UPDATE company_profiles cp JOIN users u ON u.id=cp.user_id
                        SET cp.verification_status=%s,cp.verification_note=%s
                        WHERE cp.user_id=%s AND u.role='company'""",
                    (decision, note or None, user_id))
        db.commit()
        flash(f"Company verification set to {decision}.", "success")
    except Error:
        db.rollback()
        flash("Could not update company verification.", "error")
    finally:
        cur.close(); db.close()
    return redirect(url_for("companies", status="all"))


@app.route("/delete-internship/<int:internship_id>", methods=["POST"])
@admin_required
def delete_internship(internship_id):
    db=get_db(); cur=db.cursor()
    cur.execute("DELETE FROM internships WHERE id=%s",(internship_id,))
    db.commit(); cur.close(); db.close()
    flash("Internship removed from the platform.", "success")
    return redirect(url_for("internships"))


@app.route("/delete-user/<int:user_id>", methods=["POST"])
@admin_required
def delete_user(user_id):
    if user_id == session.get("admin_id"):
        flash("You cannot delete the account you are currently using.", "error")
        return redirect(url_for("users"))
    db=get_db(); cur=db.cursor()
    cur.execute("SELECT role FROM users WHERE id=%s",(user_id,)); row=cur.fetchone()
    if not row:
        flash("User not found.", "error")
    elif row[0] == "admin":
        flash("Admin accounts are protected from this screen.", "error")
    else:
        cur.execute("DELETE FROM users WHERE id=%s",(user_id,)); db.commit(); flash("User removed.", "success")
    cur.close(); db.close()
    return redirect(url_for("users"))


@app.route("/logout")
def logout():
    session.clear(); return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=os.environ.get("FLASK_DEBUG", "1") == "1")
