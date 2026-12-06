# 把一个 pygame 游戏编译成 WebAssembly（网页版），产物放到 media\web\<名字>\
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts\build-web.ps1 -Game games_src\neon_snake
#   powershell -ExecutionPolicy Bypass -File scripts\build-web.ps1 -All
#
# 说明：
#   - 只支持 pygame / pygame-ce；PyQt5、tkinter 这类桌面库编译不了
#   - 用 .venv-web 里的 pygbag（脚本会自动装）
#   - 必须开 PYTHONUTF8=1，否则 pygbag 读中文源码会按 GBK 解码报错
#   - 游戏主循环要 async（pygbag 的要求），参考 games_src\neon_snake\main.py

param(
    [string]$Game = "",
    [string]$Entry = "main.py",
    [string]$Name = "",
    [string[]]$Exclude = @(),
    [switch]$SkipSoundCheck,
    [switch]$NoCjkFont,
    [switch]$All,
    [switch]$Force
)

# 用 powershell.exe -File 调用时，`-Exclude a,b` 会被当成一个字符串，
# 这里统一按逗号拆开，两种写法都能用
$Exclude = @($Exclude | ForEach-Object { $_ -split "," } | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() })

$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)

$root = Get-Location
$webVenv = Join-Path $root ".venv-web"
$webRoot = Join-Path $root "media\web"

function Ensure-Pygbag {
    # 本机的 .venv-web\Scripts\python.exe 会静默失败（退出码 5、无输出），但包是好的。
    # 这种情况下退回 scripts\pyweb.cmd：3.10 基础解释器 + PYTHONPATH 挂 venv 的包。
    $venvPython = Join-Path $webVenv "Scripts\python.exe"
    if (Test-Path -LiteralPath $venvPython) {
        & $venvPython -c "import pygbag" 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) {
            $fallback = Join-Path $root "scripts\pyweb.cmd"
            & $fallback -c "import pygbag" 2>$null | Out-Null
            if ($LASTEXITCODE -eq 0) {
                Write-Host "注意：.venv-web 的 python.exe 不可用，改用 scripts\pyweb.cmd" -ForegroundColor Yellow
                return $fallback
            }
        }
    }
    if (-not (Test-Path -LiteralPath (Join-Path $webVenv "Scripts\python.exe"))) {
        Write-Host "创建 .venv-web 并安装 pygbag..." -ForegroundColor Cyan
        & "E:\code\origian\python310\python.exe" -m venv $webVenv
        & (Join-Path $webVenv "Scripts\python.exe") -m pip install --no-cache-dir pygbag pygame-ce -i https://pypi.org/simple --timeout 30 | Out-Null
    }
    $python = Join-Path $webVenv "Scripts\python.exe"
    & $python -c "import pygbag" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "安装 pygbag..." -ForegroundColor Cyan
        & $python -m pip install --no-cache-dir pygbag pygame-ce -i https://pypi.org/simple --timeout 30 | Out-Null
    }
    return $python
}

