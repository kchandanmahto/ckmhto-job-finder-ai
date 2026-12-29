$ErrorActionPreference = "Stop"
$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$backupDir = Join-Path $PSScriptRoot "backups"
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
Copy-Item (Join-Path $PSScriptRoot "data\jobs.db") (Join-Path $backupDir "jobs-$timestamp.db")
Write-Host "Backup created in $backupDir"
