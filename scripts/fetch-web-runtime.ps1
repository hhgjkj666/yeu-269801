# 把 pygbag 的 WebAssembly 运行时下载到本地，供站点自托管
#
# 为什么要这一步：
#   pygbag 生成的 index.html 默认从 https://pygame-web.github.io/cdn/... 加载
#   约 20MB 的 CPython/pygame 运行时。国内访问 GitHub Pages 常常很慢或被重置，
#   页面会永远停在 "Loading, please wait ..."。
#   把运行时放到 media\web\_runtime\ 后，构建脚本会自动把 index.html 指向本机。
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts\fetch-web-runtime.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\fetch-web-runtime.ps1 -Force

param(
    [string]$Version = "0.9.3",
    [switch]$Force
)

$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)

$base = "https://pygame-web.github.io/cdn/$Version"
$dest = Join-Path (Get-Location) "media\web\_runtime\$Version"
New-Item -ItemType Directory -Path (Join-Path $dest "cpython312") -Force | Out-Null

$cdnRoot = "https://pygame-web.github.io/cdn"
$files = @(
    @{ url = "$base/pythons.js";            out = "pythons.js" },
    @{ url = "$base/empty.html";            out = "empty.html" },
    @{ url = "$base/empty.ogg";             out = "empty.ogg" },
    @{ url = "$base/cpythonrc.py";          out = "cpythonrc.py" },
    @{ url = "$base/cpython312/main.js";    out = "cpython312\main.js" },
    @{ url = "$base/cpython312/main.data";  out = "cpython312\main.data" },
    @{ url = "$base/cpython312/main.wasm";  out = "cpython312\main.wasm" },
    # 这两个在版本目录的上一层，pythons.js 用 ../ 引用
    @{ url = "$cdnRoot/vtx.js";             out = "..\vtx.js" },
    @{ url = "$cdnRoot/vt.js";              out = "..\vt.js" },
    @{ url = "$cdnRoot/vt/xterm.js";        out = "..\vt\xterm.js" },
    @{ url = "$cdnRoot/vt/xterm.css";       out = "..\vt\xterm.css" },
    @{ url = "$cdnRoot/vt/xterm-addon-image.js"; out = "..\vt\xterm-addon-image.js" },
    # 包清单：运行时启动时必然去要，缺了就永远停在 Loading（而且它是远程地址，
    # 所以 index.html 里那段 fetch 拦截也要靠这个本地副本兜底）
    @{ url = "$cdnRoot/index-$Version-cp312.json"; out = "index-$Version-cp312.json" },
    # 真正的 pygame 运行时：CPython 里没有内置 pygame，启动时按清单现取
    @{ url = "$cdnRoot/cp312/pygame_ce-2.5.7-cp312-cp312-wasm32_bi_emscripten.whl"; out = "cp312\pygame_ce-2.5.7-cp312-cp312-wasm32_bi_emscripten.whl" },
    # numpy 给用到 surfarray / sndarray 的游戏（不装的话只有在游戏真用到时才报错）
    @{ url = "$cdnRoot/cp312/numpy-2.0.2-cp312-cp312-pyodide_2024_0_wasm32.whl"; out = "cp312\numpy-2.0.2-cp312-cp312-pyodide_2024_0_wasm32.whl" }
)

$ok = 0
$failed = 0
foreach ($file in $files) {
    $target = [System.IO.Path]::GetFullPath((Join-Path $dest $file.out))
    New-Item -ItemType Directory -Path (Split-Path $target) -Force | Out-Null
    if ((Test-Path -LiteralPath $target) -and -not $Force) {
        Write-Host "已有 $($file.out)，跳过（-Force 覆盖）" -ForegroundColor DarkGray
        $ok++
        continue
    }
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        Invoke-WebRequest $file.url -OutFile $target -UseBasicParsing -TimeoutSec 900
        $size = [math]::Round((Get-Item $target).Length / 1MB, 2)
        Write-Host ("{0,-22} {1,7:N2} MB  {2,5:N1}s" -f $file.out, $size, $sw.Elapsed.TotalSeconds) -ForegroundColor Green
        $ok++
    }
    catch {
        Write-Host "失败 $($file.url)：$($_.Exception.Message)" -ForegroundColor Red
        $failed++
    }
}

# 清单里的 "-CDN-" 是绝对远程地址（决定 wheel 从哪取），改成本站路径
$manifest = Join-Path $dest "index-$Version-cp312.json"
if (Test-Path -LiteralPath $manifest) {
    $json = [System.IO.File]::ReadAllText($manifest, [System.Text.Encoding]::UTF8)
    $localBase = '"/media/web/_runtime/' + $Version + '/"'
    $json = $json.Replace('"https://pygame-web.github.io/cdn/"', $localBase)
    [System.IO.File]::WriteAllText($manifest, $json, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host "清单已改成本地路径：$localBase" -ForegroundColor DarkGray
}

Write-Host ""
if ($failed -gt 0) {
    Write-Host "有 $failed 个文件没下下来。网络慢的话可以挂 VPN 后重跑；已经有 VPN 时也可以手动从" -ForegroundColor Yellow
    Write-Host "  $base/  下载同样的文件放到 $dest"
    exit 1
}

$total = [math]::Round(((Get-ChildItem $dest -Recurse -File | Measure-Object Length -Sum).Sum / 1MB), 1)
Write-Host "运行时已就绪：$dest（共 $total MB，$ok 个文件）" -ForegroundColor Green
Write-Host "之后跑 build-web.ps1 构建的网页版会自动指向 /media/web/_runtime/$Version/"
