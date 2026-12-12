# 构建 Windows 单文件 exe（PyInstaller onefile）
# 产物：build_dist\SoundConnect.exe
# 注意：onefile 在含中文/非 ASCII 的路径下解包会失败，构建与运行请用纯英文目录；
#       中文目录使用 build_onedir.ps1 的目录版。

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python -m PyInstaller --noconfirm --clean `
    --name SoundConnect `
    --windowed `
    --onefile `
    --distpath build_dist `
    --workpath _tmp\pyinstaller `
    --specpath _tmp `
    main.py

Write-Host "完成：$PSScriptRoot\build_dist\SoundConnect.exe"

