# Inicia o servidor Flask (app.py) e abre um terminal para usar o CLI (todo.py)
# Uso: .\scripts\run-all.ps1

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

# Abre janela com o servidor Flask
$flaskCmd = "Set-Location '$root'; if (Test-Path .\.venv\Scripts\Activate.ps1) { . .\.venv\Scripts\Activate.ps1 }; python .\app.py"
Start-Process -FilePath "powershell.exe" -ArgumentList @('-NoExit','-Command', $flaskCmd)

# Abre janela pronta para comandos do CLI (todo.py)
$cliMsg = "Write-Host 'CLI pronto. Ex.: python .\\todo.py list' -ForegroundColor Cyan"
$cliCmd = "Set-Location '$root'; if (Test-Path .\.venv\Scripts\Activate.ps1) { . .\.venv\Scripts\Activate.ps1 }; $cliMsg"
Start-Process -FilePath "powershell.exe" -ArgumentList @('-NoExit','-Command', $cliCmd)

Write-Host "Foram abertas duas janelas do PowerShell: servidor Flask e CLI." -ForegroundColor Green
