$ErrorActionPreference = "Stop"
# Trigger a Sportsbikeshop collection via admin API (default local credentials).
$login = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/admin/login" `
  -ContentType "application/json" `
  -Body (@{ username = "admin"; password = "changeme" } | ConvertTo-Json)

$headers = @{ Authorization = "Bearer $($login.access_token)" }
$job = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/admin/collections" `
  -Headers $headers -ContentType "application/json" `
  -Body (@{ retailer_slug = "sportsbikeshop"; query = "helmet"; max_items = 10 } | ConvertTo-Json)

Write-Host "Started job $($job.id) status=$($job.status)"
Start-Sleep -Seconds 15
$logs = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/admin/collections/$($job.id)/logs" -Headers $headers
$logs | ForEach-Object { Write-Host "$($_.level): $($_.message)" }
