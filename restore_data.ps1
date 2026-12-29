param(
    [Parameter(Mandatory=$true)]
    [string]$BackupFile
)

$ErrorActionPreference = "Stop"
$backupPath = (Resolve-Path $BackupFile).Path
$databasePath = Join-Path $PSScriptRoot "data\jobs.db"

if (-not (Test-Path $databasePath)) {
    throw "Current database was not found: $databasePath"
}
$integrity = python -c "import sqlite3, sys; c=sqlite3.connect(sys.argv[1]); print(c.execute('PRAGMA integrity_check').fetchone()[0])" $backupPath
if ($integrity -ne "ok") {
    throw "Backup integrity check failed: $integrity"
}
$preRestorePath = "$databasePath.pre-restore"
Copy-Item $databasePath $preRestorePath -Force
Copy-Item $backupPath $databasePath -Force
$postIntegrity = python -c "import sqlite3, sys; c=sqlite3.connect(sys.argv[1]); print(c.execute('PRAGMA integrity_check').fetchone()[0])" $databasePath
if ($postIntegrity -ne "ok") {
    Copy-Item $preRestorePath $databasePath -Force
    throw "Restored database failed integrity check. The previous database was restored."
}
Write-Host "Backup restored. Pre-restore database copy: $preRestorePath"
