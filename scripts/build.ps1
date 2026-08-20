param([switch]$SkipInstaller)

$ErrorActionPreference = "Stop"
$Version = "1.0.0"
$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $ProjectRoot

if ($env:OS -ne "Windows_NT") {
    throw "Windows 安装包必须在 Windows 10/11 x64 环境中构建。"
}

$BuildVenv = Join-Path $ProjectRoot ".venv-build"
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3.12 -m venv $BuildVenv
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python -m venv $BuildVenv
} else {
    throw "未找到 Python 3.12。请先从 python.org 安装 64 位 Python。"
}

$BuildPython = Join-Path $BuildVenv "Scripts\python.exe"
& $BuildPython -m pip install --upgrade pip
& $BuildPython -m pip install ".[build]"
& $BuildPython scripts\make_icon.py build\app_icon.ico
& $BuildPython -m PyInstaller --noconfirm --clean packaging\TodayTodo.spec

if ($SkipInstaller) {
    Write-Host "应用目录已生成：dist\TodayTodo"
    exit 0
}

$InnoCandidates = @(
    (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
)
$InnoCompiler = $InnoCandidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $InnoCompiler) {
    throw "未找到 Inno Setup 6。应用目录已生成在 dist\TodayTodo，可安装 Inno Setup 后重新运行。"
}

& $InnoCompiler "/DMyAppVersion=$Version" "packaging\TodayTodo.iss"
Write-Host "安装程序已生成：dist\installer\TodayTodo-Setup-$Version-x64.exe"
