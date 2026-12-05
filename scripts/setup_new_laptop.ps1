# One-time setup of NHCE Alumni Connect on a new Windows laptop.
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File scripts\setup_new_laptop.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Step($text) { Write-Host "`n=== $text ===" -ForegroundColor Cyan }

if ($root -ne "C:\Applications\AluminiConnect") {
    Write-Warning "The trained ML models expect the folder C:\Applications\AluminiConnect (this is $root)."
    Write-Warning "Move the project there, or retrain the models later (see docs\RUN_ON_ANOTHER_COMPUTER.md)."
}

Step "1/6 Checking Python 3.12 and MySQL"
& py -3.12 --version
if ($LASTEXITCODE -ne 0) { throw "Python 3.12 not found. Install it from python.org with 'Add python.exe to PATH' ticked." }
$mysql = Get-Service MySQL84 -ErrorAction SilentlyContinue
if (-not $mysql) { throw "MySQL 8.4 service 'MySQL84' not found. Install MySQL Community Server 8.4 first." }
if ($mysql.Status -ne "Running") { Start-Service MySQL84 }

Step "2/6 Creating the Python environment and installing packages (needs internet, a few minutes)"
if (-not (Test-Path .venv\Scripts\python.exe)) { & py -3.12 -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip --quiet
& .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-ml.txt
if ($LASTEXITCODE -ne 0) { throw "Package install failed. Check the internet connection and run this script again." }

Step "3/6 Creating the database and the private .env file"
if (Test-Path .env) { Write-Host ".env already exists - skipping (delete it first if you want a new database account)." }
else { & .\.venv\Scripts\python.exe scripts\setup_database.py; if ($LASTEXITCODE -ne 0) { throw "Database setup failed." } }

Step "4/6 Loading the data from the newest backup"
$backup = Get-ChildItem backups\*.sql | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($backup) {
    Write-Host "Restoring $($backup.Name)"
    & .\.venv\Scripts\python.exe scripts\db_backup.py restore $backup.FullName
}
& .\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app db upgrade
& .\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app check-db

Step "5/6 Buddy's AI model (Ollama + qwen3:8b, about 5 GB)"
if (Get-Command ollama -ErrorAction SilentlyContinue) { & ollama pull qwen3:8b }
else { Write-Warning "Ollama is not installed. Install it from https://ollama.com/download, then run: ollama pull qwen3:8b. Without it Buddy still works with built-in answers." }

Step "6/6 Public link tool (cloudflared)"
New-Item -ItemType Directory -Force -Path instance\tools | Out-Null
if (-not (Test-Path instance\tools\cloudflared.exe)) {
    $ProgressPreference = "SilentlyContinue"
    Invoke-WebRequest -UseBasicParsing "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile instance\tools\cloudflared.exe
}
$signer = (Get-AuthenticodeSignature instance\tools\cloudflared.exe).SignerCertificate.Subject
if ($signer -notlike '*Cloudflare, Inc.*') { Remove-Item instance\tools\cloudflared.exe; throw "cloudflared.exe is not signed by Cloudflare - deleted." }

Write-Host "`nSetup complete. Start everything with:  start_alumni_connect.bat" -ForegroundColor Green
