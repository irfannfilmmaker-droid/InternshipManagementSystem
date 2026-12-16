import os
import secrets
import hashlib
import smtplib
import requests
from email.message import EmailMessage
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import mysql.connector
from dotenv import load_dotenv
from flask import (
    Flask, abort, flash, redirect, render_template, request, send_file,
    session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from authlib.integrations.flask_client import OAuth

load_dotenv()
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-development-key-change-before-deployment")
app.config["SESSION_COOKIE_NAME"] = "internship_main_session"
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB maximum upload
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "0") == "1"
app.config["UPLOAD_FOLDER"] = str(Path(app.root_path) / "uploads" / "resumes")
Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
app.config["PROFILE_PHOTO_FOLDER"] = str(Path(app.root_path) / "uploads" / "profile_photos")
Path(app.config["PROFILE_PHOTO_FOLDER"]).mkdir(parents=True, exist_ok=True)

ALLOWED_RESUME_EXTENSIONS = {"pdf", "doc", "docx"}
ADMIN_PORTAL_URL = os.environ.get("ADMIN_PORTAL_URL", "http://127.0.0.1:5001").rstrip("/")


# Optional OAuth providers. The buttons appear on the login/register pages; each
# provider becomes active after its client ID and secret are added to .env.
oauth = OAuth(app)
OAUTH_ENABLED = {}
if os.environ.get("GOOGLE_CLIENT_ID") and os.environ.get("GOOGLE_CLIENT_SECRET"):
    oauth.register(
        name="google",
        client_id=os.environ["GOOGLE_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )
    OAUTH_ENABLED["google"] = True

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", "3306")),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "internship_management"),
}

DB_SSL_CA = os.environ.get("DB_SSL_CA", "")

if DB_SSL_CA:
    DB_CONFIG.update({
        "ssl_ca": DB_SSL_CA,
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    })


def get_db():
    return mysql.connector.connect(**DB_CONFIG)



def send_password_reset_email(recipient, reset_url):
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    sender = os.environ.get("SMTP_FROM", "").strip()

    if not api_key or not sender:
        raise RuntimeError(
            "Email delivery is not configured. Set BREVO_API_KEY and SMTP_FROM."
        )

    payload = {
        "sender": {
            "name": "Internship Management System",
            "email": sender
        },
        "to": [
            {"email": recipient}
        ],
        "subject": "Reset your Internship Management password",
        "textContent": (
            "We received a request to reset your password. "
            "Open this link within 30 minutes:\n\n"
            + reset_url
            + "\n\nIf you did not request this, ignore this email."
        )
    }

    response = requests.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json"
        },
        json=payload,
        timeout=20
    )

    if response.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"Brevo email failed: {response.status_code} {response.text}"
        )

    port = int(os.environ.get("SMTP_PORT", "587"))
    with smtplib.SMTP(host, port, timeout=20) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(message)

def close_db(db, cursor):
    try:
        cursor.close()
    finally:
        db.close()


