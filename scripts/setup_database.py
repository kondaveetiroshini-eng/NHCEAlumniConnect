"""One-time local database setup: creates the database, a dedicated app account and the private .env file."""

from getpass import getpass
from pathlib import Path
import secrets
import sys

import pymysql

DB_NAME = "nhce_alumni_connect"
APP_USER = "alumni_app"
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


def main():
    if ENV_PATH.exists():
        sys.exit("A .env file already exists. Setup was not run, so nothing was changed.")

    root_password = getpass("MySQL root password (typing is hidden): ")
    app_password = secrets.token_urlsafe(24)
    try:
        connection = pymysql.connect(host="127.0.0.1", port=3306, user="root",
                                     password=root_password, connect_timeout=5)
    except pymysql.err.OperationalError:
        sys.exit("Could not sign in to MySQL as root. Check the password and that the MySQL84 service is running.")

    with connection, connection.cursor() as cursor:
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` "
                       "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
        # The app connects over TCP, which MySQL may report as any of these local hosts.
        for host in ("localhost", "127.0.0.1", "::1"):
            cursor.execute("CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s", (APP_USER, host, app_password))
            cursor.execute("ALTER USER %s@%s IDENTIFIED BY %s", (APP_USER, host, app_password))
            cursor.execute(f"GRANT ALL PRIVILEGES ON `{DB_NAME}`.* TO %s@%s", (APP_USER, host))
        connection.commit()

    with ENV_PATH.open("x", encoding="utf-8") as env_file:
        env_file.write(
            "DB_HOST=127.0.0.1\n"
            "DB_PORT=3306\n"
            f"DB_NAME={DB_NAME}\n"
            f"DB_USER={APP_USER}\n"
            f"DB_PASSWORD={app_password}\n"
            f"SECRET_KEY={secrets.token_urlsafe(48)}\n"
        )
    print(f"Created database '{DB_NAME}', app account '{APP_USER}' and the private .env file.")


if __name__ == "__main__":
    main()
