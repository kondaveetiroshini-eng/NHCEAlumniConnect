# NHCE Alumni Connect

An independent academic prototype that connects NHCE students with alumni. Students ask
questions in a forum, alumni answer, and students can find alumni and connect with them
on LinkedIn. Admins approve sign-ups and manage alumni records.

Not an official NHCE service. Records marked "(Sample)" are fictional.

Design and architecture: [docs/DESIGN.md](docs/DESIGN.md)

Accounts, database access, backup and restore: [docs/GUIDE.md](docs/GUIDE.md)

Zip and run on another computer: [docs/RUN_ON_ANOTHER_COMPUTER.md](docs/RUN_ON_ANOTHER_COMPUTER.md)

Deploy to a Linux VPS: [docs/VPS_DEPLOYMENT.md](docs/VPS_DEPLOYMENT.md)

## Requirements

- Windows with Python 3.12
- MySQL Community Server 8.4 (installed as a Windows service)

## First-time setup

Run these from the project folder `C:\Applications\AluminiConnect` in PowerShell.

1. Install the Python packages:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-ml.txt
   ```

2. Create the database, its app account and the private `.env` file. You are asked for the
   MySQL root password (typing is hidden):

   ```powershell
   .\.venv\Scripts\python.exe scripts/setup_database.py
   ```

3. Create the tables:

   ```powershell
   .\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app db upgrade
   ```

4. Create your admin account (you choose the email and password):

   ```powershell
   .\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app create-admin
   ```

5. Optional - load fictional sample data for a demo. You choose one password for all
   sample accounts:

   ```powershell
   .\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app seed-sample
   ```

## Run the app

Career predictions need the ML service running as well as Flask. Start it in one PowerShell
window:

```powershell
.\.venv\Scripts\python.exe -m uvicorn ml_service.main:app --host 127.0.0.1 --port 8100
```

If you are setting up models for the first time, generate the synthetic training data and
train the career model once:

```powershell
.\.venv\Scripts\python.exe -m ml.synth
.\.venv\Scripts\python.exe -m ml.train_career --no-app
```

Then start Flask in a second PowerShell window:

```powershell
.\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app run --host 127.0.0.1 --port 5000
```

Open http://127.0.0.1:5000. Press Ctrl+C in each terminal to stop the services. The
`start_alumni_connect.bat` launcher starts both services automatically (and also opens a
public tunnel).

For an organization-managed Windows Server deployment, see
[docs/DEPLOY_WINDOWS_SERVER.md](docs/DEPLOY_WINDOWS_SERVER.md). The demo launcher is not a
production deployment method.

| Who | Sign-in page |
| --- | --- |
| Alumni | http://127.0.0.1:5000/alumni/login |
| Student | http://127.0.0.1:5000/student/login |
| Admin | http://127.0.0.1:5000/admin/login |

New alumni and students must be approved by the admin on the dashboard before they can
use the forum and Find alumni.

## Useful commands

| Command (after `.\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app`) | Purpose |
| --- | --- |
| `check-db` | Check the database connection |
| `reset-password --email someone@example.com` | Set a new password for any account |
| `db upgrade` | Apply database changes after an update |

## Backup and restore

```powershell
.\.venv\Scripts\python.exe scripts/db_backup.py backup
.\.venv\Scripts\python.exe scripts/db_backup.py restore backups/<file>.sql
```

See [docs/GUIDE.md](docs/GUIDE.md) for restoring on another computer.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use a temporary in-memory database, so they never change your MySQL data.