def allowed_resume(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_RESUME_EXTENSIONS


def clean_profile_url(value):
    """Return a safe HTTP(S) URL or an empty string for an empty field."""
    value = (value or "").strip()
    if not value:
        return ""
    if not value.startswith(("https://", "http://")):
        value = "https://" + value
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Please enter a valid website URL starting with https://.")
    return value


def save_profile_photo(upload, user_id, role):
    """Validate image extension and file signature before storing a random filename."""
    if not upload or not upload.filename:
        return None, None
    original = secure_filename(upload.filename)
    if not original or "." not in original:
        raise ValueError("Choose a JPG, PNG or WEBP image.")
    extension = original.rsplit(".", 1)[1].lower()
    if extension not in {"jpg", "jpeg", "png", "webp"}:
        raise ValueError("Profile photo must be JPG, PNG or WEBP.")
    header = upload.stream.read(16)
    upload.stream.seek(0)
    is_jpeg = header.startswith(b"\xff\xd8\xff")
    is_png = header.startswith(b"\x89PNG\r\n\x1a\n")
    is_webp = len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
    if not ((extension in {"jpg", "jpeg"} and is_jpeg) or (extension == "png" and is_png) or (extension == "webp" and is_webp)):
        raise ValueError("The uploaded file does not appear to be a valid JPG, PNG or WEBP image.")
    filename = f"{role}_{user_id}_{secrets.token_hex(16)}.{extension}"
    path = Path(app.config["PROFILE_PHOTO_FOLDER"]) / filename
    upload.save(path)
    return filename, path


def set_logged_in_user(user):
    session.clear()
    session.permanent = True
    session["user_id"] = user["id"]
    session["name"] = user["name"]
    session["role"] = user["role"]


def query_student_profile(user_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM student_profiles WHERE user_id=%s LIMIT 1", (user_id,))
        return cursor.fetchone()
    finally:
        close_db(db, cursor)


@app.context_processor
def inject_nav_data():
    unread_notifications = 0
    if session.get("role") == "student":
        db = cursor = None
        try:
            db = get_db()
            cursor = db.cursor()
            cursor.execute(
                "SELECT COUNT(*) FROM notifications WHERE user_id=%s AND is_read=0",
                (session["user_id"],),
            )
            unread_notifications = cursor.fetchone()[0]
        except mysql.connector.Error:
            # Keep the page usable if the database is temporarily unavailable.
            unread_notifications = 0
        finally:
            if cursor is not None and db is not None:
                close_db(db, cursor)
    return {"unread_notifications": unread_notifications, "oauth_enabled": OAUTH_ENABLED}


@app.errorhandler(413)
def file_too_large(_error):
    flash("The uploaded file is too large. Please choose a file smaller than 10 MB.", "error")
    if session.get("role") == "company":
        return redirect(url_for("company_profile"))
    return redirect(url_for("student_profile"))


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "").strip().lower()

        if not name or not email or not password:
            flash("Please fill in all required fields.", "error")
            return render_template("register.html")
        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return render_template("register.html")
        if role not in ("student", "company"):
            flash("Invalid account type.", "error")
            return render_template("register.html")

        db = get_db()
        cursor = db.cursor()
        try:
            cursor.execute(
                "INSERT INTO users(name,email,password,role) VALUES(%s,%s,%s,%s)",
                (name, email, generate_password_hash(password), role),
            )
            user_id = cursor.lastrowid
            if role == "company":
                cursor.execute(
                    """INSERT INTO company_profiles
                       (user_id, company_name, company_email, verification_status)
                       VALUES(%s,%s,%s,'pending')""",
                    (user_id, name, email),
                )
            else:
                cursor.execute("INSERT INTO student_profiles(user_id) VALUES(%s)", (user_id,))
            db.commit()
            flash(
                "Registration successful. Company accounts must be approved before publishing internships."
                if role == "company" else "Registration successful. You can now log in and complete your profile.",
                "success",
            )
            return redirect(url_for("login"))
        except mysql.connector.Error as error:
            db.rollback()
            if getattr(error, "errno", None) == 1062:
                flash("That email address is already registered.", "error")
            else:
                app.logger.exception("Registration failed")
                flash("Registration failed. Check that the database migration has been run.", "error")
        finally:
            close_db(db, cursor)
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        db = get_db()
        cursor = db.cursor(dictionary=True)
        try:
            cursor.execute("SELECT * FROM users WHERE email=%s LIMIT 1", (email,))
            user = cursor.fetchone()
            valid = False
            if user:
                stored = user.get("password") or ""
                try:
                    valid = check_password_hash(stored, password)
                except (ValueError, TypeError):
                    valid = False
                # Upgrade older plain-text passwords on the first successful login.
                if not valid and stored == password:
                    valid = True
                    cursor.execute(
                        "UPDATE users SET password=%s WHERE id=%s",
                        (generate_password_hash(password), user["id"]),
                    )
                    db.commit()
        finally:
            close_db(db, cursor)

        if not user or not valid:
            flash("Invalid email or password.", "error")
            return render_template("login.html")
        if user["role"] == "admin":
            # Keep administrator sign-in in the separate admin portal.
            session.clear()
            return redirect(f"{ADMIN_PORTAL_URL}/login")
        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        session["name"] = user["name"]
        session["role"] = user["role"]
        if user["role"] == "student":
            return redirect(url_for("student"))
        if user["role"] == "company":
            return redirect(url_for("company"))
        return redirect(url_for("student"))
    return render_template("login.html")


@app.route("/change-password", methods=["GET", "POST"])
def change_password():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    if request.method == "POST":
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        if len(new) < 8:
            flash("New password must contain at least 8 characters.", "error")
        elif new != confirm:
            flash("The new passwords do not match.", "error")
        else:
            db = get_db(); cursor = db.cursor(dictionary=True)
            try:
                cursor.execute("SELECT password FROM users WHERE id=%s", (session["user_id"],))
                row = cursor.fetchone()
                valid = False
                if row:
                    try: valid = check_password_hash(row["password"] or "", current)
                    except (ValueError, TypeError): valid = False
                    if not valid and row["password"] == current: valid = True
                if not valid:
                    flash("Your current password is incorrect.", "error")
                else:
                    cursor.execute("UPDATE users SET password=%s WHERE id=%s",
                                   (generate_password_hash(new), session["user_id"]))
                    db.commit()
                    flash("Your password has been changed.", "success")
                    return redirect(url_for("change_password"))
            finally:
                close_db(db, cursor)
    return render_template("change_password.html")


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        # Always keep the response generic so the route does not reveal registered emails.
        generic = "If that email is registered, a password-reset link will be sent."
        db = get_db(); cursor = db.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id,email FROM users WHERE email=%s AND role IN ('student','company') LIMIT 1", (email,))
            user = cursor.fetchone()
            if user:
                raw_token = secrets.token_urlsafe(32)
                token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
                cursor.execute("DELETE FROM password_reset_tokens WHERE email=%s", (email,))
                cursor.execute(
                    "INSERT INTO password_reset_tokens(email,token_hash,expires_at) VALUES(%s,%s,%s)",
                    (email, token_hash, datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30))
                )
                db.commit()
                reset_url = url_for("reset_password", token=raw_token, _external=True)
                try:
                    send_password_reset_email(email, reset_url)
                except Exception:
                    app.logger.exception("Password reset email could not be sent")
                    flash("Email delivery is not configured or failed. Contact the site administrator to configure SMTP.", "error")
                    return render_template("forgot_password.html")
        finally:
            close_db(db, cursor)
        flash(generic, "success")
        return redirect(url_for("login"))
    return render_template("forgot_password.html")


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT email FROM password_reset_tokens WHERE token_hash=%s AND expires_at > UTC_TIMESTAMP() LIMIT 1",
            (token_hash,)
        )
        token_row = cursor.fetchone()
        if not token_row:
            flash("This password-reset link is invalid or expired. Request a new one.", "error")
            return redirect(url_for("forgot_password"))
        if request.method == "POST":
            new = request.form.get("new_password", "")
            confirm = request.form.get("confirm_password", "")
            if len(new) < 8:
                flash("Password must contain at least 8 characters.", "error")
            elif new != confirm:
                flash("The passwords do not match.", "error")
            else:
                cursor.execute("UPDATE users SET password=%s WHERE email=%s",
                               (generate_password_hash(new), token_row["email"]))
                cursor.execute("DELETE FROM password_reset_tokens WHERE email=%s", (token_row["email"],))
                db.commit()
                flash("Password reset successful. Please sign in.", "success")
                return redirect(url_for("login"))
    finally:
        close_db(db, cursor)
    return render_template("reset_password.html")


