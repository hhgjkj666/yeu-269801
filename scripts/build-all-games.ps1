# 批量把 games\ 里的每个游戏工程打包成 exe，输出到 games_exe\<游戏名>\
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts\build-all-games.ps1 -DryRun
#   powershell -ExecutionPolicy Bypass -File scripts\build-all-games.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\build-all-games.ps1 -Force
#   powershell -ExecutionPolicy Bypass -File scripts\build-all-games.ps1 -Only 霓虹贪吃蛇
#
# 说明：
#   - 入口文件优先找 main.py，没有就找第一个 import pygame 的 .py
#   - 以下划线开头的目录（_压缩包 / _问题件 / _已上架）会被跳过
#   - 单个游戏打包失败不会中断其它游戏，最后统一汇总

param(
    [switch]$Force,
    [switch]$DryRun,
    [string[]]$Only = @(),
    [string]$Python = ""
)

$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)

$root = Get-Location
$gamesRoot = Join-Path $root "games"
$exeRoot = Join-Path $root "games_exe"
$workRoot = Join-Path $root ".build"

# -Python 用来指定「装了 PyInstaller 和游戏依赖的那个解释器」，
# 比如 PyQt5 游戏要指向装了 PyQt5 的 Python，而不是项目自己的 .venv
if ($Python -and (Test-Path -LiteralPath $Python)) {
    $python = (Resolve-Path -LiteralPath $Python).Path
}
else {
    $python = Join-Path $root ".venv\Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $python)) { $python = "python" }
}

if (-not (Test-Path -LiteralPath $gamesRoot)) {
    Write-Host "没有找到 games\ 目录。" -ForegroundColor Yellow
    exit 1
}

New-Item -ItemType Directory -Path $exeRoot -Force | Out-Null

# ---------------------------------------------------------------- 找游戏工程
$gameDirs = @(
    Get-ChildItem -LiteralPath $gamesRoot -Directory |
        Where-Object { -not $_.Name.StartsWith("_") } |
        Sort-Object Name
)

if ($Only.Count -gt 0) {
    $gameDirs = @($gameDirs | Where-Object { $Only -contains $_.Name })
}

if ($gameDirs.Count -eq 0) {
    Write-Host "games\ 下没有待打包的游戏工程。" -ForegroundColor Yellow
    Write-Host "先把同学交的压缩包放进 games\_压缩包\，再跑 scripts\import-games.ps1。"
    exit 0
}

# ---------------------------------------------------------------- 逐个打包
$report = @()
$pyInstallerChecked = $false
$pyInstallerOk = $false

