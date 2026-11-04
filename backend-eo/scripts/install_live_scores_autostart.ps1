param([string]$PythonExecutable = (Get-Command python -ErrorAction Stop).Source)
$ErrorActionPreference = 'Stop'
$backendPath = Split-Path -Parent $PSScriptRoot
$supervisorPath = Join-Path $PSScriptRoot 'keep_live_scores_running.py'
$pythonWindowless = Join-Path (Split-Path -Parent $PythonExecutable) 'pythonw.exe'
if (-not (Test-Path -LiteralPath $pythonWindowless)) { throw 'pythonw.exe nao encontrado.' }
$taskName = 'EntreOdds - Placares ao vivo'
$supervisorArguments = '"' + $supervisorPath + '"'
try {
    $taskAction = New-ScheduledTaskAction -Execute $pythonWindowless -Argument $supervisorArguments -WorkingDirectory $backendPath
    $taskTriggers = @(
        (New-ScheduledTaskTrigger -AtLogOn -User ([Security.Principal.WindowsIdentity]::GetCurrent().Name))
        (New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1))
    )
    $taskSettings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $taskPrincipal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskName $taskName -Action $taskAction -Trigger $taskTriggers -Settings $taskSettings -Principal $taskPrincipal -Description 'Mantem os placares ao vivo atualizados; recupera falhas e travamentos.' -Force | Out-Null
    Start-ScheduledTask -TaskName $taskName
    Write-Output "Tarefa automatica instalada e iniciada: $taskName"
} catch {
    # Standard Windows accounts may not have permission to create scheduled tasks.
    $startupKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
    New-Item -Path $startupKey -Force | Out-Null
    Set-ItemProperty -Path $startupKey -Name 'EntreOddsLiveScores' -Value ('"' + $pythonWindowless + '" ' + $supervisorArguments)
    Start-Process -FilePath $pythonWindowless -ArgumentList $supervisorArguments -WorkingDirectory $backendPath -WindowStyle Hidden
    Write-Output "Inicializacao automatica no login instalada para este usuario; supervisor iniciado. Agendador indisponivel: $($_.Exception.Message)"
}
