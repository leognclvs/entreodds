# Religa o monitor de placares ao vivo (pausado durante a coleta histórica).
# Uso:  powershell -ExecutionPolicy Bypass -File backend-eo\scripts\ligar_ao_vivo.ps1
# Para pausar de novo:  powershell -ExecutionPolicy Bypass -File backend-eo\scripts\ligar_ao_vivo.ps1 -Pausar
param([switch]$Pausar)
$tarefa = "EntreOdds - Placares ao vivo"
if ($Pausar) {
    Disable-ScheduledTask -TaskName $tarefa | Out-Null
    Stop-ScheduledTask -TaskName $tarefa
    Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match 'keep_live_scores|run_live_scores_worker' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    "Ao vivo pausado."
} else {
    Enable-ScheduledTask -TaskName $tarefa | Out-Null
    Start-ScheduledTask -TaskName $tarefa
    "Ao vivo ligado (volta sozinho a cada logon do Windows)."
}
