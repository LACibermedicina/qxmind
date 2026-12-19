# QXMind — instalador para Windows (NÃO testado neste pacote). Execute como Administrador:
#   powershell -ExecutionPolicy Bypass -File install.ps1 [-Port 8080] [-Data C:\ProgramData\QXMind]
param([int]$Port = 8080, [string]$Prefix = "C:\Program Files\QXMind", [string]$Data = "C:\ProgramData\QXMind", [switch]$Firewall)
$ErrorActionPreference = "Stop"
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { throw "Python 3.8+ não encontrado. Instale em https://www.python.org/downloads/ e marque 'Add to PATH'." }
& $py -c "import sys; sys.exit(0 if sys.version_info >= (3,8) else 1)"; if ($LASTEXITCODE) { throw "Python 3.8 ou superior é necessário." }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if ((Test-Path "$here\SHA256SUMS")) {
  foreach ($l in Get-Content "$here\SHA256SUMS") { $h, $f = $l -split "  ", 2; if ((Get-FileHash "$here\$f" -Algorithm SHA256).Hash.ToLower() -ne $h) { throw "Pacote corrompido ou alterado: $f" } }
  Write-Host "Integridade do pacote conferida."
}
New-Item -ItemType Directory -Force $Prefix, $Data | Out-Null
Copy-Item "$here\*" $Prefix -Recurse -Force -Exclude "data","__pycache__","node_modules"
& $py "$Prefix\vsi_server.py" --install-deps --data $Data
$pyw = (Get-Command pythonw -ErrorAction SilentlyContinue).Source; if (-not $pyw) { $pyw = $py }
$action = New-ScheduledTaskAction -Execute $pyw -Argument "`"$Prefix\vsi_server.py`" --host 127.0.0.1 --port $Port --data `"$Data`"" -WorkingDirectory $Prefix
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -TaskName "QXMind" -Action $action -Trigger $trigger -Principal $principal -Force | Out-Null
if ($Firewall) { New-NetFirewallRule -DisplayName "QXMind" -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow | Out-Null }
Start-ScheduledTask -TaskName "QXMind"
Start-Sleep 6
Write-Host "Abra http://127.0.0.1:$Port e digite o código de instalação que está em: $Data\INSTALL_CODE.txt"
