import os
from flask import Flask, render_template, request, redirect, session, flash
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-development-key-change-before-deployment")

# ============================================================
# MYSQL CONNECTION
# ============================================================
# Put your real MySQL root password below.
# Example: password="MyPassword123"
DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "internship_management"),
}

def get_db():
    return mysql.connector.connect(**DB_CONFIG)

def close_db(db, cursor):
    try:
        cursor.close()
    finally:
        db.close()


# ============================================================
# HOME
# ============================================================
@app.route("/")
def index():
    return render_template("index.html")


# ============================================================
# REGISTER
# ============================================================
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

        if len(password) < 6:
            flash("Password must contain at least 6 characters.", "error")
            return render_template("register.html")

        if role not in ("student", "company"):
            flash("Invalid account type.", "error")
            return render_template("register.html")

        db = get_db()
        cursor = db.cursor()

        try:
            # Never store plain-text passwords.
            password_hash = generate_password_hash(password)

            cursor.execute(
                """
                INSERT INTO users(name, email, password, role)
                VALUES(%s, %s, %s, %s)
                """,
                (name, email, password_hash, role)
            )
            user_id = cursor.lastrowid

            # A company's profile name starts with the exact registered name.
            if role == "company":
                cursor.execute(
                    """
                    INSERT INTO company_profiles
                    (user_id, company_name, company_email)
                    VALUES(%s, %s, %s)
                    """,
                    (user_id, name, email)
                )

            db.commit()
            flash("Registration successful. You can now log in.", "success")
            return redirect("/login")

        except mysql.connector.Error as e:
            db.rollback()
            if getattr(e, "errno", None) == 1062:
                flash("That email address is already registered.", "error")
            else:
                flash(f"Registration failed: {e}", "error")
        finally:
            close_db(db, cursor)

    return render_template("register.html")


# ============================================================
# LOGIN
# ============================================================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        cursor = db.cursor(dictionary=True)

        cursor.execute("SELECT * FROM users WHERE email=%s LIMIT 1", (email,))
        user = cursor.fetchone()

        valid = False
        if user:
            stored = user["password"] or ""
            # New accounts use Werkzeug hashes.
            try:
                valid = check_password_hash(stored, password)
            except (ValueError, TypeError):
                valid = False

            # Backward compatibility for old accounts created before hashing.
            # A successful legacy login is immediately upgraded to a hash.
            if not valid and stored == password:
                valid = True
                new_hash = generate_password_hash(password)
                cursor.execute(
                    "UPDATE users SET password=%s WHERE id=%s",
                    (new_hash, user["id"])
                )
                db.commit()

        cursor.close()
        db.close()

        if not valid:
            flash("Invalid email or password.", "error")
            return render_template("login.html")

        session.clear()
        session["user_id"] = user["id"]
        session["name"] = user["name"]
        session["role"] = user["role"]

        if user["role"] == "student":
            return redirect("/student")
        if user["role"] == "company":
            return redirect("/company")
        return redirect("/admin")

    return render_template("login.html")


