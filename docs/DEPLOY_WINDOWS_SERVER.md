# Deploy NHCE Alumni Connect on an Organization-Managed Windows Server

This guide prepares a single-instance Windows deployment with MySQL and IIS. It uses
Waitress for production HTTP serving. Waitress does not support this app's WebSocket route,
so `LIVE_UPDATES_ENABLED=0` turns off browser live updates; notification and chat records
remain available after refreshing their pages.

Do not use `start_alumni_connect.bat` or `scripts\start_all.ps1` on the production server.
Those are demo launchers and start a temporary public tunnel.

## Required organization-provided details

Before making the site public, have the server administrator confirm:

- The exact public DNS name, for example `nhce-alumni-connect.department.example.edu`.
  `nhce-alumni-connect.example.edu` is only an example and is not a usable NHCE address.
- The server's inbound HTTPS access and a valid TLS certificate for that DNS name.
- IIS with URL Rewrite and Application Request Routing (ARR), configured as a reverse proxy.
- Whether MySQL runs on this Windows server or on a private database server reachable from it.
- Approval to migrate the current member data to this organization-managed server.
- An approved SMTP service if email verification and password-reset codes are required.

Only the public IIS HTTPS endpoint should be reachable by users. Keep ports `5000`, `8100`,
and `3306` private; bind the app and optional ML service to loopback when they run on the
same server.

## 1. Prepare the server

Install the organization-approved versions of:

- 64-bit Python 3.12
- MySQL Community Server 8.4 (if MySQL is not already provided privately)
- IIS, URL Rewrite, and ARR, with HTTPS configured for the confirmed DNS name

Create `C:\Applications\AluminiConnect` and copy the project source and required model files
there using the organization's approved transfer process. Do **not** copy `.env`,
`.venv`, `.venv_old`, caches, or the tunnel executable. Keep `instance\uploads` if existing
profile photos must be retained. Preserve the `ml\mlartifacts` and `ml\data` directories if
the career ML service will be enabled.

Create a dedicated, non-administrator Windows account for the app. Give it read access to
the application and model files, write access only to `instance\uploads` and
`instance\outbox`, and read access to `.env`. Do not grant it interactive administrator
privileges.

## 2. Create the production environment and database

Open PowerShell as an administrator for installation tasks, then run:

```powershell
Set-Location C:\Applications\AluminiConnect
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-ml.txt
```

If MySQL is on the same server and a new app database is needed, run
`.\.venv\Scripts\python.exe scripts\setup_database.py` once. It creates a database, a
restricted app account, and a new private `.env`; enter the MySQL root password at the
prompt. If the organization provides a separate MySQL server, its administrator must create
the database and a least-privilege app account and supply the connection settings securely.

Do not reuse the development `.env`. The production `.env` must contain the production
database settings and a unique `SECRET_KEY`. Keep it out of source control and restrict its
Windows file permissions to the app account and administrators.

Set these values in the production `.env` after the database settings created above:

```text
SITE_URL=https://YOUR_CONFIRMED_FQDN
BEHIND_PROXY=1
LIVE_UPDATES_ENABLED=0
REQUIRE_EMAIL_VERIFICATION=1
AUTO_APPROVE_SIGNUPS=0
```

Replace `YOUR_CONFIRMED_FQDN` with the exact DNS name approved by the organization, without
`https://` in any `PUBLIC_HOSTS` entry. If there are additional approved aliases, set
`PUBLIC_HOSTS` to a comma-separated list of hostnames. Configure the organization's SMTP
settings if sign-up verification or password-reset email is needed; without mail settings,
emails are written to `instance\outbox` and are not delivered.

## 3. Migrate the database only after approval

The database backup contains member records and password hashes. Use only the organization's
approved encrypted transfer method and restrict access to the backup file.

On the current computer, create a backup:

```powershell
.\.venv\Scripts\python.exe scripts\db_backup.py backup
```

Copy the chosen SQL backup to the production server using the approved method. On the server,
with its production `.env` configured, restore into the intended app database:

```powershell
.\.venv\Scripts\python.exe scripts\db_backup.py restore C:\secure-transfer\database-backup.sql
.\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app db upgrade
.\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app check-db
```

The restore command replaces all data in its target database and requires typing `yes`.
Verify the target database name before confirming. Do not seed sample data on a production
database. Change the production admin password before inviting users.

## 4. Start the app privately with Waitress

First, test the app from the server itself:

```powershell
Set-Location C:\Applications\AluminiConnect
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:5000 --call alumni_connect:create_app
```

In another PowerShell window, check the database and local page:

```powershell
.\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app check-db
Invoke-WebRequest http://127.0.0.1:5000 -UseBasicParsing
```

Run Waitress under the dedicated app account as a Windows service or a Task Scheduler task
configured to start at boot and restart on failure. Set the working directory to
`C:\Applications\AluminiConnect`. Do not run `flask run` as the production server, and do
not bind Waitress to a public interface.

### Optional ML service

If career predictions are required, start the ML service as a separate task under the same
restricted account:

```powershell
.\.venv\Scripts\python.exe -m uvicorn ml_service.main:app --host 127.0.0.1 --port 8100
```

Keep port `8100` private. If the ML service is not installed or configured, set
`ML_SERVICE_URL=` in `.env` to disable career suggestions. Buddy's optional external AI
providers and local Ollama are separate integrations and require organization approval and
their own configuration.

## 5. Configure IIS and publish the approved URL

Have the IIS administrator configure ARR/URL Rewrite to proxy the confirmed HTTPS hostname
to `http://127.0.0.1:5000`. Preserve the original `Host` header and set
`X-Forwarded-Proto: https` and the client `X-Forwarded-For` header. The app trusts one
forwarding proxy when `BEHIND_PROXY=1`; do not put untrusted proxies in front of this IIS
instance.

The administrator should:

- Bind the valid TLS certificate to the approved hostname in IIS.
- Configure the organization's DNS record to resolve that hostname to the IIS endpoint.
- Allow inbound HTTPS to IIS only; do not expose ports `5000`, `8100`, or `3306`.
- Keep MySQL restricted to loopback or the private app-server network.
- Confirm HTTPS redirects and reverse-proxy headers before distributing the link.

The public link is `https://YOUR_CONFIRMED_FQDN/` only after DNS, IIS, and the certificate
are live. `nhce-alumni-connect` by itself is not a public URL.

## 6. Verify before sharing

Test on the confirmed HTTPS URL:

- Landing page, sign-in, sign-out, and admin approval flow
- A normal form submission (verifies HTTPS and CSRF/referrer handling)
- Notifications and chat after refreshing the page (`LIVE_UPDATES_ENABLED=0`)
- Profile photo upload and rendering, if uploads are enabled
- Email verification and password reset, if SMTP is configured
- Career suggestions, if the ML service is enabled

Take and test a production backup, document who can access it, and confirm the organization's
restore procedure before inviting users. Review the app and server logs for startup errors.
