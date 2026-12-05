# 备份数据库与上传文件
# 用法：powershell -ExecutionPolicy Bypass -File scripts\backup.ps1 [-OutDir D:\backup]

param(
    [string]$OutDir = "backups"
)

$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)

$stamp = Get-Date -Format "yyyyMMdd-HHmm"
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
$zip = Join-Path $OutDir "gamehub-$stamp.zip"

$items = @()
if (Test-Path "db.sqlite3") { $items += "db.sqlite3" }
if (Test-Path "media") { $items += "media" }

if ($items.Count -eq 0) {
    Write-Host "没有找到可备份的数据。" -ForegroundColor Yellow
    exit 0
}

Compress-Archive -Path $items -DestinationPath $zip -Force
Write-Host "已备份到 $zip" -ForegroundColor Green
Write-Host "提醒：还要另外保存 .env 里的 DJANGO_SECRET_KEY。"