@app.route("/student")
def student():
    if session.get("role") != "student":
        return redirect(url_for("login"))

    student_id = session["user_id"]
    page = max(request.args.get("page", 1, type=int), 1)
    per_page = 24
    search = request.args.get("search", "").strip()
    location = request.args.get("location", "").strip()
    skills = request.args.get("skills", "").strip()
    stipend = request.args.get("stipend", "").strip()
    duration = request.args.get("duration", "").strip()
    offset = (page - 1) * per_page

    conditions, params = ["COALESCE(cp.verification_status,'approved')='approved'"], []
    if search:
        conditions.append("(i.title LIKE %s OR i.skills LIKE %s OR COALESCE(cp.company_name,u.name) LIKE %s)")
        term = f"%{search}%"
        params.extend([term, term, term])
    if location:
        conditions.append("i.location LIKE %s")
        params.append(f"%{location}%")
    if skills:
        conditions.append("i.skills LIKE %s")
        params.append(f"%{skills}%")
    if stipend:
        conditions.append("i.stipend LIKE %s")
        params.append(f"%{stipend}%")
    if duration:
        conditions.append("i.duration LIKE %s")
        params.append(f"%{duration}%")
    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            f"""SELECT COUNT(*) AS total FROM internships i
                JOIN users u ON i.company_id=u.id
                LEFT JOIN company_profiles cp ON cp.user_id=u.id
                {where}""",
            params,
        )
        total = cursor.fetchone()["total"]
        cursor.execute(
            f"""SELECT i.*, COALESCE(cp.company_name,u.name) AS company_name,
                       cp.company_email, cp.contact_details, cp.website, cp.address, cp.photo_filename AS company_photo_filename,
                       a.status AS application_status
                FROM internships i
                JOIN users u ON i.company_id=u.id
                LEFT JOIN company_profiles cp ON cp.user_id=u.id
                LEFT JOIN applications a ON a.internship_id=i.id AND a.student_id=%s
                {where}
                ORDER BY i.created_at DESC, i.id DESC LIMIT %s OFFSET %s""",
            [student_id] + params + [per_page, offset],
        )
        internships = cursor.fetchall()
        cursor.execute("SELECT resume_filename FROM student_profiles WHERE user_id=%s", (student_id,))
        profile = cursor.fetchone() or {}
    finally:
        close_db(db, cursor)

    pages = max((total + per_page - 1) // per_page, 1)
    return render_template(
        "student_dashboard.html", internships=internships, page=page, pages=pages,
        search=search, location=location, skills=skills, stipend=stipend,
        duration=duration, total=total, profile=profile,
    )


@app.route("/profile", methods=["GET", "POST"])
def student_profile():
    if session.get("role") != "student":
        if session.get("role") == "company":
            return redirect(url_for("company_profile"))
        return redirect(url_for("login"))
    user_id = session["user_id"]
    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        name = " ".join(part for part in (first_name, last_name) if part).strip()
        if not name:
            name = request.form.get("name", "").strip()  # Backward compatibility with older profile forms.
        phone = request.form.get("phone", "").strip()
        age = request.form.get("age", "").strip()
        if age and (not age.isdigit() or not 16 <= int(age) <= 100):
            flash("Enter a valid age between 16 and 100.", "error")
            return redirect(url_for("student_profile"))
        address = request.form.get("address", "").strip()
        education = request.form.get("education", "").strip()
        headline = request.form.get("headline", "").strip()
        skills = request.form.get("skills", "").strip()
        summary = request.form.get("summary", "").strip()
        work_entries = [item.strip() for item in request.form.getlist("work_history") if item.strip()]
        work_history = "\n\n".join(work_entries)
        country = request.form.get("country", "India").strip()[:100] or "India"
        city = request.form.get("city", "").strip()[:150]
        try:
            linkedin_url = clean_profile_url(request.form.get("linkedin_url", ""))
            github_url = clean_profile_url(request.form.get("github_url", ""))
            portfolio_url = clean_profile_url(request.form.get("portfolio_url", ""))
            photo_filename, saved_photo = save_profile_photo(request.files.get("photo"), user_id, "student")
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("student_profile"))
        if not name:
            if saved_photo and saved_photo.exists(): saved_photo.unlink()
            flash("Your name is required.", "error")
            return redirect(url_for("student_profile"))
        upload = request.files.get("resume")
        new_resume = None
        saved_resume = None
        if upload and upload.filename:
            safe_original = secure_filename(upload.filename)
            if not safe_original or not allowed_resume(safe_original):
                if saved_photo and saved_photo.exists(): saved_photo.unlink()
                flash("Resume must be a PDF, DOC or DOCX file.", "error")
                return redirect(url_for("student_profile"))
            extension = safe_original.rsplit(".", 1)[1].lower()
            new_resume = f"student_{user_id}_{secrets.token_hex(16)}.{extension}"
            saved_resume = Path(app.config["UPLOAD_FOLDER"]) / new_resume
            upload.save(saved_resume)

        db = get_db()
        cursor = db.cursor(dictionary=True)
        old_resume = old_photo = None
        try:
            cursor.execute("SELECT resume_filename,photo_filename FROM student_profiles WHERE user_id=%s", (user_id,))
            existing = cursor.fetchone() or {}
            old_resume, old_photo = existing.get("resume_filename"), existing.get("photo_filename")
            cursor.execute("UPDATE users SET name=%s WHERE id=%s AND role='student'", (name, user_id))
            cursor.execute(
                """INSERT INTO student_profiles
                   (user_id,phone,education,headline,skills,summary,work_history,linkedin_url,github_url,portfolio_url,resume_filename,photo_filename,country,city,age,address)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON DUPLICATE KEY UPDATE phone=VALUES(phone),education=VALUES(education),headline=VALUES(headline),
                     skills=VALUES(skills),summary=VALUES(summary),work_history=VALUES(work_history),
                     linkedin_url=VALUES(linkedin_url),github_url=VALUES(github_url),portfolio_url=VALUES(portfolio_url),
                     resume_filename=COALESCE(VALUES(resume_filename),resume_filename),
                     photo_filename=COALESCE(VALUES(photo_filename),photo_filename),
                     country=VALUES(country),city=VALUES(city),age=VALUES(age),address=VALUES(address)
                """,
                (user_id, phone, education, headline, skills, summary, work_history, linkedin_url, github_url, portfolio_url, new_resume, photo_filename, country, city, int(age) if age else None, address or None),
            )
            db.commit()
            session["name"] = name
            if new_resume and old_resume and old_resume != new_resume:
                check_cursor = db.cursor()
                check_cursor.execute("SELECT COUNT(*) FROM applications WHERE resume_filename=%s", (old_resume,))
                still_attached = check_cursor.fetchone()[0] > 0
                check_cursor.close()
                if not still_attached:
                    old_path = Path(app.config["UPLOAD_FOLDER"]) / old_resume
                    if old_path.exists(): old_path.unlink()
            if photo_filename and old_photo and old_photo != photo_filename:
                old_path = Path(app.config["PROFILE_PHOTO_FOLDER"]) / old_photo
                if old_path.exists(): old_path.unlink()
            flash("Your student profile has been saved.", "success")
            return redirect(url_for("student_profile"))
        except mysql.connector.Error:
            db.rollback()
            for path in (saved_photo, saved_resume):
                if path and path.exists(): path.unlink()
            app.logger.exception("Could not save student profile")
            flash("Could not save the profile. Please run the updated database migration.", "error")
        finally:
            close_db(db, cursor)

    profile = query_student_profile(user_id) or {}
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT name,email FROM users WHERE id=%s", (user_id,))
        account = cursor.fetchone() or {}
    finally:
        close_db(db, cursor)
    existing_name = (account.get("name") or session.get("name", "")).strip()
    name_parts = existing_name.rsplit(" ", 1) if existing_name else []
    first_name = name_parts[0] if name_parts else ""
    last_name = name_parts[1] if len(name_parts) > 1 else ""
    raw_work_history = profile.get("work_history") or ""
    work_entries = [part for part in raw_work_history.split("\n\n") if part.strip()] or [""]
    return render_template("student_profile.html", profile=profile, account=account,
                           first_name=first_name, last_name=last_name, work_entries=work_entries)


