# Online Internship Management System — Two-Portal Edition

A Flask + MySQL final-year project with a student/company website and a separate administrator website. The two portals use the same MySQL database.

## Features in this version

- LinkedIn-inspired sectioned profile editor for students and companies, with a left-side menu and separate cards for basic information, experience, skills, social links, summary, contacts and resume/company links. Supports photo previews and multiple student experience/project entries.
- Editable student profile with name, age, qualification, skills, full address, phone/contact details, professional summary and resume upload (PDF/DOC/DOCX, max 10 MB).
- Editable company profile with logo/photo, strong headline, company summary, expertise, profile country/city, contact details, website, office address, and LinkedIn/GitHub links.
- Google sign-in (only social sign-in option). Each provider can be enabled by configuring its OAuth client credentials in the main website's `.env`. Verified provider email addresses are required; administrator accounts remain restricted to the separate admin portal.
- Company reviewers can view the photo, headline, summary, work/project history, skills, contact information, and professional links provided by applicants.
- Resume is attached automatically to applications submitted after the resume has been uploaded. Companies can download the resume only for applications to their own internships.
- Students can search internship postings by keyword/company, location, skills, stipend text, and duration text. These filters use the company's internship listing, not the student's home location.
- Students can track applications through Viewed, Selected, Rejected and Pending states, with an application progress indicator and in-site notifications.
- Company profiles are pending verification when a new account is created. Admins approve or reject them from the separate admin portal. Only approved companies can publish new internships.
- Admin portal for user, internship and application monitoring plus company verification.
- Password hashing, role checks on protected routes, parameterized SQL, upload extension checks, a 10 MB upload limit, and secret configuration through `.env`/environment variables.
- Charcoal Black (#171717), Aurora Green (#39C95A) and Crimson Red (#A31C1B) visual theme.

## Important: preserve your current database

This update adds professional-profile fields, OAuth identity records, notification, application-resume, and company-verification fields. **Do not drop the database or run DROP TABLE commands.**

### If you are updating your existing project/database

1. Make a backup of `internship_management` first.
2. Open MySQL Workbench or the MySQL command line.
3. If you have **not** run `main_website/upgrade_features.sql` for an earlier version of this project, run it once. If you already ran it for the previous ZIP, skip this step; do not rerun a one-time migration unnecessarily.
4. Run `main_website/upgrade_profile_layout.sql` to add profile country/city fields, then run the updated `main_website/upgrade_features.sql` to add student age/address and the Viewed application state. Back up the database first.
5. If a `.env` file does not exist inside `main_website` or `admin_website`, copy that folder's `.env.example` to `.env`. If `.env` already exists, keep it and add/update only the needed values. Do not put your MySQL password in code or share your `.env` file.
6. Install requirements and run both portals as described below.
7. For Google sign-in, create an OAuth app with the callback URLs listed in `main_website/.env.example`, then place that provider's client ID and secret in `main_website/.env`. Restart the main website. OAuth buttons without configured credentials will show a setup message.

### If you are creating a brand-new database

Run `main_website/schema.sql` instead of `upgrade_features.sql`. Do not run the upgrade script after the new schema; its `ALTER TABLE ... ADD COLUMN` statements are intended to run once on an older database.

## Configure local MySQL (important)

The database password must be configured before starting either website. Do not edit Python source code to add the password. From the project root, run:

```powershell
py -m pip install -r requirements.txt
py setup_local.py
```

The setup tool asks for your MySQL password without displaying it, tests the connection, and then creates/updates `main_website/.env` and `admin_website/.env` with matching database settings and separate Flask secret keys. If the MySQL test fails, it does not change either `.env` file. The `.env` files are excluded by `.gitignore`; never share or commit them.

If you change your MySQL password later, run `py setup_local.py` again.

## Run the main website

After completing `py setup_local.py`, open a terminal. In PowerShell:

```powershell
cd C:\Users\Irfan\InternshipManagementSystem\main_website
py -m pip install -r requirements.txt
py app.py
```

Open `http://127.0.0.1:5000`.

## Run the admin website

Open a second PowerShell window:

```powershell
cd C:\Users\Irfan\InternshipManagementSystem\admin_website
py -m pip install -r requirements.txt
py app.py
```

Open `http://127.0.0.1:5001`.

If you have not created the admin login yet, run `py create_admin.py` from `admin_website`. At the first four prompts, enter the MySQL host/user/password/database. Only afterward enter the admin's name, email and password. The admin account is not created through public registration.

## Google sign-in setup
Google sign-in is optional. Create a Web application OAuth client in Google Cloud Console and add the client ID and secret to `main_website/.env`. Use this local callback URL: `http://127.0.0.1:5000/oauth/google/callback`. Only basic identity/email scopes are needed. Email/password login remains available if Google OAuth is not configured.

## Uploaded file storage note

Uploaded resumes are stored in `main_website/uploads/resumes`, and profile photos are stored in `main_website/uploads/profile_photos`. Back up this folder along with the database. On a cloud host, use persistent disk storage or object storage (such as S3-compatible storage) for resumes; a normal temporary web-service filesystem can be cleared during redeploys.

## Online deployment

A starter `render.yaml` is included for two separate web services. Before deploying:

1. Put this project in a private Git repository; `.gitignore` excludes `.env` and uploaded resumes.
2. Arrange an externally reachable MySQL database and run the schema/migration against it.
3. Deploy using the Render Blueprint and set `DB_HOST`, `DB_USER`, and `DB_PASSWORD` for both services. Set `DB_NAME` to `internship_management`.
4. Set `ADMIN_PORTAL_URL` on the main service to the deployed admin service URL. Configure persistent resume storage before accepting uploads online. Do not use production data with Flask debug mode enabled.
5. Restrict access to the admin URL and use unique strong admin/database credentials. The admin portal must use HTTPS in production.

The included deployment file prepares the two services; it does not create a MySQL server or deploy the app by itself.

## Profile editor migration

Run `main_website/upgrade_profile_layout.sql` once in MySQL Workbench after the existing feature migration. It adds optional country/city fields to the student and company profiles without deleting existing data. This migration is safe to rerun.


## Password management
- Signed-in student and company users can use **Change Password** in the navigation.
- **Forgot Password** emails a single-use reset link that expires after 30 minutes.
- Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, and `SMTP_FROM` in `main_website/.env` for password reset email delivery. For Gmail, use an App Password (not your normal account password).
- Google is the only available social sign-in provider. Email/password login and registration remain available.

## Clear all existing application data
The ZIP includes `reset_all_data.sql`. This is a destructive, manual reset script: open it in MySQL Workbench and execute it against `internship_management` only if you really want to erase all existing users, admins, companies, student profiles, internships, applications, notifications, and Google links. It preserves the database structure. It cannot be undone; export a backup first. After running it, recreate the admin account with `py create_admin.py` from `admin_website`. Also manually clear old uploaded files from `main_website/uploads/resumes` and `main_website/uploads/profile_photos` if you want those removed.
