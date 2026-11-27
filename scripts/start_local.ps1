# QUIZVERSE One-Click Local Startup Script (Windows PowerShell)
param(
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "   QUIZVERSE — One-Click Assessment Platform      " -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

# 1. Ensure .env exists with CSPRNG secrets if missing
if (!(Test-Path "$Root\.env")) {
    Write-Host "[1/5] Generating .env from .env.example..." -ForegroundColor Yellow
    $pyExe = if (Test-Path "$Root\.venv\Scripts\python.exe") { "$Root\.venv\Scripts\python.exe" } else { "python" }
    & $pyExe -c "import secrets, pathlib; r=pathlib.Path(r'$Root'); t=(r/'.env.example').read_text(encoding='utf-8'); t=t.replace('CHANGE_ME_TO_A_64_CHAR_CRYPTOGRAPHICALLY_RANDOM_SECRET_KEY', secrets.token_urlsafe(48)).replace('CHANGE_ME_TO_A_DIFFERENT_64_CHAR_RANDOM_REFRESH_SECRET_KEY', secrets.token_urlsafe(48)).replace('CHANGE_ME_TO_A_32_CHAR_CSRF_SECRET', secrets.token_urlsafe(32)).replace('CHANGE_ME_CV_INTERNAL_SHARED_KEY', secrets.token_urlsafe(32)); (r/'.env').write_text(t, encoding='utf-8')"
}

# 2. Check Python venv & frontend node_modules
$VenvPython = "$Root\.venv\Scripts\python.exe"
if (!(Test-Path $VenvPython)) {
    throw "Virtual environment not found at $VenvPython. Run setup instructions in README.md first."
}
if (!(Test-Path "$Root\frontend\node_modules")) {
    Write-Host "[2/5] Installing frontend packages..." -ForegroundColor Yellow
    Push-Location "$Root\frontend"
    npm install --no-audit --no-fund
    Pop-Location
}

# 3. Verify MongoDB is reachable on 127.0.0.1:27017
function Test-PortOpen {
    param([string]$TargetHost, [int]$Port)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect($TargetHost, $Port, $null, $null)
        $ok = $iar.AsyncWaitHandle.WaitOne(700, $false)
        if ($ok -and $client.Connected) { $client.EndConnect($iar); return $true }
        return $false
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

if (!(Test-PortOpen -TargetHost "127.0.0.1" -Port 27017)) {
    Write-Host "[Warning] MongoDB not detected on 127.0.0.1:27017. Please ensure MongoDB Service is running." -ForegroundColor Red
}

# 4. Idempotent DB initialization & seed
Write-Host "[2/5] Verifying MongoDB schema & curated seed bank..." -ForegroundColor Cyan
$env:PYTHONPATH = "$Root\backend;$Root"
& $VenvPython "$Root\scripts\seed_db.py"

$PidFile = "$Root\.quizverse_pids.json"
$Tracked = @{ backend_pid = $null; frontend_pid = $null }
if (Test-Path $PidFile) {
    try {
        $prev = Get-Content $PidFile -Raw | ConvertFrom-Json
        if ($prev.backend_pid) { $Tracked["backend_pid"] = $prev.backend_pid }
        if ($prev.frontend_pid) { $Tracked["frontend_pid"] = $prev.frontend_pid }
    } catch {}
}

# 5. Start Backend API (port 8000) if not already listening
if (!(Test-PortOpen -TargetHost "127.0.0.1" -Port 8000)) {
    Write-Host "[3/5] Starting Backend API on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
    $BackendProc = Start-Process -FilePath $VenvPython `
        -ArgumentList "-m", "uvicorn", "app.main:app", "--app-dir", "$Root\backend", "--host", "127.0.0.1", "--port", "8000" `
        -WorkingDirectory $Root `
        -WindowStyle Minimized `
        -PassThru
    $Tracked["backend_pid"] = $BackendProc.Id
} else {
    Write-Host "[3/5] Backend API already running on port 8000." -ForegroundColor Green
}

# 6. Start Frontend Dev Server (port 5173) if not already listening
if (!(Test-PortOpen -TargetHost "127.0.0.1" -Port 5173)) {
    Write-Host "[4/5] Starting Frontend UI on http://localhost:5173 ..." -ForegroundColor Cyan
    $FrontendProc = Start-Process -FilePath "cmd.exe" `
        -ArgumentList "/c", "cd /d `"$Root\frontend`" && npm run dev -- --host 127.0.0.1 --port 5173" `
        -WorkingDirectory "$Root\frontend" `
        -WindowStyle Minimized `
        -PassThru
    $Tracked["frontend_pid"] = $FrontendProc.Id
} else {
    Write-Host "[4/5] Frontend UI already running on port 5173." -ForegroundColor Green
}

$Tracked | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

# 7. Wait until services respond
Write-Host "[5/5] Waiting for QUIZVERSE services to become healthy..." -ForegroundColor Cyan
$Ready = $false
for ($i = 0; $i -lt 35; $i++) {
    if ((Test-PortOpen -TargetHost "127.0.0.1" -Port 8000) -and (Test-PortOpen -TargetHost "127.0.0.1" -Port 5173)) {
        try {
            $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -UseBasicParsing -TimeoutSec 2
            if ($resp.StatusCode -eq 200) {
                $Ready = $true
                break
            }
        } catch {}
    }
    Start-Sleep -Milliseconds 600
}

if (!$Ready) {
    throw "Services did not respond in time on ports 8000 / 5173."
}

Write-Host ""
Write-Host "QUIZVERSE is LIVE at http://localhost:5173" -ForegroundColor Green
Write-Host "API Docs: http://127.0.0.1:8000/api/docs" -ForegroundColor Gray
Write-Host "Run STOP_QUIZVERSE.bat anytime to stop background servers." -ForegroundColor Gray

if (!$NoBrowser) {
    Start-Process "http://localhost:5173"
}
