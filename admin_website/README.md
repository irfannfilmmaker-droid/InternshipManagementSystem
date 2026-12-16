# Admin Website

Separate administrator portal on `http://127.0.0.1:5001`; it connects to the same MySQL database as the main website.

1. From the project root, run `py setup_local.py`. It securely prompts for the MySQL password, verifies the connection, and creates/updates both portals' private `.env` files with matching database settings and separate session secrets.
2. Install dependencies with `py -m pip install -r requirements.txt`.
3. Run `py create_admin.py` if an administrator account has not been created. Enter the MySQL details first, then the admin account details.
4. Start with `py app.py`.

The dashboard supports user management, internship monitoring, application monitoring, and company verification. Approving a company enables it to publish internships; rejecting it disables publishing until the company updates its profile and resubmits.
