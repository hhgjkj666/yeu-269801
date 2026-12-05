@echo off
chcp 65001 >nul
title 桌宠 一键启动 (原版全功能)

cd /d "%~dp0"

if not exist "pet.py" (
    echo [错误] 找不到 pet.py！
    pause
    exit /b 1
)

set "PY_CMD=%~dp0python.exe"

if not exist "%PY_CMD%" (
    echo [错误] 找不到当前目录下的 python.exe！
    pause
    exit /b 1
)

echo 正在启动桌宠...
"%PY_CMD%" pet.py

if errorlevel 1 (
    pause
)

endlocal