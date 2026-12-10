# Registers a Windows Scheduled Task that retries the SICOP pipeline for
# Municipalidad de Goicoechea every 20 minutes until data loads.
#
# The task runs retry_goicoechea.py in --once mode (single attempt).
# On the first successful load, the script writes a "done" sentinel and
# self-unregisters this task.
#
# Run this file from an ELEVATED PowerShell (Run as Administrator):
#     powershell -ExecutionPolicy Bypass -File .\register_retry_goicoechea.ps1

$ErrorActionPreference = 'Stop'

$python  = 'C:\Users\melaniauribe\Favorites\Municipalidad de San Jose\.venv-1\Scripts\python.exe'
$script  = 'C:\Users\melaniauribe\Favorites\Municipalidad de San Jose\retry_goicoechea.py'
$workdir = 'C:\Users\melaniauribe\Favorites\Municipalidad de San Jose'
$taskName = 'SICOP_Goicoechea_Retry'

$action = New-ScheduledTaskAction `
    -Execute $python `
    -Argument "`"$script`" --once --cedula 3014042051 --nombre `"Municipalidad de Goicoechea`"" `
    -WorkingDirectory $workdir

# Start now, then repeat every 20 minutes for up to 24 hours.
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) `
    -RepetitionInterval (New-TimeSpan -Minutes 20) `
    -RepetitionDuration (New-TimeSpan -Hours 24)

$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable:$true `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Force

Write-Host "Task '$taskName' registered OK (runs every 20 min until data loads)."
Write-Host "Logs: $workdir\logs\retry_runner.log"
Write-Host "To stop manually:  schtasks /Delete /TN $taskName /F"
