$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\..\backend"

if (-not (Test-Path ".venv")) {
  python -m venv .venv
  .\.venv\Scripts\pip install -r requirements.txt
}

if (-not (Test-Path ".env")) {
  Copy-Item ".env.example" ".env"
}

.\.venv\Scripts\python scripts\init_db.py
Write-Host "Starting FastAPI on http://127.0.0.1:8000"
.\.venv\Scripts\uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