@app.route("/company/profile", methods=["GET", "POST"])
def company_profile():
    if session.get("role") != "company":
        return redirect(url_for("login"))
    user_id = session["user_id"]
    if request.method == "POST":
        company_name = request.form.get("company_name", "").strip()
        headline = request.form.get("headline", "").strip()
        summary = request.form.get("summary", "").strip()
        specialties = request.form.get("specialties", "").strip()
        company_email = request.form.get("company_email", "").strip()
        contact_details = request.form.get("contact_details", "").strip()
        website = request.form.get("website", "").strip()
        address = request.form.get("address", "").strip()
        country = request.form.get("country", "India").strip()[:100] or "India"
        city = request.form.get("city", "").strip()[:150]
        try:
            website = clean_profile_url(website)
            linkedin_url = clean_profile_url(request.form.get("linkedin_url", ""))
            github_url = clean_profile_url(request.form.get("github_url", ""))
            photo_filename, saved_photo = save_profile_photo(request.files.get("photo"), user_id, "company")
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("company_profile"))
        if not company_name:
            if saved_photo and saved_photo.exists(): saved_photo.unlink()
            flash("Company name is required.", "error")
            return redirect(url_for("company_profile"))
        db = get_db()
        cursor = db.cursor(dictionary=True)
        old_photo = None
        try:
            cursor.execute("SELECT photo_filename FROM company_profiles WHERE user_id=%s", (user_id,))
            existing = cursor.fetchone() or {}
            old_photo = existing.get("photo_filename")
            cursor.execute(
                """INSERT INTO company_profiles
                   (user_id,company_name,contact_details,company_email,website,address,headline,summary,specialties,linkedin_url,github_url,photo_filename,verification_status,country,city)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'pending',%s,%s)
                   ON DUPLICATE KEY UPDATE company_name=VALUES(company_name),contact_details=VALUES(contact_details),
                     company_email=VALUES(company_email),website=VALUES(website),address=VALUES(address),
                     headline=VALUES(headline),summary=VALUES(summary),specialties=VALUES(specialties),
                     linkedin_url=VALUES(linkedin_url),github_url=VALUES(github_url),
                     photo_filename=COALESCE(VALUES(photo_filename),photo_filename),
                     country=VALUES(country),city=VALUES(city),
                     verification_note=IF(verification_status='rejected',NULL,verification_note),
                     verification_status=IF(verification_status='rejected','pending',verification_status)
                """,
                (user_id, company_name, contact_details, company_email, website, address, headline, summary, specialties, linkedin_url, github_url, photo_filename, country, city),
            )
            cursor.execute("UPDATE users SET name=%s WHERE id=%s AND role='company'", (company_name, user_id))
            db.commit()
            session["name"] = company_name
            if photo_filename and old_photo and old_photo != photo_filename:
                old_path = Path(app.config["PROFILE_PHOTO_FOLDER"]) / old_photo
                if old_path.exists(): old_path.unlink()
            flash("Company profile updated successfully.", "success")
            return redirect(url_for("company_profile"))
        except mysql.connector.Error:
            db.rollback()
            if saved_photo and saved_photo.exists(): saved_photo.unlink()
            app.logger.exception("Could not save company profile")
            flash("Could not save the company profile. Please run the updated database migration.", "error")
        finally:
            close_db(db, cursor)
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM company_profiles WHERE user_id=%s LIMIT 1", (user_id,))
        profile = cursor.fetchone() or {}
        cursor.execute("SELECT email FROM users WHERE id=%s", (user_id,))
        account = cursor.fetchone() or {}
    finally:
        close_db(db, cursor)
    return render_template("company_profile.html", profile=profile, account=account)


