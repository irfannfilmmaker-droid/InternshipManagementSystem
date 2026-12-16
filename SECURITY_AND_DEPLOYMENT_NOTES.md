# Security and deployment notes

## Local setup

1. From the project root, install the root requirements with `py -m pip install -r requirements.txt`.
2. Run `py setup_local.py`. It securely prompts for the MySQL password, verifies the database connection, and writes matching private `.env` files for both portals with separate Flask session secrets.
3. Configure SMTP in both `.env` files if users or administrators should send password-reset emails.
4. For the admin-triggered reset action, set `MAIN_WEBSITE_URL` to the base URL of the main student/company application.
5. Keep both `.env` files private. They are ignored by Git and must never be uploaded or included in a public project archive.

## Password handling

User passwords are stored as password hashes and are never displayed in the Admin Portal. Administrators can send a time-limited reset link to the user's registered email address. The reset link is valid for 30 minutes and can only be used once.

## Before public deployment

- Rotate database credentials and OAuth client secrets that were present in the previously shared project archive.
- Add all secrets as Render environment variables; do not upload `.env` files.
- Configure SMTP variables on both Render services. Set `MAIN_WEBSITE_URL` on the admin service to the deployed main website URL.
- Add the production Google OAuth callback URL to the Google OAuth client configuration.
- Configure durable private storage for uploaded resumes and profile photos. Render web-service filesystems are not a safe long-term store for user uploads unless a persistent disk or external object storage is configured.
- Do not run `reset_all_data.sql` against a database containing user data.

## Verification completed in this edit pass

- Python syntax compilation for both Flask applications.
- Jinja template parsing for all templates in both applications.
- CSS parsing for both portal stylesheets.
- Render YAML parsing and confirmation that both web services remain defined.

A live database/browser integration test still needs to be run locally with your MySQL database and SMTP settings before public deployment.
