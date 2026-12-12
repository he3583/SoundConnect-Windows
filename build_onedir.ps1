# 构建目录版（适合放在中文路径下运行）
# 产物：build_dist_onedir\SoundConnect\SoundConnect.exe

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$arguments = @(
    "-m", "PyInstaller", "--noconfirm", "--clean",
    "--name", "SoundConnect", "--windowed", "--onedir",
    "--add-data", "$(Join-Path $PSScriptRoot 'assets');assets",
    "--distpath", "build_dist_onedir", "--workpath", "build\pyinstaller-onedir",
    "--specpath", "build", (Join-Path $PSScriptRoot "main.py")
)
& python @arguments
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建失败，exit=$LASTEXITCODE" }

Write-Host "完成：$PSScriptRoot\build_dist_onedir\SoundConnect\SoundConnect.exe"

