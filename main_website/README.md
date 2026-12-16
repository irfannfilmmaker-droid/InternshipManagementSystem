# Main Website — Student & Company Portal

This folder contains the Flask application for the internship portal. The administrator portal is in the sibling `admin_website` folder; both portals use the same MySQL database.

## Features

- LinkedIn-inspired profile editor with a section sidebar, clear photo preview, separate work/project entries, location, skills, social links, about section and contact details.
- Editable student profiles: clear photo, professional headline, summary, education, profile country/city, multiple work/project history entries, skills, phone/contact details, LinkedIn, GitHub, portfolio and resume.
- Editable company profiles: company logo/photo, headline, summary, profile country/city, areas of expertise/services, email, phone/contact details, website, address, LinkedIn and GitHub.
- Approved company public profile pages with their social links and active internship listings.
- Company application review cards show the candidate's profile details and resume. Student profile photos are served to a company only for its own internship applications.
- Optional Google, LinkedIn and GitHub OAuth sign-in. Email/password sign-in continues to work.
- Internship search by keyword, location, skills, stipend and duration; application tracking with Viewed, Selected, Rejected and Pending states; notifications.
- Student profile fields for age, qualification, skills, full address, contact number and resume upload.
- Company application review automatically marks applications as Viewed when the company opens its applications workspace.

## Profile editor migration

If you are updating an existing database, run `upgrade_profile_layout.sql` and then `upgrade_features.sql` in MySQL Workbench. The latest feature migration adds age/address fields and the Viewed application state while preserving existing records. It safely adds the optional `country` and `city` columns to both profile tables without deleting data.

## Run locally

First, from the project root, install dependencies and run the secure database setup (it asks for the MySQL password without displaying it and verifies the connection):

```powershell
py -m pip install -r requirements.txt
py setup_local.py
```

Then run the main portal from this folder:

```powershell
cd main_website
py -m pip install -r requirements.txt
py app.py
```

Open `http://127.0.0.1:5000`. Before starting, ensure MySQL is running and the root-level `README.md` database migration instructions have been followed.

## Enable social sign-in

Copy `.env.example` to `.env` if you haven't already. Add the Client ID and Client Secret from each provider's developer console. Register these exact local redirect/callback URLs for providers you enable:

- Google: `http://127.0.0.1:5000/oauth/google/callback`
- LinkedIn: `http://127.0.0.1:5000/oauth/linkedin/callback`
- GitHub: `http://127.0.0.1:5000/oauth/github/callback`

For LinkedIn, enable the **Sign In with LinkedIn using OpenID Connect** product and request only `openid`, `profile`, and `email`. For GitHub, the application requests only `read:user` and `user:email`, not repository write access. Restart Flask after updating `.env`. OAuth buttons show a setup message until their credentials have been configured.

When deploying, use the production site's HTTPS callback URLs, a strong secret key, and persistent storage for `uploads/resumes` and `uploads/profile_photos`. Do not commit `.env` or uploaded files.


Password reset requires SMTP settings (SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM) in .env. Google is the only social login option. Use the project-root reset_all_data.sql only if you intentionally want to delete all records; it also removes admin accounts, which must be recreated with admin_website/create_admin.py.
