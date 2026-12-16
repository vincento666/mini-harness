# mini-harness 便携包（Windows）：裁剪运行时 + 依赖，产出 zip。
# 运行时不依赖系统 Python / uv / npm；构建期需要同架构的 Python >= 3.12、uv、npm。
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts\portable\build-windows.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\portable\build-windows.ps1 -Python C:\Python313\python.exe -OutDir dist
#
# 与 Unix 的差异：产物用 zip（Windows 没有 tar.gz 习惯）；脚本是 start.cmd / stop.cmd；
# 运行时布局 runtime\python.exe + runtime\Lib（Windows 的 sys.prefix 跟随 exe 所在目录）。
param(
    [string]$Python = "",
    [string]$OutDir = ""
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Repo = (Resolve-Path (Join-Path $ScriptDir "..\..")).Path
if (-not $OutDir) { $OutDir = Join-Path $Repo "dist" }

if (-not $Python) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $Python = (& py -3.13 -c "import sys; print(sys.executable)").Trim()
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        $Python = (Get-Command python).Source
    } else {
        throw "找不到 Python；用 -Python 指定解释器路径"
    }
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw "构建期需要 uv" }

$PyVersion = (& $Python -c "import sys; print('%d.%d' % sys.version_info[:2])").Trim()
$Prefix = (& $Python -c "import sys; print(sys.prefix)").Trim()
$Version = (Select-String -Path (Join-Path $Repo "pyproject.toml") -Pattern '^version = "(.*)"').Matches[0].Groups[1].Value
$Name = "mini-harness-$Version-windows-x86_64"
$Work = Join-Path ([System.IO.Path]::GetTempPath()) ("minihns-bundle-" + [guid]::NewGuid().ToString("N"))
$Stage = Join-Path $Work $Name
$Runtime = Join-Path $Stage "runtime"
$Site = Join-Path $Runtime "Lib\site-packages"

Write-Host "解释器：$Python（Python $PyVersion，prefix $Prefix）"
New-Item -ItemType Directory -Force -Path $Stage, $Runtime, (Join-Path $Stage "config"), (Join-Path $Stage "run"), (Join-Path $Stage "data"), $Site | Out-Null

# 1) 解释器与运行时 DLL（python313.dll / python3.dll / vcruntime 等）。
Copy-Item (Join-Path $Prefix "python.exe") $Runtime
Copy-Item (Join-Path $Prefix "python3*.dll") $Runtime -ErrorAction SilentlyContinue
Copy-Item (Join-Path $Prefix "vcruntime*.dll") $Runtime -ErrorAction SilentlyContinue
Copy-Item (Join-Path $Prefix "DLLs") (Join-Path $Runtime "DLLs") -Recurse

# 2) stdlib：拷 Lib 后裁剪（DLLs 是 _ssl / _socket 等二进制模块，必须保留）。
Copy-Item (Join-Path $Prefix "Lib") (Join-Path $Runtime "Lib") -Recurse
foreach ($dir in @("test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "pydoc_data", "venv", "site-packages")) {
    Remove-Item (Join-Path $Runtime "Lib\$dir") -Recurse -Force -ErrorAction SilentlyContinue
}
Get-ChildItem $Runtime -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force

# 3) 第三方依赖：uv sync 到构建期 venv 后整份拷贝（不重新解析索引）。
Push-Location $Repo
try {
    uv sync --frozen --no-dev --python $Python --quiet
    $VenvSite = Join-Path $Repo ".venv\Lib\site-packages"
    if (-not (Test-Path $VenvSite)) { throw "uv sync 后找不到 $VenvSite" }
    Copy-Item (Join-Path $VenvSite "*") $Site -Recurse -Force
} finally {
    Pop-Location
}
Remove-Item (Join-Path $Site "mini_harness") -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $Site "mini_harness-*.dist-info") -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $Site "_editable_impl_mini_harness.pth") -Force -ErrorAction SilentlyContinue
Get-ChildItem $Site -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force

# 4) 项目自身与 UI。
Copy-Item (Join-Path $Repo "src\mini_harness") $Site -Recurse
$Ui = Join-Path $Repo "shell\dist"
if (-not (Test-Path (Join-Path $Ui "index.html"))) {
    Push-Location (Join-Path $Repo "shell")
    try { npm ci --no-audit --no-fund; npm run build } finally { Pop-Location }
}
Copy-Item $Ui (Join-Path $Stage "ui") -Recurse

# 5) 启停脚本：转 CRLF，Windows 的 cmd 对 LF 兼容性不稳。
foreach ($file in @("start.cmd", "stop.cmd")) {
    $text = (Get-Content -Raw (Join-Path $ScriptDir $file)) -replace "`r?`n", "`r`n"
    [System.IO.File]::WriteAllText((Join-Path $Stage $file), $text, [System.Text.Encoding]::ASCII)
}

# 6) zip（实体化链接、无 Unix 权限位；Windows 上正合适）。
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$Zip = Join-Path $OutDir "$Name.zip"
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path $Stage -DestinationPath $Zip -CompressionLevel Optimal
$Size = [math]::Round((Get-Item $Zip).Length / 1MB, 1)
$Files = (Get-ChildItem $Stage -Recurse -File).Count
Write-Host "完成：$Zip（压缩后 $Size MB，解压后 $Files 个文件）"
Remove-Item $Work -Recurse -Force
