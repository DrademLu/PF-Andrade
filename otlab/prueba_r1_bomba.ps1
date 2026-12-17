# Prueba R1 (bomba B-101): sobrepresión sostenida > 10 s -> solicitud en Odoo (prioridad 3) -> planta/erp/solicitud
#
#   powershell -ExecutionPolicy Bypass -File otlab\prueba_r1_bomba.ps1 [-Valor 880] [-Sostener 25] [-SinRearme]
#
#   -Valor      cuentas que se escriben en el campo (disparo por encima de 818; 880 = 8,6 bar)
#   -Sostener   segundos con la alarma activa antes de rearmar (más de 10 para que actúe R1)
#   -SinRearme  deja la alarma puesta (para enseñar la antirrepetición y rearmar a mano)
#
# Qué se ve: el PLC dispara, la cuenta atrás de R1, la solicitud creada (o «no se duplica» si ya hay una
# abierta de B-101), el mensaje en planta/erp/solicitud y el rearme. Para que se CREE una solicitud, la
# anterior de B-101 tiene que estar en Reparado en Odoo.
# Requiere: ot-lab, tab-broker, Odoo l11 y el contenedor auxiliar campo-pf (python:3.12-slim en la red ot-lab_ot-lab, con otlab/ montado en /w).
param([int]$Valor = 880, [int]$Sostener = 25, [switch]$SinRearme)
$ErrorActionPreference = "Continue"
$NR = "http://localhost:1880"
function Hora { (Get-Date).ToUniversalTime().ToString("HH:mm:ss.fff") + " UTC" }
function Linea($txt, $color = "Gray") { Write-Host "$(Hora)  $txt" -ForegroundColor $color }
function Get-Hist { try { @((Invoke-RestMethod "$NR/context/flow/pfTabGes" -TimeoutSec 3).memory.hist.msg | ConvertFrom-Json) } catch { @() } }
function Leer-PLC { (docker exec campo-pf python /w/campo.py plc 2>&1) -join " " }

Write-Host "`n=== Prueba R1 · bomba B-101 · presión $Valor cuentas ($([Math]::Round($Valor * 100 / 1023) / 10) bar) ===" -ForegroundColor Cyan

# 1) comprobaciones previas
try { $null = Invoke-RestMethod "$NR/pf/estado" -TimeoutSec 3 } catch { Linea "Node-RED no responde en $NR. Arranca el ot-lab." Red; exit 1 }
$plc = Leer-PLC
if ($plc -match "sin conexi") {
  Linea "El programa de OpenPLC no está en marcha: lo arranco." Yellow
  docker exec campo-pf python -c "import requests" 2>$null; if ($LASTEXITCODE -ne 0) { docker exec campo-pf pip -q install requests 2>$null | Out-Null }
  docker exec campo-pf python /w/openplc_web.py start | Out-Null
  Start-Sleep 6; $plc = Leer-PLC
}
Linea "Estado inicial  $plc"
if ($plc -match "alarma=1") { Linea "El PLC ya está en alarma: rearma antes (campo.py presion 600; campo.py rearme)." Red; exit 1 }

# 2) escucha de planta/erp/solicitud durante toda la prueba
$dur = $Sostener + 15
$job = Start-Job -ArgumentList $dur {
  param($d)
  docker exec tab-broker sh -c "timeout $d mosquitto_sub -t planta/erp/solicitud -v" |
    ForEach-Object { (Get-Date).ToUniversalTime().ToString("HH:mm:ss.fff") + " UTC  MQTT  " + $_ }
}
$histIni = @(Get-Hist | ForEach-Object { $_.ts })
Start-Sleep 1

# 3) disparo
docker exec campo-pf python /w/campo.py presion $Valor | Select-Object -First 1 | ForEach-Object { Linea "CAMPO  $_" Yellow }
$t0 = Get-Date
Start-Sleep 2
Linea "PLC    $(Leer-PLC)" Red

# 4) seguimiento: cuenta atrás de R1 y eventos de Gestión
$vistos = @{}; $creada = $null
for ($i = 0; $i -lt $Sostener; $i++) {
  Start-Sleep 1
  try { $e = Invoke-RestMethod "$NR/pf/estado" -TimeoutSec 2 } catch { continue }
  if ($e.b.r1 -gt 0 -and ($i % 3 -eq 0)) { Linea "R1     alarma sostenida, faltan $($e.b.r1) s" }
  foreach ($h in (Get-Hist | Sort-Object ts)) {
    if ($histIni -contains $h.ts -or $vistos.ContainsKey($h.ts)) { continue }
    $vistos[$h.ts] = 1
    $col = if ($h.k -eq 'c') { 'Green' } elseif ($h.k -eq 'e') { 'Red' } else { 'DarkYellow' }
    Linea "GESTIÓN $($h.txt)" $col
    if ($h.k -eq 'c') { $creada = $h }
  }
}

# 5) rearme
if (-not $SinRearme) {
  docker exec campo-pf python /w/campo.py presion 600 | Select-Object -First 1 | ForEach-Object { Linea "CAMPO  $_" }
  docker exec campo-pf python /w/campo.py rearme | Out-Null
  Start-Sleep 2
  Linea "PLC    $(Leer-PLC)" Green
} else { Linea "Alarma puesta (-SinRearme). Rearme: campo.py presion 600 y campo.py rearme." Yellow }

# 6) resumen
Write-Host ""
$mq = Receive-Job $job -Wait; Remove-Job $job
if ($mq) { $mq | ForEach-Object { Write-Host $_ -ForegroundColor Magenta } } else { Write-Host "(sin mensajes en planta/erp/solicitud)" -ForegroundColor DarkGray }
$e = Invoke-RestMethod "$NR/pf/estado" -TimeoutSec 3
if ($creada) {
  $dt = ([datetime]$creada.ts).ToUniversalTime() - $t0.ToUniversalTime()
  Write-Host ("`nRESULTADO: solicitud {0} creada {1:N1} s después del disparo ({2})." -f $e.odoo.ult, $dt.TotalSeconds, $e.odoo.motivo) -ForegroundColor Green
} elseif ($vistos.Count) {
  Write-Host "`nRESULTADO: no se creó solicitud porque B-101 ya tiene una abierta (antirrepetición). Ciérrala en Odoo y repite." -ForegroundColor DarkYellow
} else {
  Write-Host "`nRESULTADO: Gestión no respondió. ¿La alarma duró más de 10 s? ¿Odoo está en marcha?" -ForegroundColor Red
}
