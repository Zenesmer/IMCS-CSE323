# IMCS Windows 11 Launcher
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting IMCS FastAPI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
$BackendProc = Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $Root `
    -PassThru

Write-Host "Starting IMCS React Frontend on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
$FrontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory (Join-Path $Root "frontend") `
    -PassThru

Write-Host "IMCS is running. Press Enter to stop both servers." -ForegroundColor Yellow
Read-Host | Out-Null

if (-not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force }
if (-not $FrontendProc.HasExited) { Stop-Process -Id $FrontendProc.Id -Force }
Write-Host "IMCS stopped cleanly."
