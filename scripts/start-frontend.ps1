$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\..\frontend"

if (-not (Test-Path "node_modules")) {
  npm install
}

if (-not (Test-Path ".env.local")) {
  Copy-Item ".env.example" ".env.local"
}

Write-Host "Starting Next.js on http://127.0.0.1:3000"
npx next dev -H 127.0.0.1 -p 3000
