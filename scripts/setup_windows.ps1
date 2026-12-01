# Windows environment for Statute (used by Antigravity's Run/Debug and test panel).
# Run in PowerShell from the project folder:  .\scripts\setup_windows.ps1
# Built from the same uv.lock as the WSL2 env, so package versions match exactly.
$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
$Venv = "$env:USERPROFILE\.venvs\statute-win"     # outside OneDrive on purpose

Set-Location $Repo
$env:UV_PROJECT_ENVIRONMENT = $Venv
$env:UV_LINK_MODE = "copy"
uv sync --all-groups --python 3.12

# Make `import statute` find src/ (same trick as the WSL env)
$py = "$Venv\Scripts\python.exe"
$sp = & $py -c "import site; print(site.getsitepackages()[-1])"
Set-Content -Path (Join-Path $sp "statute_src.pth") -Value "$Repo\src" -Encoding ascii

$env:PYTHONWARNINGS = "ignore::SyntaxWarning"
& $py scripts\verify_env.py
