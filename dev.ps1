# Development Runner for AI Resume Studio (Windows PowerShell)
$ErrorActionPreference = "Stop"

Write-Host "Starting AI Resume Studio (Development Mode)..." -ForegroundColor Cyan

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"

if (-not (Test-Path (Join-Path $root ".env"))) {
    Copy-Item (Join-Path $root ".env.example") (Join-Path $root ".env")
    Write-Host "Created .env from .env.example" -ForegroundColor Yellow
}

# Start FastAPI Backend
$backendJob = Start-Process -FilePath (Join-Path $backendDir ".venv\Scripts\uvicorn.exe") `
    -ArgumentList "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
    -WorkingDirectory $backendDir -PassThru

# Start Next.js Frontend
$frontendJob = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory $frontendDir -PassThru

Write-Host "Backend running on http://127.0.0.1:8000 (PID $($backendJob.Id))" -ForegroundColor Green
Write-Host "Frontend running on http://localhost:3000 (PID $($frontendJob.Id))" -ForegroundColor Green
Write-Host "Press Enter to stop both servers..."
Read-Host | Out-Null

Stop-Process -Id $backendJob.Id -ErrorAction SilentlyContinue
Stop-Process -Id $frontendJob.Id -ErrorAction SilentlyContinue
