$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\..\backend"
.\.venv\Scripts\pytest -q
