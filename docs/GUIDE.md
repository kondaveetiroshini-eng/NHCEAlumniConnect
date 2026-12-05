# NHCE Alumni Connect - Setup, Accounts, Database and Backup Guide

> **Demo use only.** The accounts below are for the local academic prototype. All sample
> people are fictional. Change the admin password before letting anyone else use the app,
> and do not publish this file or the `.env` file.

Last updated: 2026-10-20

---

## 1. Open the app

1. Start the app (keep this terminal open):

   ```powershell
   & 'C:/Applications/AluminiConnect/.venv/Scripts/python.exe' -m flask --app alumni_connect:create_app run --host 127.0.0.1 --port 5000
   ```

2. Open http://127.0.0.1:5000 in a browser.

| Who | Sign-in page |
| --- | --- |
| Alumni | http://127.0.0.1:5000/alumni/login |
| Student | http://127.0.0.1:5000/student/login |
| Admin | http://127.0.0.1:5000/admin/login (also the "Admin sign in" link at the bottom of the welcome page) |

---

## 2. App accounts (username = email)

### Admin

| Email | Password |
| --- | --- |
| `admin@example.com` | `Admin-js0cL7T31FKT` |

Change it with (you type the new password privately):

```powershell
& 'C:/Applications/AluminiConnect/.venv/Scripts/python.exe' -m flask --app alumni_connect:create_app reset-password --email admin@example.com
```

### Real members

The fictional sample accounts were removed on 15 Nov 2026 with `flask remove-sample`
(backup `backups/nhce_alumni_connect_20261115_1011.sql`). Real students and alumni now create
their own accounts with "Create account"; the admin approves each one on the Dashboard before
they can use the forum, Find alumni, jobs, events and sessions.

Remaining hand-made accounts: `sample.student1@example.com` ("Test", password typed at sign-up)
and `rathika.lakshmi@gmail.com` (waiting for approval). Reset any password with
`reset-password --email <email>`.

To load fictional demo data again: `flask seed-sample` then `flask seed-sample-extras`;
remove it again with `flask remove-sample`.

---

## 3. Database (MySQL)

### Connection details

| Setting | Value |
| --- | --- |
| Server | MySQL Community Server 8.4.13, Windows service `MySQL84` (starts automatically) |
| Host | `127.0.0.1` |
| Port | `3306` |
| Database | `nhce_alumni_connect` |
| App username | `alumni_app` (can only use this one database) |
| App password | In the private file `C:\Applications\AluminiConnect\.env`, line `DB_PASSWORD=...` |
| Admin username | `root` - password chosen during MySQL installation |

The `.env` file already holds everything the app needs (`DB_HOST`, `DB_PORT`, `DB_NAME`,
`DB_USER`, `DB_PASSWORD`, `SECRET_KEY`). It was created by `scripts/setup_database.py` with
random passwords. Open it in VS Code to read the password; it is ignored by git.

### Look at the data from the command line

1. In a terminal run (it asks for the password from `.env`; typing is hidden):

   ```powershell
   & 'C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe' -u alumni_app -p nhce_alumni_connect
   ```

2. Useful commands at the `mysql>` prompt:

   ```sql
   SHOW TABLES;
   SELECT id, email, role, is_approved, is_active FROM users;
   SELECT user_id, full_name, company, job_title, skills FROM profiles;
   SELECT id, title, topic, created_at FROM questions;
   SELECT id, student_id, alumni_id, status FROM connections;
   exit
   ```

Passwords are stored only as secure hashes (`password_hash` column), never as plain text.

### Look at the data with a visual tool (optional)

Install **MySQL Workbench** (free, from dev.mysql.com) and create a connection with the
host, port, username and password above. Choose the `nhce_alumni_connect` schema to browse
the tables.

### Tables

| Table | Holds |
| --- | --- |
| `users` | Sign-in accounts: email, password hash, role, approved/active flags |
| `profiles` | Name, department, year, company, job, skills, bio, LinkedIn settings |
| `departments` | Department names |
| `questions`, `answers` | Forum questions and replies |
| `connections`, `messages` | Connection requests and private messages |
| `alembic_version` | Which database migration is applied |

---

## 4. Backup and restore

### Take a backup

```powershell
& 'C:/Applications/AluminiConnect/.venv/Scripts/python.exe' scripts/db_backup.py backup
```

This writes `backups/nhce_alumni_connect_<date>_<time>.sql` with every table and all data.
The latest backup is **`backups/nhce_alumni_connect_20261020_1844.sql`** (all 8 tables;
restore tested on 2026-10-20 with identical record counts before and after).

The backup contains emails and password hashes (not plain passwords). Keep it private.

### Restore on this computer

```powershell
& 'C:/Applications/AluminiConnect/.venv/Scripts/python.exe' scripts/db_backup.py restore backups/nhce_alumni_connect_20261020_1844.sql
```

Type `yes` when asked. This **replaces all current data** with the backup. Restart the app
afterwards.

### Restore on another computer

1. Install Python 3.12 and MySQL Community Server 8.4 (see README.md).
2. Copy the project folder, including the `backups` folder (not the `.env` file).
3. Install packages:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   ```

4. Create the database, app account and a new `.env` (asks for that computer's MySQL root password):

   ```powershell
   .\.venv\Scripts\python.exe scripts/setup_database.py
   ```

5. Restore the backup (no need to run `db upgrade`; the backup already contains the tables):

   ```powershell
   .\.venv\Scripts\python.exe scripts/db_backup.py restore backups/nhce_alumni_connect_20261020_1844.sql
   ```

6. Start the app (Section 1). All accounts and passwords in Section 2 work as before.

---

## 5. Troubleshooting

| Problem | Fix |
| --- | --- |
| Browser shows "connection refused" | The app is not running - start it (Section 1) |
| "Could not connect to the database" | Start the `MySQL84` service (Windows Services) and check `.env` |
| Signed in but only "My profile" is shown | The account is waiting for admin approval |
| Forgot a password | `flask ... reset-password --email <email>` (Section 2) |
| Need a fresh demo | Restore the latest backup (Section 4) |