function Build-Game {
    param(
        [string]$Folder,
        [string]$Python,
        [string]$EntryFile = "main.py",
        [string]$OutName = "",
        [string[]]$Exclude = @(),
        [switch]$SkipSoundCheck
    )

    $name = Split-Path $Folder -Leaf
    if ($OutName) { $name = $OutName }
    $entry = Join-Path $Folder $EntryFile
    if (-not (Test-Path -LiteralPath $entry)) {
        Write-Host "跳过 $name：没有 $EntryFile" -ForegroundColor Yellow
        return $null
    }

    # 复制一份到 .build-web\<名字>\ 再编译：不往同学的原目录里写 build/，
    # 也方便剔除没用上的大文件（pygbag 遇到不支持的音频会直接报错）
    $stage = Join-Path $root ".build-web\$name"
    if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
    New-Item -ItemType Directory -Path $stage -Force | Out-Null
    Get-ChildItem -Path $Folder -Force | ForEach-Object {
        Copy-Item -Path $_.FullName -Destination $stage -Recurse -Force -ErrorAction Stop
    }
    Remove-Item (Join-Path $stage "__pycache__") -Recurse -Force -ErrorAction SilentlyContinue
    foreach ($pattern in $Exclude) {
        Get-ChildItem -Path $stage -Recurse -File -Filter $pattern -ErrorAction SilentlyContinue |
            ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force }
    }

    # pygbag 只认名叫 main.py 的入口；网页版入口不是 main.py 时，
    # 在暂存副本里换名字（同学的原目录一个字都不动）
    $stagedEntry = $EntryFile
    if ($EntryFile -ne "main.py") {
        if (Test-Path -LiteralPath (Join-Path $stage "main.py")) {
            Move-Item -LiteralPath (Join-Path $stage "main.py") -Destination (Join-Path $stage "main_desktop.py") -Force
        }
        Move-Item -LiteralPath (Join-Path $stage $EntryFile) -Destination (Join-Path $stage "main.py") -Force
        $stagedEntry = "main.py"
    }

    # 中文方块修复：浏览器里的 pygame 没有系统字体，SysFont("simhei") 会退回
    # 只有 ASCII 的内置字体（中文全变 ▯）。这里把中文字体按游戏实际用到的汉字
    # 裁成小文件塞进包里，并在入口最前面打一个 SysFont 补丁 —— 同学的代码不用改。
    if (-not $NoCjkFont) {
        $fontSource = "C:\Windows\Fonts\simhei.ttf"
        $subsetter = Join-Path $root "scripts\subset-cjk-font.py"
        $cjkFile = Join-Path $stage "_cjk.ttf"
        if ((Test-Path -LiteralPath $fontSource) -and (Test-Path -LiteralPath $subsetter)) {
            & $Python $subsetter $fontSource $stage $cjkFile | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkGray }
            if (Test-Path -LiteralPath $cjkFile) {
                $shim = @'
# ---- 平台注入：浏览器里没有系统字体，中文会变成方块，这里把字体入口指到包内字体 ----
# 注意：这里绝对不要提前 import numpy / pygame.mixer 之类。
# 它们会触发 wheel 安装或音频初始化，把 SDL 视频驱动重置掉，
# 之后游戏自己 set_mode 就会报 "The video driver did not add any displays"。
try:
    import os as _os
    import pygame.font as _pf
    _here = _os.path.dirname(_os.path.abspath(__file__)) if "__file__" in globals() else "."
    _cjk = _os.path.join(_here, "_cjk.ttf")
    if not _os.path.exists(_cjk):
        _cjk = "_cjk.ttf"
    if _os.path.exists(_cjk):
        # 1) SysFont / match_font("simhei") 在浏览器里查不到系统字体，直接指向包内字体
        _pf.match_font = lambda name, bold=False, italic=False: _cjk
        # 2) Font(None, size)（默认字体只有 ASCII）也换成包内字体
        _Font = _pf.Font

        class _CjkFont(_Font):
            def __init__(self, file, size, *args, **kwargs):
                try:
                    if file is None or not _os.path.exists(str(file)):
                        file = _cjk
                except Exception:
                    file = _cjk
                super().__init__(file, size, *args, **kwargs)

        _pf.Font = _CjkFont

        # 3) pygame.sysfont 里绑了自己的 match_font/Font 引用，改 pygame.font
        #    对它无效（SysFont 会绕过去用默认字体），所以这里直接把它换掉
        def _SysFont(name, size, bold=False, italic=False, constructor=None):
            f = _CjkFont(_cjk, size)
            try:
                f.set_bold(bold)
                f.set_italic(italic)
            except Exception:
                pass
            return f

        _pf.SysFont = _SysFont
        try:
            import pygame.sysfont as _sf
            _sf.SysFont = _SysFont
        except Exception:
            pass
except Exception:
    pass
# ---- end ----
'@
                $entryPath = Join-Path $stage "main.py"
                $body = [System.IO.File]::ReadAllText($entryPath, [System.Text.Encoding]::UTF8)
                $lines = @($body -split "`r?`n")
                # from __future__ 必须待在最前面，补丁插在它之后
                $insertAt = 0
                $limit = [Math]::Min(20, $lines.Count)
                for ($i = 0; $i -lt $limit; $i++) {
                    if ($lines[$i] -match '^\s*from\s+__future__\s+import') { $insertAt = $i + 1 }
                }
                $head = @(); if ($insertAt -gt 0) { $head = $lines[0..($insertAt - 1)] }
                $tail = @(); if ($insertAt -lt $lines.Count) { $tail = $lines[$insertAt..($lines.Count - 1)] }
                $newText = (@($head) + @($shim) + @($tail)) -join "`n"
                [System.IO.File]::WriteAllText($entryPath, $newText, (New-Object System.Text.UTF8Encoding($false)))
            }
        }
    }

    Write-Host "编译 $name（入口 $EntryFile）..." -ForegroundColor Cyan
    $env:PYTHONUTF8 = "1"       # pygbag 读源码用系统默认编码，中文必须靠这个
    $pyArgs = @("-m", "pygbag", "--build", "--ume_block", "0")
    if ($SkipSoundCheck) { $pyArgs += "--disable-sound-format-error" }
    $pyArgs += $stagedEntry
    Push-Location -LiteralPath $stage
    try {
        & $Python @pyArgs | Out-Null
        $code = $LASTEXITCODE
    }
    finally {
        Pop-Location
    }

    $buildWeb = Join-Path $stage "build\web"
    if ($code -ne 0 -or -not (Test-Path -LiteralPath $buildWeb)) {
        Write-Host "  失败，检查上面的输出" -ForegroundColor Red
        return $null
    }

    $target = Join-Path $webRoot $name
    if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
    New-Item -ItemType Directory -Path $target -Force | Out-Null
    Copy-Item (Join-Path $buildWeb "*") $target -Recurse -Force

    # 运行时默认从 GitHub Pages 拉，国内会卡在 Loading；
    # 本地有镜像就改成自托管路径
    $runtime = "公共 CDN"
    $runtimeDir = Join-Path $webRoot "_runtime\0.9.3"
    if (Test-Path -LiteralPath $runtimeDir) {
        $indexPath = Join-Path $target "index.html"
        $html = [System.IO.File]::ReadAllText($indexPath, [System.Text.Encoding]::UTF8)
        $html = $html -replace "https://pygame-web\.github\.io/cdn/\d+\.\d+\.\d+/", "/media/web/_runtime/0.9.3/"

        # 页面里的字符串改成本地路径还不够：运行时内部的 Python 引导代码会自己拼
        # https://pygame-web.github.io/cdn/index-<ver>-cp<abi>.json 去要包清单，
        # 这个地址写死在 wasm 里，改不动。所以在 fetch 这一层做重写，让它落到本地镜像。
        if ($html -notmatch "local-cdn") {
            $shim = @'
<script>
/* offline shim: 把运行时内部拼出来的公共 CDN 地址改写到本地镜像 */
(function () {
  var REMOTE = "https://pygame-web.github.io/cdn/";
  var LOCAL = "/media/web/_runtime/0.9.3/";
  if (!window.fetch) return;
  var raw = window.fetch;
  window.fetch = function (input, init) {
    try {
      var url = typeof input === "string" ? input : (input && input.url);
      if (url && url.indexOf(REMOTE) === 0) {
        var local = LOCAL + url.slice(REMOTE.length);
        console.log("[local-cdn]", url, "->", local);
        return raw.call(this, local, init);
      }
    } catch (e) {}
    return raw.apply(this, arguments);
  };
})();
</script>
'@
            $html = $html -replace '(<html[^>]*>)', ('$1' + $shim)
        }

        # CDN 上本来就没有这两个文件（404），留着只会在控制台刷错误
        $html = $html -replace '\s*<script src="[^"]*browserfs\.min\.js"></script>', ''

        # pygbag 默认：itch.zone 走 <bundle>.apk（zip），其它走 <bundle>.tar.gz。
        # 仓库只保留 .apk（tar.gz 已被瘦身删掉，且 CDN 给它加 Content-Encoding: gzip
        # 会让浏览器透明解压成裸 tar，pygbag 报 tarfile.ReadError）。
        # 这里恒走 apk 分支，见 scripts\patch-bundle-zip.py 的说明。
        $html = $html -replace [regex]::Escape("if platform.window.location.host.find('.itch.zone')>0:"), "if True:  # 统一走 apk（zip）分支：tar.gz 不再随仓库分发"

        [System.IO.File]::WriteAllText($indexPath, $html, (New-Object System.Text.UTF8Encoding($false)))
        $runtime = "本地自托管"
    }

    return [pscustomobject]@{
        Game    = $name
        Url     = "/media/web/$name/index.html"
        Runtime = $runtime
        Size    = [math]::Round(((Get-ChildItem $target -Recurse -File | Measure-Object Length -Sum).Sum / 1KB), 0)
    }
}