@app.route("/my-profile-photo")
def my_profile_photo():
    role = session.get("role")
    if role not in ("student", "company"):
        abort(404)
    table = "student_profiles" if role == "student" else "company_profiles"
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(f"SELECT photo_filename FROM {table} WHERE user_id=%s LIMIT 1", (session["user_id"],))
        row = cursor.fetchone()
    finally:
        close_db(db, cursor)
    if not row or not row[0]:
        abort(404)
    path = Path(app.config["PROFILE_PHOTO_FOLDER"]) / row[0]
    if not path.is_file():
        abort(404)
    return send_file(path, conditional=True)


@app.route("/company-photo/<int:company_id>")
def company_photo(company_id):
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("SELECT photo_filename FROM company_profiles WHERE user_id=%s AND verification_status='approved' LIMIT 1", (company_id,))
        row = cursor.fetchone()
    finally:
        close_db(db, cursor)
    if not row or not row[0]: abort(404)
    path = Path(app.config["PROFILE_PHOTO_FOLDER"]) / row[0]
    if not path.is_file(): abort(404)
    return send_file(path, conditional=True)


@app.route("/application-photo/<int:application_id>")
def application_photo(application_id):
    if session.get("role") != "company":
        abort(404)
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(
            """SELECT sp.photo_filename,i.company_id FROM applications a
               JOIN internships i ON i.id=a.internship_id
               LEFT JOIN student_profiles sp ON sp.user_id=a.student_id
               WHERE a.id=%s LIMIT 1""", (application_id,)
        )
        row = cursor.fetchone()
    finally:
        close_db(db, cursor)
    if not row or row[1] != session["user_id"] or not row[0]: abort(404)
    path = Path(app.config["PROFILE_PHOTO_FOLDER"]) / row[0]
    if not path.is_file(): abort(404)
    return send_file(path, conditional=True)

@app.route("/my-resume")
def my_resume():
    if session.get("role") != "student":
        return redirect(url_for("login"))
    profile = query_student_profile(session["user_id"]) or {}
    filename = profile.get("resume_filename")
    if not filename:
        flash("Upload a resume to your profile first.", "info")
        return redirect(url_for("student_profile"))
    path = Path(app.config["UPLOAD_FOLDER"]) / filename
    if not path.is_file():
        flash("The resume file could not be found. Please upload it again.", "error")
        return redirect(url_for("student_profile"))
    return send_file(path, as_attachment=True, download_name="my_resume" + path.suffix)



