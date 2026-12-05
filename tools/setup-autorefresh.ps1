# One-time setup: refresh WoW Forever stat priorities automatically in the background.
# Registers a Windows scheduled task that runs when you log in and every 4 hours after.
# Run it via setup-autorefresh.bat. Run it again any time to change the AddOns folder.
# To remove: Unregister-ScheduledTask -TaskName "WoW Forever Stat Priority Refresh"

$ErrorActionPreference = "Stop"
$TaskName = "WoW Forever Stat Priority Refresh"
$Repo = Split-Path -Parent $PSScriptRoot
$Script = Join-Path $Repo "tools\statprio.py"
$Log = Join-Path $Repo "refresh.log"

# 1. Find Python (pythonw runs without a console window popping up).
$python = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $python) {
    $py = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
    if ($py) { $candidate = Join-Path (Split-Path $py) "pythonw.exe"; if (Test-Path $candidate) { $python = $candidate } else { $python = $py } }
}
if (-not $python -or $python -like "*WindowsApps*") {
    Write-Host "Python 3 was not found. Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run this again." -ForegroundColor Red
    exit 1
}

# 2. Find the WoW Forever AddOns folder.
$candidates = @(
    "${env:ProgramFiles(x86)}\World of Warcraft\_forever_\Interface\AddOns",
    "$env:ProgramFiles\World of Warcraft\_forever_\Interface\AddOns"
) + (Get-PSDrive -PSProvider FileSystem | ForEach-Object {
    "$($_.Root)World of Warcraft\_forever_\Interface\AddOns"
    "$($_.Root)Games\World of Warcraft\_forever_\Interface\AddOns"
})
$addons = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $addons) {
    Write-Host "Couldn't find your WoW Forever AddOns folder automatically."
    $addons = Read-Host "Paste the full path to ...\World of Warcraft\_forever_\Interface\AddOns"
    if (-not (Test-Path $addons)) { Write-Host "That folder doesn't exist." -ForegroundColor Red; exit 1 }
}
Write-Host "AddOns folder: $addons"

# 3. Register the task: at logon (after a 2 minute delay so the network is up) and every 4 hours.
$arguments = "`"$Script`" refresh --install `"$addons`" --log `"$Log`""
$action = New-ScheduledTaskAction -Execute $python -Argument $arguments -WorkingDirectory $Repo
$atLogon = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$atLogon.Delay = "PT2M"
$repeat = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Hours 4)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 15)
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($atLogon, $repeat) -Settings $settings `
    -Description "Refreshes Wowhead stat priorities for the Forever Stat Priority addon." -Force | Out-Null

# 4. Run it once now so the data is current right away.
Write-Host "Running the first refresh now (takes about a minute)..."
Start-ScheduledTask -TaskName $TaskName
Write-Host ""
Write-Host "Done. Stat priorities now refresh at login and every 4 hours." -ForegroundColor Green
Write-Host "Results are written to $Log. In game, entering a raid tells you how fresh the data is."
