# Tabla PF.7 · bomba: un mismo valor de presión seguido por todos los eslabones
#   campo (modbus-sim) -> PLC (OpenPLC HR0) -> OPC UA (lo mira el usuario en UaExpert) -> MQTT planta/bombeo/presion -> tablero
#
#   powershell -ExecutionPolicy Bypass -File otlab\pf7_bomba.ps1 [espera_s] [valor1] [valor2]
#
# Requiere el contenedor auxiliar campo-pf (ver prueba_f6.ps1) y tab-broker.
param([int]$Espera = 45, [int[]]$Valores = @(400, 800))
$ErrorActionPreference = "Continue"
function Hora { (Get-Date).ToUniversalTime().ToString("HH:mm:ss.fff") + " UTC" }

foreach ($v in $Valores) {
  Write-Host "`n=== Posición: $v cuentas ($([Math]::Round($v * 100 / 1023) / 10) bar) ===" -ForegroundColor Cyan
  $job = Start-Job { docker exec tab-broker sh -c "timeout 6 mosquitto_sub -t planta/bombeo/presion -v -C 1" | ForEach-Object { (Get-Date).ToUniversalTime().ToString("HH:mm:ss.fff") + " UTC  MQTT  " + $_ } }
  Start-Sleep 1
  docker exec campo-pf python /w/campo.py presion $v | Select-Object -First 1
  Start-Sleep 2
  Write-Host "$(Hora)  PLC   " -NoNewline; docker exec campo-pf python /w/campo.py plc
  Receive-Job $job -Wait; Remove-Job $job
  Write-Host "   Captura ahora UaExpert (Presion = $v, SourceTimestamp) y el tablero. Siguiente paso en $Espera s." -ForegroundColor Yellow
  Start-Sleep $Espera
}
Write-Host "`n$(Hora)  Fin. Presión queda en $($Valores[-1])." -ForegroundColor Cyan