@app.route("/internship/<int:internship_id>")
def internship_detail(internship_id):
    if session.get("role") != "student":
        return redirect(url_for("login"))
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT i.*, u.id AS company_id, COALESCE(cp.company_name,u.name) AS company_name,
                      cp.headline AS company_headline, cp.summary AS company_summary,
                      cp.specialties AS company_specialties, cp.company_email,
                      cp.contact_details AS company_contact, cp.website AS company_website,
                      cp.address AS company_address, cp.country AS company_country,
                      cp.city AS company_city, cp.linkedin_url AS company_linkedin,
                      cp.github_url AS company_github, cp.photo_filename AS company_photo_filename,
                      cp.verification_status, a.status AS application_status
               FROM internships i JOIN users u ON u.id=i.company_id
               LEFT JOIN company_profiles cp ON cp.user_id=u.id
               LEFT JOIN applications a ON a.internship_id=i.id AND a.student_id=%s
               WHERE i.id=%s LIMIT 1""",
            (session["user_id"], internship_id),
        )
        internship = cursor.fetchone()
    finally:
        close_db(db, cursor)
    if not internship or internship.get("verification_status", "approved") != "approved":
        abort(404)
    return render_template("internship_detail.html", internship=internship)


@app.route("/apply/<int:internship_id>", methods=["POST"])
def apply(internship_id):
    if session.get("role") != "student":
        return redirect(url_for("login"))
    student_id = session["user_id"]
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("SELECT id FROM internships WHERE id=%s", (internship_id,))
        if not cursor.fetchone():
            flash("This internship is no longer available.", "error")
            return redirect(url_for("student"))
        cursor.execute("SELECT resume_filename FROM student_profiles WHERE user_id=%s", (student_id,))
        profile = cursor.fetchone()
        resume_filename = profile[0] if profile else None
        cursor.execute(
            "INSERT INTO applications(student_id,internship_id,resume_filename) VALUES(%s,%s,%s)",
            (student_id, internship_id, resume_filename),
        )
        db.commit()
        flash(
            "Application submitted with your resume." if resume_filename
            else "Application submitted. You can upload a resume in My Profile for future applications.",
            "success",
        )
    except mysql.connector.Error as error:
        db.rollback()
        if getattr(error, "errno", None) == 1062:
            flash("You already applied for this internship.", "info")
        else:
            app.logger.exception("Application submission failed")
            flash("Could not submit the application. Please try again.", "error")
    finally:
        close_db(db, cursor)
    return redirect(url_for("student"))


@app.route("/my_applications")
def my_applications():
    if session.get("role") != "student":
        return redirect(url_for("login"))
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT a.id,a.status,a.applied_date,i.id AS internship_id,i.company_id,i.title,i.location,i.duration,i.stipend,
                      COALESCE(cp.company_name,u.name) AS company_name,a.resume_filename
               FROM applications a JOIN internships i ON a.internship_id=i.id
               JOIN users u ON i.company_id=u.id
               LEFT JOIN company_profiles cp ON cp.user_id=u.id
               WHERE a.student_id=%s ORDER BY a.applied_date DESC,a.id DESC""",
            (session["user_id"],),
        )
        applications = cursor.fetchall()
    finally:
        close_db(db, cursor)
    return render_template("student_applications.html", applications=applications)


@app.route("/notifications")
def notifications():
    if session.get("role") != "student":
        return redirect(url_for("login"))
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id,title,message,is_read,created_at FROM notifications WHERE user_id=%s ORDER BY created_at DESC,id DESC LIMIT 200",
            (session["user_id"],),
        )
        rows = cursor.fetchall()
        cursor.execute("UPDATE notifications SET is_read=1 WHERE user_id=%s AND is_read=0", (session["user_id"],))
        db.commit()
        for notification in rows:
            notification["is_read"] = 1
    finally:
        close_db(db, cursor)
    return render_template("student_notifications.html", notifications=rows)


@app.route("/company")
def company():
    if session.get("role") != "company":
        return redirect(url_for("login"))
    company_id = session["user_id"]
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT i.*,(SELECT COUNT(*) FROM applications a WHERE a.internship_id=i.id) AS applicant_count
               FROM internships i WHERE company_id=%s ORDER BY created_at DESC,id DESC""",
            (company_id,),
        )
        internships = cursor.fetchall()
        cursor.execute("SELECT * FROM company_profiles WHERE user_id=%s LIMIT 1", (company_id,))
        profile = cursor.fetchone()
    finally:
        close_db(db, cursor)
    return render_template("company_dashboard.html", internships=internships, profile=profile)


@app.route("/companies/<int:company_id>")
def public_company_profile(company_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT u.id,cp.company_name,cp.headline,cp.summary,cp.specialties,cp.company_email,cp.contact_details,
                      cp.website,cp.address,cp.country,cp.city,cp.linkedin_url,cp.github_url,cp.photo_filename,cp.verification_status
               FROM users u JOIN company_profiles cp ON cp.user_id=u.id
               WHERE u.id=%s AND u.role='company' LIMIT 1""", (company_id,)
        )
        profile = cursor.fetchone()
        if not profile or profile.get("verification_status") != "approved":
            abort(404)
        cursor.execute(
            """SELECT id,title,description,skills,location,duration,stipend,created_at
               FROM internships WHERE company_id=%s ORDER BY created_at DESC,id DESC""", (company_id,)
        )
        internships = cursor.fetchall()
    finally:
        close_db(db, cursor)
    return render_template("company_public_profile.html", profile=profile, internships=internships)


@app.route("/update_company_profile", methods=["POST"])
def update_company_profile():
    # Backward-compatible route for any page left open from the previous version.
    if session.get("role") != "company":
        return redirect(url_for("login"))
    flash("Please use the full Company Profile page to edit your details.", "info")
    return redirect(url_for("company_profile"))


@app.route("/add_internship", methods=["POST"])
def add_internship():
    if session.get("role") != "company":
        return redirect(url_for("login"))
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    skills = request.form.get("skills", "").strip()
    location = request.form.get("location", "").strip()
    duration = request.form.get("duration", "").strip()
    stipend = request.form.get("stipend", "").strip()
    if not title or not description:
        flash("Internship title and description are required.", "error")
        return redirect(url_for("company"))
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT verification_status FROM company_profiles WHERE user_id=%s", (session["user_id"],))
        profile = cursor.fetchone()
        if not profile or profile["verification_status"] != "approved":
            flash("Your company must be approved by an administrator before you can publish internships.", "error")
            return redirect(url_for("company"))
        cursor.execute(
            "INSERT INTO internships(company_id,title,description,skills,location,duration,stipend) VALUES(%s,%s,%s,%s,%s,%s,%s)",
            (session["user_id"], title, description, skills, location, duration, stipend),
        )
        db.commit()
        flash("Internship published successfully.", "success")
    except mysql.connector.Error:
        db.rollback()
        app.logger.exception("Could not add internship")
        flash("Could not publish the internship.", "error")
    finally:
        close_db(db, cursor)
    return redirect(url_for("company"))


