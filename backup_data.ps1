$ErrorActionPreference = "Stop"
$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$backupDir = Join-Path $PSScriptRoot "backups"
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
Copy-Item (Join-Path $PSScriptRoot "data\jobs.db") (Join-Path $backupDir "jobs-$timestamp.db")
$backupFile = Join-Path $backupDir "jobs-$timestamp.db"
python -c "import sqlite3, sys; c=sqlite3.connect(sys.argv[1]); print(c.execute('PRAGMA integrity_check').fetchone()[0])" $backupFile
Write-Host "Backup created in $backupDir"
