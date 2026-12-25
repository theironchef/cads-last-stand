# Install the nightly run on this Windows PC, or bring an installed one up to date:
#   powershell -ExecutionPolicy Bypass -File nightly\install.ps1 [-Dest C:\path] [-At 22:00] [-OtherRuns C:\path]
# -At is in this PC's own time zone. 22:00 on a PC on Pacific time is 1 AM in New York.
param(
    [string]$Dest = "$env:USERPROFILE\sc_dev\nightly",
    [string]$At = "22:00",
    [string]$OtherRuns = "$env:USERPROFILE\sc_dev\corpus-runs",
    [switch]$NoSchedule
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force "$Dest\logs" | Out-Null
Copy-Item "$PSScriptRoot\run.py" "$Dest\run.py" -Force
if (-not (Test-Path "$Dest\config.json")) {
    @{ other_runs = $OtherRuns } | ConvertTo-Json | Set-Content -Encoding utf8 "$Dest\config.json"
}
if (-not (Test-Path "$Dest\venv\Scripts\python.exe")) {
    python -m venv "$Dest\venv"
    if ($LASTEXITCODE) { throw "python -m venv failed" }
}
& "$Dest\venv\Scripts\python.exe" -m pip install --quiet numpy pillow
if ($LASTEXITCODE) { throw "pip install failed" }

# one log a night, the last 60 kept
@"
@echo off
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd-HHmm"') do set STAMP=%%i
"%~dp0venv\Scripts\python.exe" "%~dp0run.py" %* > "%~dp0logs\%STAMP%.log" 2>&1
set CODE=%ERRORLEVEL%
powershell -NoProfile -Command "Get-ChildItem '%~dp0logs\*.log' | Sort-Object Name -Descending | Select-Object -Skip 60 | Remove-Item"
exit /b %CODE%
"@ | Set-Content -Encoding ascii "$Dest\run.cmd"

if (-not $NoSchedule) {
    # in the signed-in user's session, since Fusion needs a desktop; a night is skipped while the last one still runs
    $action = New-ScheduledTaskAction -Execute "$Dest\run.cmd" -WorkingDirectory $Dest
    $trigger = New-ScheduledTaskTrigger -Daily -At $At
    $who = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
    $set = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Days 3) `
        -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName "CAD nightly tests" -Action $action -Trigger $trigger -Principal $who -Settings $set -Force | Out-Null
    Get-ScheduledTaskInfo -TaskName "CAD nightly tests" | Select-Object TaskName, NextRunTime
}
