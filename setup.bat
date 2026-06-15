@echo off
TITLE EduSuite IMS - Launch System
echo ===========================================
echo EduSuite IMS - Single Button Setup ^& Runner
echo ===========================================
echo.

IF NOT EXIST "venv" (
    echo [1/4] Creating secure Python Virtual Environment...
    python -m venv venv
) ELSE (
    echo [1/4] Virtual Environment detected.
)

echo [2/4] Activating Environment ^& Verifying Application Packages...
call venv\Scripts\activate.bat
pip install -r requirements.txt --quiet --disable-pip-version-check

echo [3/4] Verifying local environment configuration (.env)...
python scripts\bootstrap_env.py

echo [4/4] Synchronizing Database Architecture...
cd src
echo - Running pre-flight checks...
..\venv\Scripts\python.exe manage.py check_system
echo - Applying existing migrations...
python manage.py migrate --noinput
echo.

echo ===============================================
echo ALL SYSTEMS GO! Starting the IMS Engine...
echo ===============================================
echo.
set "ROOT=%~dp0"
for /f "usebackq tokens=1,* delims==" %%A in ("%ROOT%.env") do if /I "%%A"=="PORT" set PORT=%%B
if not defined PORT set PORT=8080
echo Using PORT=%PORT%
echo 1. TO USE ON THIS COMPUTER:
echo    Open: http://127.0.0.1:%PORT%
echo.
echo 2. TO USE ON OTHER DEVICES (LAN):
echo    Find your computer's IP address (e.g., 192.168.1.5)
echo    and open: http://[YOUR-IP]:%PORT%
echo.
echo 3. TO EXPOSE PUBLICLY (NGROK):
echo    This script will start an ngrok tunnel and print the public URL.
echo.
echo (Do NOT close this command window. Press CTRL+C to stop the server)
echo.

echo Starting IMS server in a new window...
start "EduSuite IMS Server" cmd /k "cd /d %~dp0src && ..\\venv\\Scripts\\python.exe manage.py runserver 0.0.0.0:%PORT%"

echo.
echo Starting ngrok tunnel for port %PORT%...
echo.

REM Kill any existing ngrok process to avoid ERR_NGROK_334 (tunnel already online).
taskkill /f /im ngrok.exe >nul 2>&1
REM Give ngrok a moment to fully release the tunnel on Razorpay's side.
timeout /t 2 /nobreak >nul

REM Configure ngrok auth token if needed (first run only).
REM Prefer NGROK_AUTHTOKEN env var; otherwise prompt once.
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$cfg1 = Join-Path $env:LOCALAPPDATA 'ngrok\\ngrok.yml';" ^
  "$cfg2 = Join-Path $env:APPDATA 'ngrok\\ngrok.yml';" ^
  "$hasCfg = (Test-Path $cfg1) -or (Test-Path $cfg2);" ^
  "$tok = ($env:NGROK_AUTHTOKEN); if ($tok) { $tok = $tok.Trim() } else { $tok = '' };" ^
  "if (-not $hasCfg -and -not $tok) {" ^
  "  Write-Host 'ngrok needs an authtoken (first run). Paste your NGROK_AUTHTOKEN:';" ^
  "  $tok = Read-Host 'NGROK_AUTHTOKEN';" ^
  "}" ^
  "if ($tok) { ngrok config add-authtoken $tok | Out-Host }"

REM Launch ngrok in background and print the public URL from the local ngrok API.
REM If your ngrok account isn't verified or token is invalid, ngrok will exit with ERR_NGROK_4018.
start "ngrok tunnel" /b cmd /c "ngrok http %PORT% --log=stdout --log-format=logfmt"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$url='';" ^
  "for ($i=0; $i -lt 60 -and -not $url; $i++) {" ^
  "  foreach ($port in @(4040,4041,4042)) {" ^
  "    try { $t = Invoke-RestMethod -UseBasicParsing \"http://127.0.0.1:$port/api/tunnels\"; $u = ($t.tunnels | Where-Object { $_.public_url -match '^https://' } | Select-Object -First 1 -ExpandProperty public_url); if ($u) { $url = $u; break } } catch {}" ^
  "  };" ^
  "  if (-not $url) { Start-Sleep -Seconds 1 }" ^
  "}" ^
  "if ($url) { Write-Host ('NGROK PUBLIC URL: ' + $url) } else { Write-Host 'NGROK URL not found. If ngrok printed ERR_NGROK_4018, verify your ngrok account and install a valid authtoken. You can also open http://127.0.0.1:4040 to inspect tunnels.' }"

echo.
echo Tunnel is running. Close this window or press CTRL+C to stop ngrok.
echo (Stop the server from the "EduSuite IMS Server" window.)
echo.

REM Keep this window alive while ngrok runs.
pause >nul