# ============================================================
# STUDENT DASHBOARD
# ============================================================
@app.route("/student")
def student():
    if session.get("role") != "student":
        return redirect("/login")

    student_id = session["user_id"]
    db = get_db()
    cursor = db.cursor(dictionary=True)

    # Pagination prevents a huge database from being loaded into one page.
    page = max(request.args.get("page", 1, type=int), 1)
    per_page = 24
    search = request.args.get("search", "").strip()
    offset = (page - 1) * per_page

    where = ""
    params = []
    if search:
        where = """
            WHERE internships.title LIKE %s
               OR internships.skills LIKE %s
               OR internships.location LIKE %s
               OR COALESCE(company_profiles.company_name, users.name) LIKE %s
        """
        term = f"%{search}%"
        params = [term, term, term, term]

    count_sql = f"""
        SELECT COUNT(*) AS total
        FROM internships
        JOIN users ON internships.company_id = users.id
        LEFT JOIN company_profiles ON company_profiles.user_id = users.id
        {where}
    """
    cursor.execute(count_sql, params)
    total = cursor.fetchone()["total"]

    query = f"""
        SELECT
            internships.*,
            COALESCE(company_profiles.company_name, users.name) AS company_name,
            company_profiles.company_email,
            company_profiles.contact_details,
            company_profiles.website,
            company_profiles.address,
            applications.status AS application_status
        FROM internships
        JOIN users ON internships.company_id = users.id
        LEFT JOIN company_profiles ON company_profiles.user_id = users.id
        LEFT JOIN applications
            ON applications.internship_id = internships.id
           AND applications.student_id = %s
        {where}
        ORDER BY internships.created_at DESC, internships.id DESC
        LIMIT %s OFFSET %s
    """
    query_params = [student_id] + params + [per_page, offset]
    cursor.execute(query, query_params)
    internships = cursor.fetchall()

    cursor.close()
    db.close()

    pages = max((total + per_page - 1) // per_page, 1)

    return render_template(
        "student_dashboard.html",
        internships=internships,
        page=page,
        pages=pages,
        search=search,
        total=total
    )


# ============================================================
# APPLY
# ============================================================
@app.route("/apply/<int:internship_id>", methods=["POST", "GET"])
def apply(internship_id):
    if session.get("role") != "student":
        return redirect("/login")

    student_id = session["user_id"]
    db = get_db()
    cursor = db.cursor()

    try:
        cursor.execute(
            """
            SELECT id FROM applications
            WHERE student_id=%s AND internship_id=%s
            """,
            (student_id, internship_id)
        )
        existing = cursor.fetchone()

        if existing:
            flash("You already applied for this internship.", "info")
        else:
            cursor.execute(
                """
                INSERT INTO applications(student_id, internship_id)
                VALUES(%s, %s)
                """,
                (student_id, internship_id)
            )
            db.commit()
            flash("Application submitted successfully.", "success")
    except mysql.connector.Error as e:
        db.rollback()
        flash(f"Could not submit application: {e}", "error")
    finally:
        close_db(db, cursor)

    return redirect("/student")


# ============================================================
# STUDENT APPLICATION STATUS
# ============================================================
@app.route("/my_applications")
def my_applications():
    if session.get("role") != "student":
        return redirect("/login")

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT
            applications.id,
            applications.status,
            applications.applied_date,
            internships.title,
            internships.location,
            internships.duration,
            internships.stipend,
            COALESCE(company_profiles.company_name, users.name) AS company_name
        FROM applications
        JOIN internships ON applications.internship_id = internships.id
        JOIN users ON internships.company_id = users.id
        LEFT JOIN company_profiles ON company_profiles.user_id = users.id
        WHERE applications.student_id=%s
        ORDER BY applications.applied_date DESC, applications.id DESC
        """,
        (session["user_id"],)
    )
    applications = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template("student_applications.html", applications=applications)


# ============================================================
# COMPANY DASHBOARD
# ============================================================
@app.route("/company")
def company():
    if session.get("role") != "company":
        return redirect("/login")

    company_id = session["user_id"]
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT
            internships.*,
            (
                SELECT COUNT(*)
                FROM applications
                WHERE applications.internship_id = internships.id
            ) AS applicant_count
        FROM internships
        WHERE company_id=%s
        ORDER BY created_at DESC, id DESC
        """,
        (company_id,)
    )
    internships = cursor.fetchall()

    cursor.execute(
        """
        SELECT * FROM company_profiles
        WHERE user_id=%s
        LIMIT 1
        """,
        (company_id,)
    )
    profile = cursor.fetchone()

    cursor.close()
    db.close()

    return render_template(
        "company_dashboard.html",
        internships=internships,
        profile=profile
    )


# ============================================================
# COMPANY PROFILE
# ============================================================
@app.route("/update_company_profile", methods=["POST"])
def update_company_profile():
    if session.get("role") != "company":
        return redirect("/login")

    company_name = request.form.get("company_name", "").strip()
    contact_details = request.form.get("contact_details", "").strip()
    company_email = request.form.get("company_email", "").strip()
    website = request.form.get("website", "").strip()
    address = request.form.get("address", "").strip()

    if not company_name:
        flash("Company name is required.", "error")
        return redirect("/company")

    db = get_db()
    cursor = db.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO company_profiles
            (user_id, company_name, contact_details, company_email, website, address)
            VALUES(%s,%s,%s,%s,%s,%s)
            ON DUPLICATE KEY UPDATE
                company_name=VALUES(company_name),
                contact_details=VALUES(contact_details),
                company_email=VALUES(company_email),
                website=VALUES(website),
                address=VALUES(address)
            """,
            (
                session["user_id"],
                company_name,
                contact_details,
                company_email,
                website,
                address
            )
        )
        # Keep the account display name synchronized with the exact company name.
        cursor.execute(
            "UPDATE users SET name=%s WHERE id=%s",
            (company_name, session["user_id"])
        )
        db.commit()
        session["name"] = company_name
        flash("Company profile updated.", "success")
    except mysql.connector.Error as e:
        db.rollback()
        flash(f"Could not update profile: {e}", "error")
    finally:
        close_db(db, cursor)

    return redirect("/company")


# ============================================================
# ADD UNLIMITED INTERNSHIPS
# ============================================================
@app.route("/add_internship", methods=["POST"])
def add_internship():
    if session.get("role") != "company":
        return redirect("/login")

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    skills = request.form.get("skills", "").strip()
    location = request.form.get("location", "").strip()
    duration = request.form.get("duration", "").strip()
    stipend = request.form.get("stipend", "").strip()

    if not title or not description:
        flash("Internship title and description are required.", "error")
        return redirect("/company")

    db = get_db()
    cursor = db.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO internships
            (company_id, title, description, skills, location, duration, stipend)
            VALUES(%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                session["user_id"],
                title,
                description,
                skills,
                location,
                duration,
                stipend
            )
        )
        db.commit()
        flash("Internship added successfully.", "success")
    except mysql.connector.Error as e:
        db.rollback()
        flash(f"Could not add internship: {e}", "error")
    finally:
        close_db(db, cursor)

    return redirect("/company")


# ============================================================
# DELETE AN INTERNSHIP OWNED BY THE COMPANY
# ============================================================
@app.route("/delete_internship/<int:internship_id>", methods=["POST"])
def delete_internship(internship_id):
    if session.get("role") != "company":
        return redirect("/login")

    db = get_db()
    cursor = db.cursor()

    try:
        cursor.execute(
            """
            DELETE FROM internships
            WHERE id=%s AND company_id=%s
            """,
            (internship_id, session["user_id"])
        )
        db.commit()
        flash("Internship deleted.", "success")
    except mysql.connector.Error as e:
        db.rollback()
        flash(f"Could not delete internship: {e}", "error")
    finally:
        close_db(db, cursor)

    return redirect("/company")


# ============================================================
# COMPANY APPLICATIONS
# ============================================================
@app.route("/applications")
def applications():
    if session.get("role") != "company":
        return redirect("/login")

    company_id = session["user_id"]
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT
            applications.id,
            users.name AS student_name,
            users.email,
            internships.title,
            applications.status,
            applications.applied_date
        FROM applications
        JOIN users ON applications.student_id = users.id
        JOIN internships ON applications.internship_id = internships.id
        WHERE internships.company_id=%s
        ORDER BY applications.applied_date DESC, applications.id DESC
        """,
        (company_id,)
    )
    application_rows = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template("internships.html", applications=application_rows)


