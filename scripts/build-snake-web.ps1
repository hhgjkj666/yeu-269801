# 把示例游戏打包成网页版（pygbag）
# 用法：powershell -ExecutionPolicy Bypass -File scripts\build-snake-web.ps1

$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)

$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --upgrade pygame-ce pygbag

Push-Location "games_src\neon_snake"
& $python -m pygbag --build main.py
Pop-Location

$web = "games_src\neon_snake\build\web"
if (Test-Path $web) {
    $target = "media\web\neon-snake"
    New-Item -ItemType Directory -Path $target -Force | Out-Null
    Copy-Item "$web\*" $target -Recurse -Force
    Write-Host "网页版已复制到 $target" -ForegroundColor Green
    Write-Host "在后台把「网页试玩地址」填成 /media/web/neon-snake/index.html 即可。"
} else {
    Write-Host "打包失败，请检查上面的报错。" -ForegroundColor Red
}
