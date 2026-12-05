# Starts NHCE Alumni Connect and prints the public link. Run via start_alumni_connect.bat (double-click).
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { Write-Error "Run scripts\setup_new_laptop.ps1 first."; Read-Host "Press Enter to close"; exit 1 }

function Listening($port) { [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) }
function Wait-For($port, $seconds) {
    for ($i = 0; $i -lt $seconds; $i++) { if (Listening $port) { return $true }; Start-Sleep 1 }
    return $false
}

Write-Host "Starting NHCE Alumni Connect..." -ForegroundColor Cyan

$mysql = Get-Service MySQL84 -ErrorAction SilentlyContinue
if ($mysql -and $mysql.Status -ne "Running") { Start-Service MySQL84 -ErrorAction SilentlyContinue }

if ((Get-Command ollama -ErrorAction SilentlyContinue) -and -not (Listening 11434)) {
    Start-Process ollama -ArgumentList "serve" -WindowStyle Minimized
}

if (-not (Listening 8100)) {
    $ml = "`$env:MLFLOW_DISABLE_AGENT_HINT='1'; & '$python' -m uvicorn ml_service.main:app --host 127.0.0.1 --port 8100"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $ml -WorkingDirectory $root -WindowStyle Minimized
}

if (-not (Listening 5000)) {
    # Demo settings: tunnel support on, email confirmation off (emails aren't set up), admin approval still required.
    $web = "`$env:BEHIND_PROXY='1'; `$env:REQUIRE_EMAIL_VERIFICATION='0'; & '$python' -m flask --app alumni_connect:create_app run --host 127.0.0.1 --port 5000"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $web -WorkingDirectory $root -WindowStyle Minimized
}
if (-not (Wait-For 5000 60)) { Write-Error "The website did not start. Open the minimized 'flask' window to see why."; Read-Host "Press Enter to close"; exit 1 }

$cloudflared = Join-Path $root "instance\tools\cloudflared.exe"
$log = Join-Path $root "instance\tunnel.log"
Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -ErrorAction SilentlyContinue
Remove-Item $log -ErrorAction SilentlyContinue
Start-Process $cloudflared -ArgumentList "tunnel", "--no-autoupdate", "--url", "http://127.0.0.1:5000", "--logfile", $log -WindowStyle Minimized

$link = $null
for ($i = 0; $i -lt 60 -and -not $link; $i++) {
    Start-Sleep 1
    if (Test-Path $log) { $link = (Select-String -Path $log -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" | Select-Object -First 1).Matches.Value }
}

Write-Host ""
Write-Host "  On this laptop : http://127.0.0.1:5000" -ForegroundColor Green
if ($link) {
    Set-Content -Path (Join-Path $root "instance\public_link.txt") -Value $link
    Write-Host "  Public link    : $link" -ForegroundColor Green
    Write-Host "  (also saved in instance\public_link.txt)"
} else {
    Write-Warning "Could not get a public link. Check the internet connection and run this again."
}
Write-Host ""
Write-Host "Keep this laptop on and awake. Close the minimized windows (or restart the laptop) to stop everything."
Read-Host "Press Enter to close this window (the site keeps running)"