# ============================================================
# UPDATE APPLICATION STATUS
# ============================================================
@app.route("/update_status/<int:application_id>/<status>")
def update_status(application_id, status):
    if session.get("role") != "company":
        return redirect("/login")

    if status not in ("Selected", "Rejected", "Pending"):
        return redirect("/applications")

    db = get_db()
    cursor = db.cursor()

    try:
        # The company can ONLY change applications belonging to its own internships.
        cursor.execute(
            """
            UPDATE applications
            JOIN internships
                ON applications.internship_id = internships.id
            SET applications.status=%s
            WHERE applications.id=%s
              AND internships.company_id=%s
            """,
            (status, application_id, session["user_id"])
        )
        db.commit()
        flash(f"Application marked as {status}.", "success")
    except mysql.connector.Error as e:
        db.rollback()
        flash(f"Could not update application: {e}", "error")
    finally:
        close_db(db, cursor)

    return redirect("/applications")


# ============================================================
# ADMIN DASHBOARD
# ============================================================
@app.route("/admin")
def admin():
    if session.get("role") != "admin":
        return redirect("/login")

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) AS total FROM users WHERE role='student'")
    student_count = cursor.fetchone()["total"]

    cursor.execute("SELECT COUNT(*) AS total FROM users WHERE role='company'")
    company_count = cursor.fetchone()["total"]

    cursor.execute("SELECT COUNT(*) AS total FROM internships")
    internship_count = cursor.fetchone()["total"]

    cursor.execute("SELECT COUNT(*) AS total FROM applications")
    application_count = cursor.fetchone()["total"]

    cursor.execute(
        """
        SELECT id, name, email, role, created_at
        FROM users
        ORDER BY id DESC
        LIMIT 100
        """
    )
    users = cursor.fetchall()

    cursor.execute(
        """
        SELECT
            internships.id,
            internships.title,
            internships.location,
            internships.duration,
            internships.stipend,
            COALESCE(company_profiles.company_name, users.name) AS company_name
        FROM internships
        JOIN users ON internships.company_id = users.id
        LEFT JOIN company_profiles ON company_profiles.user_id = users.id
        ORDER BY internships.id DESC
        LIMIT 100
        """
    )
    internships = cursor.fetchall()

    cursor.execute(
        """
        SELECT
            applications.id,
            students.name AS student_name,
            companies.name AS company_name,
            internships.title,
            applications.status,
            applications.applied_date
        FROM applications
        JOIN users AS students ON applications.student_id = students.id
        JOIN internships ON applications.internship_id = internships.id
        JOIN users AS companies ON internships.company_id = companies.id
        ORDER BY applications.id DESC
        LIMIT 100
        """
    )
    applications = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "admin_dashboard.html",
        users=users,
        internships=internships,
        applications=applications,
        student_count=student_count,
        company_count=company_count,
        internship_count=internship_count,
        application_count=application_count
    )


# ============================================================
# LOGOUT
# ============================================================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


if __name__ == "__main__":
    app.run(debug=True)