$python = Ensure-Pygbag
$results = @()

if ($All) {
    $folders = @()
    foreach ($base in @("games", "games_src")) {
        $dir = Join-Path $root $base
        if (Test-Path -LiteralPath $dir) {
            $folders += Get-ChildItem -LiteralPath $dir -Directory |
                Where-Object { -not $_.Name.StartsWith("_") } |
                ForEach-Object { $_.FullName }
        }
    }
    foreach ($folder in $folders) {
        $result = Build-Game -Folder $folder -Python $python
        if ($result) { $results += $result }
    }
}
elseif ($Game) {
    $folder = (Resolve-Path -LiteralPath $Game).Path
    $result = Build-Game -Folder $folder -Python $python -EntryFile $Entry -OutName $Name -Exclude $Exclude -SkipSoundCheck:$SkipSoundCheck
    if ($result) { $results += $result }
}
else {
    Write-Host "用法：scripts\build-web.ps1 -Game games\<游戏目录>   或   -All" -ForegroundColor Yellow
    exit 1
}

Write-Host ""
if ($results.Count -eq 0) {
    Write-Host "没有生成任何网页版。" -ForegroundColor Yellow
    exit 1
}

Write-Host "===== 网页版构建结果 =====" -ForegroundColor Green
$results | Format-Table -AutoSize
Write-Host "把上面的 Url 填到后台游戏的「网页试玩地址」里，详情页就会出现「开始游戏」按钮。"
if ($results[0].Runtime -eq "本地自托管") {
    Write-Host "运行时已自托管，断网机房也能跑。" -ForegroundColor DarkGray
} else {
    Write-Host "注意：还在用公共 CDN，国内可能卡在 Loading；先跑 scripts\fetch-web-runtime.ps1 再重新构建。" -ForegroundColor Yellow
}
exit 0
