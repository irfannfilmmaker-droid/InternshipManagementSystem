"""Interactive local setup for the Internship Management System.

Prompts for the MySQL password without echoing it, verifies the connection,
and writes private .env files for both Flask portals. Secrets are never stored
in this script or printed to the terminal.
"""
from getpass import getpass
from pathlib import Path
import secrets

ROOT = Path(__file__).resolve().parent
MAIN_ENV = ROOT / "main_website" / ".env"
ADMIN_ENV = ROOT / "admin_website" / ".env"


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


def dotenv_value(value: str) -> str:
    # Single-quoted dotenv values safely preserve spaces, #, $, and punctuation.
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def write_env(path: Path, updates: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Preserve comments and optional settings where possible, while ensuring
    # each configured key appears only once.
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    output: list[str] = []
    written: set[str] = set()
    for raw in lines:
        stripped = raw.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in updates:
                if key not in written:
                    output.append(f"{key}={dotenv_value(updates[key])}")
                    written.add(key)
                continue
        output.append(raw)
    for key, value in updates.items():
        if key not in written:
            output.append(f"{key}={dotenv_value(value)}")
    path.write_text("\n".join(output).rstrip() + "\n", encoding="utf-8")


def main() -> None:
    print("Internship Management System — local database setup")
    print("Your MySQL password is hidden while you type and will not be printed.\n")
    host = input("MySQL host [localhost]: ").strip() or "localhost"
    user = input("MySQL user [root]: ").strip() or "root"
    database = input("Database [internship_management]: ").strip() or "internship_management"
    password = getpass("MySQL password: ")

    try:
        import mysql.connector
        from mysql.connector import Error

        connection = mysql.connector.connect(
            host=host, user=user, password=password, database=database,
            connection_timeout=8,
        )
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        cursor.close()
        connection.close()
    except Exception as exc:
        print("\nMySQL connection test failed. No .env files were changed.")
        print(f"Check that mysql-connector-python is installed and your connection details are correct. Details: {exc}")
        raise SystemExit(1)

    shared = {
        "DB_HOST": host,
        "DB_USER": user,
        "DB_PASSWORD": password,
        "DB_NAME": database,
        "COOKIE_SECURE": "0",
        "FLASK_DEBUG": "1",
    }
    main_updates = {
        **shared,
        "SECRET_KEY": read_env(MAIN_ENV).get("SECRET_KEY") or secrets.token_urlsafe(48),
    }
    admin_updates = {
        **shared,
        "ADMIN_SECRET_KEY": read_env(ADMIN_ENV).get("ADMIN_SECRET_KEY") or secrets.token_urlsafe(48),
    }
    write_env(MAIN_ENV, main_updates)
    write_env(ADMIN_ENV, admin_updates)

    print("\nMySQL connection verified successfully.")
    print("Local .env files created/updated for main_website and admin_website.")
    print("The password is stored only in those ignored local .env files, not in this ZIP or source code.")
    print("\nNext: open two terminals and run each portal using the README instructions.")


if __name__ == "__main__":
    main()
