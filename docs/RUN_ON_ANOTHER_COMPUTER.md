# Run NHCE Alumni Connect on Another Laptop

Move the whole project (website, data, trained ML models, Buddy and the public link) to another
Windows laptop. Part A runs on THIS laptop, Part B once on the NEW laptop, and Part C every time.

---

## Part A - On THIS laptop: make the zip

```powershell
cd C:\Applications\AluminiConnect
.\.venv\Scripts\python.exe scripts/db_backup.py backup
$skip = '.venv', '.env', '__pycache__', '.pytest_cache', '.azure', '.git', 'mlruns'
$stage = "$env:TEMP\AluminiConnect"
Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory $stage | Out-Null
Get-ChildItem -Force | Where-Object { $skip + 'instance' -notcontains $_.Name } | Copy-Item -Destination $stage -Recurse
if (Test-Path instance\uploads) { New-Item -ItemType Directory "$stage\instance" | Out-Null; Copy-Item instance\uploads "$stage\instance" -Recurse }
Compress-Archive -Path "$stage\*" -DestinationPath "$HOME\Desktop\AluminiConnect.zip" -Force
```

`AluminiConnect.zip` (about 200 MB) is saved on the Desktop. Copy it with a USB drive, OneDrive
or Google Drive.

| Left out | Why |
| --- | --- |
| `.venv` | Python packages are installed fresh on the new laptop (copied ones don't work). |
| `.env` | Holds the database password and secret key; the new laptop makes its own. |
| `instance` (except `uploads`) | Saved emails, tunnel tool and logs; recreated or downloaded on the new laptop. |
| `.git`, caches | Not needed to run the app. |

Included: all code, the newest database backup (`backups\`), trained models (`ml\mlartifacts`,
`ml\mlflow.db`), ML data (`ml\data`) and profile photos (`instance\uploads`).

---

## Part B - On the NEW laptop (one time, about 30-60 minutes)

### B1. Install these first

| Software | Notes |
| --- | --- |
| **Python 3.12** - https://www.python.org/downloads/ | Tick **"Add python.exe to PATH"** on the first screen. |
| **MySQL Community Server 8.4** - https://dev.mysql.com/downloads/mysql/ | Port `3306`, service name `MySQL84`, start at boot. **Write down the root password.** |
| **Ollama** - https://ollama.com/download | Optional but recommended: Buddy's AI. Needs ~6 GB disk and 8 GB+ RAM. |

### B2. Unzip to exactly `C:\Applications\AluminiConnect`

The trained models are registered with this path, so use the same folder.

```powershell
New-Item -ItemType Directory C:\Applications -Force | Out-Null
Expand-Archive "$HOME\Downloads\AluminiConnect.zip" -DestinationPath C:\Applications\AluminiConnect
```

### B3. Run the setup script

```powershell
cd C:\Applications\AluminiConnect
powershell -ExecutionPolicy Bypass -File scripts\setup_new_laptop.ps1
```

It will:

1. Check Python and MySQL.
2. Create `.venv` and install all packages (needs internet).
3. Ask for the **MySQL root password** (hidden) and create the database, app account and `.env`.
4. Restore the newest backup from `backups\` - type `yes` when asked - and update the tables.
5. Download Buddy's AI model (`qwen3:8b`, ~5 GB) if Ollama is installed.
6. Download Cloudflare's tunnel tool for the public link (signature checked).

All accounts and passwords stay the same as on the old laptop.

---

## Part C - Every time: start everything

Double-click **`start_alumni_connect.bat`** in `C:\Applications\AluminiConnect`.

It starts MySQL, Buddy's AI (Ollama), the ML service, the website and the public link, then shows:

```
  On this laptop : http://127.0.0.1:5000
  Public link    : https://something.trycloudflare.com
```

The public link is also saved in `instance\public_link.txt`. It changes every time you start,
and works only while the laptop is on, awake and online. Set **Settings > System > Power >
Never sleep (when plugged in)** for demos.

To stop: close the minimized PowerShell and cloudflared windows, or restart the laptop.

| Who | Sign-in page |
| --- | --- |
| Students | `/student/login` |
| Alumni | `/alumni/login` |
| Admin | `/admin/login` |

New sign-ups don't need email confirmation in this demo set-up, but the admin must approve them
on the Dashboard.

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `py` not recognised | Reinstall Python with "Add python.exe to PATH", open a new PowerShell. |
| `Could not sign in to MySQL as root` | Wrong root password or service stopped: `Start-Service MySQL84`. |
| `A .env file already exists` | Delete `.env` and run the setup script again. |
| Career path / matches say "temporarily unavailable" | The ML service didn't start: check its minimized window. If it says a model path is missing, the project isn't in `C:\Applications\AluminiConnect` - move it there, or retrain (below). |
| Buddy answers only from built-in help | Ollama isn't installed/running, or `ollama pull qwen3:8b` wasn't run. |
| Buddy is slow (about a minute) | Normal for the local AI on a laptop without a graphics card. |
| No public link shown | Check the internet; double-click `start_alumni_connect.bat` again. |
| Port 5000 busy | The site is already running - use the link in `instance\public_link.txt`. |

### Retrain the ML models (only if they can't be loaded)

```powershell
cd C:\Applications\AluminiConnect
Remove-Item ml\mlflow.db, ml\mlartifacts -Recurse -Force
.\.venv\Scripts\python.exe -m ml.synth
.\.venv\Scripts\python.exe -m ml.train_career
.\.venv\Scripts\python.exe -m ml.train_mentor
```