foreach ($game in $gameDirs) {
    $name = $game.Name
    $outDir = Join-Path $exeRoot $name
    $exePath = Join-Path $outDir "$name.exe"

    # 找入口文件
    $entry = $null
    $mainPy = Join-Path $game.FullName "main.py"
    if (Test-Path -LiteralPath $mainPy) {
        $entry = Get-Item -LiteralPath $mainPy
    }
    if ($null -eq $entry) {
        $candidates = @(
            Get-ChildItem -LiteralPath $game.FullName -Filter *.py -File |
                Where-Object { (Get-Content -LiteralPath $_.FullName -Raw -ErrorAction SilentlyContinue) -match "(?m)^\s*(import|from)\s+(pygame|PyQt\d|PySide\d|tkinter)" }
        )
        if ($candidates.Count -eq 0) {
            $candidates = @(
                Get-ChildItem -LiteralPath $game.FullName -Filter *.py -File |
                    Where-Object { (Get-Content -LiteralPath $_.FullName -Raw -ErrorAction SilentlyContinue) -match "__main__" }
            )
        }
        if ($candidates.Count -eq 0) {
            $candidates = @(Get-ChildItem -LiteralPath $game.FullName -Filter *.py -File)
        }
        if ($candidates.Count -gt 0) { $entry = $candidates[0] }
    }

    if ($null -eq $entry) {
        $report += [pscustomobject]@{ Game = $name; Status = "跳过"; Note = "没找到可运行的 .py 入口" }
        continue
    }

    if ((Test-Path -LiteralPath $exePath) -and (-not $Force)) {
        $report += [pscustomobject]@{ Game = $name; Status = "跳过"; Note = "exe 已存在（加 -Force 覆盖）" }
        continue
    }

    if ($DryRun) {
        $report += [pscustomobject]@{ Game = $name; Status = "待打包"; Note = "入口 $($entry.Name) → games_exe\$name\$name.exe" }
        continue
    }

    # 第一次真正要打包时才检查 PyInstaller，全部跳过时就不必装
    if (-not $pyInstallerChecked) {
        $pyInstallerChecked = $true
        & $python -m PyInstaller --version *> $null
        $pyInstallerOk = ($LASTEXITCODE -eq 0)
        if ($pyInstallerOk) {
            Write-Host "使用解释器：$python" -ForegroundColor DarkGray
        }
        else {
            Write-Host "没有安装 PyInstaller，先执行：" -ForegroundColor Yellow
            Write-Host "  $python -m pip install pyinstaller pygame-ce"
        }
    }
    if (-not $pyInstallerOk) {
        $report += [pscustomobject]@{ Game = $name; Status = "失败"; Note = "环境里没有 PyInstaller" }
        continue
    }

    Write-Host "打包 $name（入口 $($entry.Name)）..." -ForegroundColor Cyan
    $workDir = Join-Path $workRoot $name
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null
    New-Item -ItemType Directory -Path $workDir -Force | Out-Null

    Push-Location -LiteralPath $game.FullName
    try {
        & $python -m PyInstaller --noconfirm --clean -F -w -n $name `
            --distpath $outDir --workpath $workDir --specpath $workDir `
            $entry.Name
        $code = $LASTEXITCODE
    }
    finally {
        Pop-Location
    }

    if ($code -eq 0 -and (Test-Path -LiteralPath $exePath)) {
        $bytes = (Get-Item -LiteralPath $exePath).Length
        if ($bytes -ge 1MB) {
            $sizeText = "$([math]::Round($bytes / 1MB, 1)) MB"
        }
        else {
            $sizeText = "$([math]::Round($bytes / 1KB, 0)) KB"
        }
        $report += [pscustomobject]@{ Game = $name; Status = "成功"; Note = "$sizeText → games_exe\$name\$name.exe" }
    }
    else {
        $report += [pscustomobject]@{ Game = $name; Status = "失败"; Note = "PyInstaller 返回 $code，看上面日志" }
    }
}

# ---------------------------------------------------------------- 汇总
Write-Host ""
Write-Host "===== 打包结果 =====" -ForegroundColor Green
$report | Format-Table -AutoSize

$failed = @($report | Where-Object { $_.Status -eq "失败" })
$ok = @($report | Where-Object { $_.Status -eq "成功" })
$pending = @($report | Where-Object { $_.Status -eq "待打包" })

if ($DryRun) {
    Write-Host "预览模式：$($pending.Count) 个待打包，去掉 -DryRun 就会真的执行。" -ForegroundColor Cyan
}
elseif ($ok.Count -gt 0) {
    Write-Host "成功 $($ok.Count) 个，产物在 games_exe\ 。" -ForegroundColor Green
    Write-Host "上架时在后台「可执行文件」里选对应的 exe 即可。"
}

if ($failed.Count -gt 0) {
    Write-Host "有 $($failed.Count) 个失败，常见原因：" -ForegroundColor Red
    Write-Host "  - 游戏依赖了没装的第三方库：先 pip install"
    Write-Host "  - 代码里写死了资源绝对路径：改用相对路径或 sys._MEIPASS"
    Write-Host "  - 用了多进程/多线程：可能需要 --onefile 换成 --onedir 再试"
    exit 1
}

exit 0
