# 构建 Windows 单文件 exe（PyInstaller onefile）
# 产物：build_dist\SoundConnect.exe
# 注意：onefile 在含中文/非 ASCII 的路径下解包会失败，构建与运行请用纯英文目录；
#       中文目录使用 build_onedir.ps1 的目录版。

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$arguments = @(
    "-m", "PyInstaller", "--noconfirm", "--clean",
    "--name", "SoundConnect", "--windowed", "--onefile",
    "--add-data", "$(Join-Path $PSScriptRoot 'assets');assets",
    "--distpath", "build_dist", "--workpath", "build\pyinstaller",
    "--specpath", "build", (Join-Path $PSScriptRoot "main.py")
)
& python @arguments
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建失败，exit=$LASTEXITCODE" }

Write-Host "完成：$PSScriptRoot\build_dist\SoundConnect.exe"

