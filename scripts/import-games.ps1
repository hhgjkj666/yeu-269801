# 把 games\_压缩包\ 里的压缩包解压成一个个游戏工程目录
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts\import-games.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\import-games.ps1 -Force      # 覆盖已解压的
#   powershell -ExecutionPolicy Bypass -File scripts\import-games.ps1 -SevenZip "D:\7-Zip\7z.exe"
#
# 说明：
#   - 支持 .zip / .7z / .rar；.7z 和 .rar 需要 7-Zip（脚本会自动找常见安装位置）
#   - 解压目标：games\<压缩包同名文件夹>\
#   - 如果压缩包里只套了一层目录，会自动把内容提上来，避免 games\某游戏\某游戏\main.py

param(
    [switch]$Force,
    [string]$SevenZip = ""
)

$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)

$source = Join-Path (Get-Location) "games\_压缩包"
$gamesRoot = Join-Path (Get-Location) "games"

function Find-SevenZip {
    param([string]$Explicit)
    if ($Explicit -and (Test-Path -LiteralPath $Explicit)) { return $Explicit }
    $candidates = @(
        "E:\tools\7-Zip\7z.exe",
        "C:\Program Files\7-Zip\7z.exe",
        "C:\Program Files (x86)\7-Zip\7z.exe",
        "$env:LOCALAPPDATA\Programs\7-Zip\7z.exe"
    )
    foreach ($path in $candidates) {
        if (Test-Path -LiteralPath $path) { return $path }
    }
    $cmd = Get-Command "7z" -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return ""
}

$sevenZip = Find-SevenZip -Explicit $SevenZip

if (-not (Test-Path -LiteralPath $source)) {
    Write-Host "没有找到 games\_压缩包\ 目录。" -ForegroundColor Yellow
    exit 1
}

$archives = @(
    Get-ChildItem -LiteralPath $source -File |
        Where-Object { $_.Extension -in ".zip", ".7z", ".rar" } |
        Sort-Object Name
)

if ($archives.Count -eq 0) {
    Write-Host "games\_压缩包\ 里没有 .zip / .7z / .rar 文件。" -ForegroundColor Yellow
    Write-Host "把同学发来的压缩包原样放进去，再跑一次这个脚本。"
    exit 0
}

$done = @()
$skipped = @()
$failed = @()

foreach ($archive in $archives) {
    $name = [System.IO.Path]::GetFileNameWithoutExtension($archive.Name)
    $target = Join-Path $gamesRoot $name
    $ext = $archive.Extension.ToLower()

    if ($name.StartsWith("_")) {
        $skipped += [pscustomobject]@{ Name = $name; Reason = "以下划线开头，跳过" }
        continue
    }

    if ((Test-Path -LiteralPath $target) -and (-not $Force)) {
        $skipped += [pscustomobject]@{ Name = $name; Reason = "目录已存在（加 -Force 可覆盖）" }
        continue
    }

    if ($ext -ne ".zip" -and -not $sevenZip) {
        $failed += [pscustomobject]@{ Name = $name; Error = "解压 $ext 需要 7-Zip，用 -SevenZip 指定 7z.exe 路径" }
        continue
    }

    try {
        if (Test-Path -LiteralPath $target) {
            Remove-Item -LiteralPath $target -Recurse -Force
        }
        New-Item -ItemType Directory -Path $target | Out-Null

        Write-Host "解压 $($archive.Name) ..." -ForegroundColor Cyan
        if ($ext -eq ".zip") {
            Expand-Archive -LiteralPath $archive.FullName -DestinationPath $target -Force
        }
        else {
            & $sevenZip x $archive.FullName "-o$target" -y -bso0 -bsp0 | Out-Null
            if ($LASTEXITCODE -ne 0) {
                throw "7-Zip 返回 $LASTEXITCODE"
            }
        }

        # 压缩包里只套了一层目录时，把内容提上来
        $entries = @(Get-ChildItem -LiteralPath $target -Force | Where-Object { $_.Name -ne "__MACOSX" })
        if ($entries.Count -eq 1 -and $entries[0].PSIsContainer) {
            $inner = $entries[0]
            Get-ChildItem -LiteralPath $inner.FullName -Force | ForEach-Object {
                Move-Item -LiteralPath $_.FullName -Destination $target -Force
            }
            Remove-Item -LiteralPath $inner.FullName -Recurse -Force
        }

        $fileCount = @(Get-ChildItem -LiteralPath $target -Recurse -File).Count

        # 找入口：main.py 优先，其次是根目录里任意 .py
        $entry = ""
        if (Test-Path -LiteralPath (Join-Path $target "main.py")) {
            $entry = "main.py"
        }
        else {
            $pyFiles = @(Get-ChildItem -LiteralPath $target -Filter *.py -File)
            if ($pyFiles.Count -eq 0) {
                $pyFiles = @(Get-ChildItem -LiteralPath $target -Recurse -Filter *.py -File)
            }
            if ($pyFiles.Count -gt 0) { $entry = $pyFiles[0].Name }
        }

        $done += [pscustomobject]@{
            Name  = $name
            Type  = $ext
            Files = $fileCount
            Entry = $(if ($entry) { $entry } else { "（没找到）" })
        }
    }
    catch {
        $failed += [pscustomobject]@{ Name = $name; Error = $_.Exception.Message }
        if (Test-Path -LiteralPath $target) {
            Remove-Item -LiteralPath $target -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

Write-Host ""
if ($done.Count -gt 0) {
    Write-Host "已解压 $($done.Count) 个：" -ForegroundColor Green
    $done | Format-Table -AutoSize
}
if ($skipped.Count -gt 0) {
    Write-Host "跳过 $($skipped.Count) 个：" -ForegroundColor Yellow
    $skipped | Format-Table -AutoSize
}
if ($failed.Count -gt 0) {
    Write-Host "失败 $($failed.Count) 个：" -ForegroundColor Red
    $failed | Format-Table -AutoSize
    exit 1
}

Write-Host "下一步：先检查每个工程能不能跑（python <入口文件>），再打包："
Write-Host "  powershell -ExecutionPolicy Bypass -File scripts\build-all-games.ps1 -DryRun" -ForegroundColor Cyan