@app.route("/delete_internship/<int:internship_id>", methods=["POST"])
def delete_internship(internship_id):
    if session.get("role") != "company":
        return redirect(url_for("login"))
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("DELETE FROM internships WHERE id=%s AND company_id=%s", (internship_id, session["user_id"]))
        db.commit()
        flash("Internship deleted.", "success" if cursor.rowcount else "Internship not found.")
    finally:
        close_db(db, cursor)
    return redirect(url_for("company"))


@app.route("/applications")
def applications():
    if session.get("role") != "company":
        return redirect(url_for("login"))
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        # Opening the company applications workspace records that pending profiles were viewed.
        cursor.execute(
            """UPDATE applications a JOIN internships i ON i.id=a.internship_id
               SET a.status='Viewed' WHERE i.company_id=%s AND a.status='Pending'""",
            (session["user_id"],),
        )
        db.commit()
        cursor.execute(
            """SELECT a.id,a.student_id,a.resume_filename,u.name AS student_name,u.email,
                      i.title,a.status,a.applied_date,sp.phone,sp.education,sp.age,sp.address,sp.city,sp.country,sp.headline,sp.skills AS student_skills,
                      sp.summary AS student_summary,sp.work_history,sp.linkedin_url,sp.github_url,sp.portfolio_url,
                      sp.photo_filename,sp.resume_filename AS current_resume
               FROM applications a JOIN users u ON a.student_id=u.id
               JOIN internships i ON a.internship_id=i.id
               LEFT JOIN student_profiles sp ON sp.user_id=u.id
               WHERE i.company_id=%s ORDER BY a.applied_date DESC,a.id DESC""",
            (session["user_id"],),
        )
        application_rows = cursor.fetchall()
    finally:
        close_db(db, cursor)
    return render_template("internships.html", applications=application_rows)



@app.route("/applications/<int:application_id>")
def applicant_detail(application_id):
    if session.get("role") != "company":
        return redirect(url_for("login"))
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT a.id,a.student_id,a.resume_filename,a.status,a.applied_date,
                      u.name AS student_name,u.email,sp.phone,sp.education,sp.age,sp.address,
                      sp.city,sp.country,sp.headline,sp.skills AS student_skills,
                      sp.summary AS student_summary,sp.work_history,sp.linkedin_url,
                      sp.github_url,sp.portfolio_url,sp.photo_filename,
                      i.id AS internship_id,i.title AS internship_title,i.company_id
               FROM applications a JOIN users u ON u.id=a.student_id
               JOIN internships i ON i.id=a.internship_id
               LEFT JOIN student_profiles sp ON sp.user_id=u.id
               WHERE a.id=%s AND i.company_id=%s LIMIT 1""",
            (application_id, session["user_id"]),
        )
        applicant = cursor.fetchone()
    finally:
        close_db(db, cursor)
    if not applicant:
        abort(404)
    return render_template("applicant_detail.html", applicant=applicant)


@app.route("/update_status/<int:application_id>/<status>", methods=["POST"])
def update_status(application_id, status):
    if session.get("role") != "company":
        return redirect(url_for("login"))
    if status not in ("Viewed", "Selected", "Rejected", "Pending"):
        abort(400)
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT a.status,a.student_id,i.title FROM applications a
               JOIN internships i ON i.id=a.internship_id
               WHERE a.id=%s AND i.company_id=%s LIMIT 1""",
            (application_id, session["user_id"]),
        )
        row = cursor.fetchone()
        if not row:
            flash("Application not found for your company.", "error")
            return redirect(url_for("applications"))
        old_status = row["status"]
        cursor.execute("UPDATE applications SET status=%s WHERE id=%s", (status, application_id))
        if old_status != status:
            title = "Application status updated"
            message = f"Your application for '{row['title']}' is now {status.lower()}."
            cursor.execute(
                "INSERT INTO notifications(user_id,title,message,application_id) VALUES(%s,%s,%s,%s)",
                (row["student_id"], title, message, application_id),
            )
        db.commit()
        flash(f"Application marked as {status}.", "success")
    except mysql.connector.Error:
        db.rollback()
        app.logger.exception("Could not update application status")
        flash("Could not update the application status.", "error")
    finally:
        close_db(db, cursor)
    return redirect(url_for("applications"))


