$action  = New-ScheduledTaskAction -Execute 'C:\Users\melaniauribe\Favorites\Municipalidad de San Jose\.venv-1\Scripts\python.exe' -Argument '"C:\Users\melaniauribe\Favorites\Municipalidad de San Jose\monitor_sicop.py" --max-wait 480'
$trigger  = New-ScheduledTaskTrigger -Daily -At 07:00
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 10) -StartWhenAvailable $true
Register-ScheduledTask -TaskName "SICOP_MEP_Monitor" -Action $action -Trigger $trigger -Settings $settings -RunLevel Highest -Force
Write-Host "Task SICOP_MEP_Monitor registered OK"