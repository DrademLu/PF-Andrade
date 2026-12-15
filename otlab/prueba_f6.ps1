# F6 · Cierre: se corta el enlace PLC -> SCADA (opcua-py fuera de la red) y se comprueba
# que el tablero avisa «sin datos» y que la protección de la bomba sigue en el PLC, sin red.
#
#   powershell -ExecutionPolicy Bypass -File otlab\prueba_f6.ps1 [segundos_de_corte]
#
# Requiere ot-lab en marcha (modbus-sim, openplc en Running, opcua-py, node-red).
param([int]$Corte = 90)
$ErrorActionPreference = "Stop"
$red = "ot-lab_ot-lab"
$w = (Resolve-Path "$PSScriptRoot").Path

function Hora { (Get-Date).ToUniversalTime().ToString("HH:mm:ss") + " UTC" }
function Campo { docker exec campo-pf python /w/campo.py @args }   # $args: argumentos tal cual (presion 600, marcha, plc)
function Paso($t) { Write-Host "`n[$(Hora)] $t" -ForegroundColor Cyan }

# Contenedor auxiliar en la red del ot-lab, con pymodbus instalado una sola vez
if (-not (docker ps -q -f name=^campo-pf$)) {
  docker rm -f campo-pf 2>$null | Out-Null
  docker run -d --name campo-pf --network $red -v "${w}:/w" python:3.12-slim sleep 7200 | Out-Null
  docker exec campo-pf pip -q install pymodbus 2>$null
}

Paso "1. Estado inicial (presión normal, bomba en marcha)"
Campo presion 600
Campo marcha
Start-Sleep 2
Campo plc

Paso "2. CORTE: opcua-py fuera de la red (el SCADA pierde el PLC)"
docker network disconnect $red opcua-py
Write-Host "   Tablero: la bomba debe pasar a «sin datos» en > 5 s. Captura F6_01."
Start-Sleep 20

Paso "3. Sobrepresión en campo durante el corte"
Campo presion 900
Start-Sleep 3
Write-Host "   El PLC (leído por ingeniería local, 502) y el campo deben mostrar el disparo:"
Campo plc
Campo estado

$resto = [Math]::Max(0, $Corte - 25)
Paso "4. Se mantiene el corte $resto s más"
Start-Sleep $resto

Paso "5. Reconexión de opcua-py con su IP 172.28.0.21"
docker network connect --ip 172.28.0.21 $red opcua-py
Write-Host "   Tablero: vuelve con alarma = 1 y bomba = 0 (protegida durante el corte). Captura F6_02."
Write-Host "   (Node-RED reintenta la sesión OPC UA cada ~15 s: el tablero tarda hasta ~30 s en volver)"
Start-Sleep 45
Campo plc

Paso "6. Normalización: presión 600 y rearme"
Campo presion 600
Start-Sleep 2
Campo rearme
Start-Sleep 2
Campo plc
Paso "Fin. (docker rm -f campo-pf para quitar el auxiliar)"