@app.route("/application-resume/<int:application_id>")
def application_resume(application_id):
    if session.get("role") != "company":
        return redirect(url_for("login"))
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT a.student_id,a.resume_filename,i.company_id FROM applications a
               JOIN internships i ON i.id=a.internship_id WHERE a.id=%s LIMIT 1""",
            (application_id,),
        )
        row = cursor.fetchone()
    finally:
        close_db(db, cursor)
    if not row or row["company_id"] != session["user_id"]:
        abort(404)
    if not row["resume_filename"]:
        flash("No resume was attached to this application.", "info")
        return redirect(url_for("applications"))
    path = Path(app.config["UPLOAD_FOLDER"]) / row["resume_filename"]
    if not path.is_file():
        flash("The resume file is unavailable. Ask the student to upload it again for future applications.", "error")
        return redirect(url_for("applications"))
    return send_file(path, as_attachment=True, download_name=f"student_{row['student_id']}_resume{path.suffix}")


@app.route("/oauth/<provider>")
def oauth_start(provider):
    if provider != "google":
        abort(404)
    if not OAUTH_ENABLED.get(provider):
        flash(f"{provider.title()} sign-in is not configured yet. Add its client ID and secret to main_website/.env, then restart the website.", "info")
        return redirect(url_for("login"))
    role = request.args.get("role", "student").strip().lower()
    if role not in ("student", "company"):
        role = "student"
    session["oauth_signup_role"] = role
    client = oauth.create_client(provider)
    callback = url_for("oauth_callback", provider=provider, _external=True)
    return client.authorize_redirect(callback)


@app.route("/oauth/<provider>/callback")
def oauth_callback(provider):
    if provider != "google" or not OAUTH_ENABLED.get(provider):
        abort(404)
    selected_role = session.pop("oauth_signup_role", "student")
    client = oauth.create_client(provider)
    try:
        token = client.authorize_access_token()
        if provider in ("google", "linkedin"):
            identity = token.get("userinfo") or {}
            if not identity:
                response = client.get("userinfo")
                response.raise_for_status()
                identity = response.json()
            subject = str(identity.get("sub") or "")
            email = (identity.get("email") or "").strip().lower()
            email_verified = identity.get("email_verified") is True or str(identity.get("email_verified", "")).lower() == "true"
            display_name = (identity.get("name") or identity.get("given_name") or "").strip()
        else:
            user_response = client.get("user", headers={"Accept": "application/vnd.github+json"})
            user_response.raise_for_status()
            identity = user_response.json()
            subject = str(identity.get("id") or "")
            display_name = (identity.get("name") or identity.get("login") or "").strip()
            email = (identity.get("email") or "").strip().lower()
            email_verified = False
            email_response = client.get("user/emails", headers={"Accept": "application/vnd.github+json"})
            if email_response.status_code == 200:
                email_rows = email_response.json() or []
                verified_rows = [item for item in email_rows if item.get("verified") and item.get("email")]
                chosen = next((item for item in verified_rows if item.get("primary")), verified_rows[0] if verified_rows else None)
                if chosen:
                    email = chosen["email"].strip().lower()
                    email_verified = True

        if not subject or not email or not email_verified:
            flash("The provider did not return a verified email address. Please use email/password registration or verify your email with the provider.", "error")
            return redirect(url_for("login"))

        db = get_db()
        cursor = db.cursor(dictionary=True)
        try:
            cursor.execute(
                """SELECT u.* FROM oauth_accounts oa JOIN users u ON u.id=oa.user_id
                   WHERE oa.provider=%s AND oa.provider_subject=%s LIMIT 1""", (provider, subject)
            )
            user = cursor.fetchone()
            if user and user["role"] == "admin":
                flash("Administrator accounts must sign in through the separate admin website.", "error")
                return redirect(url_for("login"))

            if not user:
                cursor.execute("SELECT * FROM users WHERE email=%s LIMIT 1", (email,))
                user = cursor.fetchone()
                if user and user["role"] == "admin":
                    flash("Administrator accounts must sign in through the separate admin website.", "error")
                    return redirect(url_for("login"))
                if not user:
                    display_name = display_name or email.split("@", 1)[0]
                    random_password = generate_password_hash(secrets.token_urlsafe(48))
                    cursor.execute(
                        "INSERT INTO users(name,email,password,role) VALUES(%s,%s,%s,%s)",
                        (display_name[:255], email, random_password, selected_role),
                    )
                    user_id = cursor.lastrowid
                    if selected_role == "company":
                        cursor.execute(
                            "INSERT INTO company_profiles(user_id,company_name,company_email,verification_status) VALUES(%s,%s,%s,'pending')",
                            (user_id, display_name[:500], email),
                        )
                    else:
                        cursor.execute("INSERT INTO student_profiles(user_id) VALUES(%s)", (user_id,))
                    cursor.execute("SELECT * FROM users WHERE id=%s", (user_id,))
                    user = cursor.fetchone()

            # Link only one identity from each provider to an account. Do not silently
            # replace an already-linked provider identity with a different one.
            cursor.execute(
                "SELECT provider_subject FROM oauth_accounts WHERE user_id=%s AND provider=%s LIMIT 1",
                (user["id"], provider),
            )
            linked_identity = cursor.fetchone()
            if linked_identity and linked_identity["provider_subject"] != subject:
                db.rollback()
                flash(f"A different {provider.title()} account is already linked to this email. Sign in using the linked account.", "error")
                return redirect(url_for("login"))
            if not linked_identity:
                cursor.execute(
                    """INSERT INTO oauth_accounts(user_id,provider,provider_subject,provider_email)
                       VALUES(%s,%s,%s,%s)""",
                    (user["id"], provider, subject, email),
                )
            db.commit()
        except mysql.connector.Error:
            db.rollback()
            app.logger.exception("OAuth account sign-in could not be completed")
            flash("Sign-in could not be completed. If you already have an account, try your existing sign-in method or contact the site administrator.", "error")
            return redirect(url_for("login"))
        finally:
            close_db(db, cursor)

        set_logged_in_user(user)
        flash(f"Signed in with {provider.title()} successfully.", "success")
        return redirect(url_for("company" if user["role"] == "company" else "student"))
    except Exception:
        app.logger.exception("OAuth callback failed for provider %s", provider)
        flash(f"Could not sign in with {provider.title()}. Check provider settings and try again.", "error")
        return redirect(url_for("login"))


@app.route("/admin")
def admin():
    return redirect(f"{ADMIN_PORTAL_URL}/login")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=os.environ.get("FLASK_DEBUG", "1") == "1")
