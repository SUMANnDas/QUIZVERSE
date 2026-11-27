# Stops QUIZVERSE Backend and Frontend processes started by start_local.ps1
$Root = Split-Path -Parent $PSScriptRoot
$PidFile = "$Root\.quizverse_pids.json"

if (Test-Path $PidFile) {
    try {
        $data = Get-Content $PidFile -Raw | ConvertFrom-Json
        foreach ($prop in @("backend_pid", "frontend_pid")) {
            $procId = $data.$prop
            if ($procId) {
                Write-Host "Stopping $prop ($procId)..." -ForegroundColor Cyan
                & taskkill /PID $procId /T /F 2>$null | Out-Null
            }
        }
    } catch {}
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}

Write-Host "QUIZVERSE servers stopped." -ForegroundColor Green
