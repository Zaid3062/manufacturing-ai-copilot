$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build -d
if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed; check Docker Desktop and logs." }
docker compose ps
Write-Host "Open http://localhost:5173 after services become healthy."
Write-Host "API: http://localhost:8000/docs"
