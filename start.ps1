# Production Runner for AI Resume Studio (Windows PowerShell)
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"

Write-Host "Running database migrations..." -ForegroundColor Cyan
Push-Location $backendDir
.\.venv\Scripts\alembic.exe upgrade head
Pop-Location

Write-Host "Building Next.js production bundle..." -ForegroundColor Cyan
Push-Location $frontendDir
npm.cmd run build
Pop-Location

$backendJob = Start-Process -FilePath (Join-Path $backendDir ".venv\Scripts\uvicorn.exe") `
    -ArgumentList "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $backendDir -PassThru

$frontendJob = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "start" `
    -WorkingDirectory $frontendDir -PassThru

Write-Host "Production servers started: http://localhost:3000 and http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "Press Enter to stop..."
Read-Host | Out-Null

Stop-Process -Id $backendJob.Id -ErrorAction SilentlyContinue
Stop-Process -Id $frontendJob.Id -ErrorAction SilentlyContinue
