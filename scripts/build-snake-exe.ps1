# 把示例游戏打包成 Windows exe
# 用法：powershell -ExecutionPolicy Bypass -File scripts\build-snake-exe.ps1

$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)

$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --upgrade pygame-ce pyinstaller

Push-Location "games_src\neon_snake"
& $python test_logic.py
& $python -m PyInstaller -F -w -n "霓虹贪吃蛇" --clean main.py
Pop-Location

$exe = "games_src\neon_snake\dist\霓虹贪吃蛇.exe"
if (Test-Path $exe) {
    Write-Host "打包完成：$exe" -ForegroundColor Green
    Write-Host "把它上传到后台的「可执行文件」字段，或放到网盘后填「外部下载链接」。"
} else {
    Write-Host "打包失败，请检查上面的报错。" -ForegroundColor Red
}
