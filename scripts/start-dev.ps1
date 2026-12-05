# 本地开发启动脚本
# 用法：powershell -ExecutionPolicy Bypass -File scripts\start-dev.ps1

$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)

$python = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Host "没有找到虚拟环境，正在创建..." -ForegroundColor Yellow
    python -m venv .venv
    & $python -m pip install --upgrade pip
    & $python -m pip install -r requirements.txt
}

Write-Host "迁移数据库..." -ForegroundColor Cyan
& $python manage.py migrate

Write-Host "启动开发服务器：http://127.0.0.1:8000/" -ForegroundColor Green
& $python manage.py runserver 127.0.0.1:8000
