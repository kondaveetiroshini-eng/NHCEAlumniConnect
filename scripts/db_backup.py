"""Back up or restore the app database with the MySQL command-line tools.

    python scripts/db_backup.py backup            -> backups/nhce_alumni_connect_<date>.sql
    python scripts/db_backup.py restore <file>    -> replaces all app data with the file
"""

import os
from datetime import datetime
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
MYSQL_BIN = Path("C:/Program Files/MySQL/MySQL Server 8.4/bin")


def find_tool(name):
    tool = shutil.which(name) or MYSQL_BIN / f"{name}.exe"
    if not Path(tool).exists():
        sys.exit(f"Could not find {name}. Install MySQL Server 8.4 or add its bin folder to PATH.")
    return str(tool)


def settings():
    values = dotenv_values(ROOT / ".env")
    missing = [key for key in ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD") if not values.get(key)]
    if missing:
        sys.exit("Missing in .env: " + ", ".join(missing) + ". Run scripts/setup_database.py first.")
    return values


def option_file(values):
    """Credentials go in a private temporary file so the password never appears on the command line."""
    handle = tempfile.NamedTemporaryFile("w", suffix=".cnf", delete=False, encoding="utf-8")
    with handle:
        handle.write(f"[client]\nhost={values['DB_HOST']}\nport={values['DB_PORT']}\n"
                     f"user={values['DB_USER']}\npassword=\"{values['DB_PASSWORD']}\"\n")
    return handle.name


def backup():
    values = settings()
    folder = ROOT / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"{values['DB_NAME']}_{datetime.now():%Y%m%d_%H%M}.sql"
    options = option_file(values)
    try:
        subprocess.run([find_tool("mysqldump"), f"--defaults-extra-file={options}", "--single-transaction",
                        "--no-tablespaces", "--default-character-set=utf8mb4",
                        f"--result-file={target}", values["DB_NAME"]], check=True)
    except subprocess.CalledProcessError:
        sys.exit("Backup failed. Check that MySQL is running and the .env settings are correct.")
    finally:
        os.remove(options)
    print(f"Backup saved: {target.relative_to(ROOT)} ({target.stat().st_size // 1024} KB)")


def restore(path):
    source = Path(path)
    if not source.is_file():
        sys.exit(f"Backup file not found: {path}")
    values = settings()
    answer = input(f"This replaces ALL data in '{values['DB_NAME']}' with {source.name}. Type yes to continue: ")
    if answer.strip().lower() != "yes":
        sys.exit("Restore cancelled. Nothing was changed.")
    options = option_file(values)
    try:
        with source.open("rb") as dump:
            subprocess.run([find_tool("mysql"), f"--defaults-extra-file={options}",
                            "--default-character-set=utf8mb4", values["DB_NAME"]], stdin=dump, check=True)
    except subprocess.CalledProcessError:
        sys.exit("Restore failed. Check that MySQL is running and the file is a backup from this app.")
    finally:
        os.remove(options)
    print(f"Restored '{values['DB_NAME']}' from {source.name}.")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "backup":
        backup()
    elif len(sys.argv) == 3 and sys.argv[1] == "restore":
        restore(sys.argv[2])
    else:
        sys.exit(__doc__)
