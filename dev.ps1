Param(
  [switch]$NoRun,
  [switch]$Strict
)

$ErrorActionPreference = "Stop"

if (Test-Path ".env") {
  Get-Content ".env" | ForEach-Object {
    if ($_ -match '^\s*PORT\s*=\s*(.+)\s*$') {
      $env:PORT = $Matches[1].Trim()
    }
  }
}

$Port = if ($env:PORT) { $env:PORT } else { "8080" }

Write-Host "==========================================="
Write-Host "EduSuite IMS - Developer Runner (Windows)"
Write-Host "==========================================="

if (-not (Test-Path "venv")) {
  Write-Host "[1/5] Creating virtualenv..."
  python -m venv venv
} else {
  Write-Host "[1/5] Virtualenv detected."
}

Write-Host "[2/5] Installing dependencies..."
& .\venv\Scripts\python.exe -m pip install -r requirements.txt --disable-pip-version-check | Out-Host

Write-Host "[3/5] Bootstrapping .env (secrets + defaults)..."
& .\venv\Scripts\python.exe scripts\bootstrap_env.py

Write-Host "[4/5] Pre-flight checks..."
& .\venv\Scripts\python.exe src\manage.py check_system $(if ($Strict) { "--strict" } else { "" }) | Out-Host

Write-Host "[5/5] Applying migrations..."
& .\venv\Scripts\python.exe src\manage.py migrate --noinput | Out-Host

if ($NoRun) {
  Write-Host "Done (NoRun set)."
  exit 0
}

Write-Host "Using PORT=$Port"
Write-Host "Starting server at http://127.0.0.1:$Port/ (CTRL+C to stop)"
& .\venv\Scripts\python.exe src\manage.py runserver "0.0.0.0:$Port"
