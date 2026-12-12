# 构建目录版（适合放在中文路径下运行）
# 产物：build_dist_onedir\SoundConnect\SoundConnect.exe

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python -m PyInstaller --noconfirm --clean `
    --name SoundConnect `
    --windowed `
    --onedir `
    --distpath build_dist_onedir `
    --workpath _tmp\pyinstaller `
    --specpath _tmp `
    main.py

Write-Host "完成：$PSScriptRoot\build_dist_onedir\SoundConnect\SoundConnect.exe"

