# Prueba R2 (tanque TR-01): uplink LoRaWAN con alarma -> solicitud en Odoo (prioridad 2) -> planta/erp/solicitud
#
#   powershell -ExecutionPolicy Bypass -File otlab\prueba_r2_tanque.ps1 [-Puerto COM6] [-Nivel 95] [-Temp 35] [-Tramas 3]
#
#   -Puerto  puerto serie de la Heltec 1 (la que tiene el firmware del PF con las órdenes nivel/temp/libre)
#   -Nivel   nivel forzado en % (alarma fuera de [20, 90]); por defecto 95
#   -Temp    si se indica, fuerza la temperatura en °C en lugar del nivel (alarma fuera de [5, 30])
#   -Tramas  uplinks con alarma que se esperan antes de liberar (el 1.º crea, los siguientes «no se duplica»)
#
# Para que se CREE una solicitud, la anterior de TR-01 tiene que estar en Reparado en Odoo.
# Cada uplink tarda ~39 s (SF10, regla del 1 %): con -Tramas 3 la prueba dura unos 2-3 min.
# Requiere: ot-lab, pila l10 con el gateway apuntando a este PC (lns <IP>), Odoo l11 y la Heltec 1 unida.
param([string]$Puerto = "COM6", [double]$Nivel = 95, [double]$Temp = [double]::NaN, [int]$Tramas = 3)
$ErrorActionPreference = "Continue"
$NR = "http://localhost:1880"
function Hora { (Get-Date).ToUniversalTime().ToString("HH:mm:ss.fff") + " UTC" }
function Linea($txt, $color = "Gray") { Write-Host "$(Hora)  $txt" -ForegroundColor $color }
function Get-Hist { try { @((Invoke-RestMethod "$NR/context/flow/pfTabGes" -TimeoutSec 3).memory.hist.msg | ConvertFrom-Json) } catch { @() } }

$porTemp = -not [double]::IsNaN($Temp)
$orden = if ($porTemp) { "temp $Temp" } else { "nivel $Nivel" }
Write-Host "`n=== Prueba R2 · tanque TR-01 · $orden ===" -ForegroundColor Cyan
try { $null = Invoke-RestMethod "$NR/pf/estado" -TimeoutSec 3 } catch { Linea "Node-RED no responde en $NR. Arranca el ot-lab." Red; exit 1 }

# 1) abrir la consola de la Heltec sin reiniciarla (DTR y RTS inactivos)
$sp = New-Object System.IO.Ports.SerialPort $Puerto, 115200
$sp.DtrEnable = $false; $sp.RtsEnable = $false; $sp.Encoding = [Text.Encoding]::UTF8; $sp.ReadTimeout = 500; $sp.NewLine = "`n"
try { $sp.Open() } catch { Linea "No puedo abrir $Puerto ($($_.Exception.Message)). ¿Está el monitor serie del IDE abierto?" Red; exit 1 }
function Enviar($c) { $sp.WriteLine($c); Linea ">>> $c" Yellow }
function LeerLinea { try { $sp.ReadLine().Trim() } catch [TimeoutException] { $null } }

# 2) comprobar que es la Heltec 1 con el firmware del PF
Enviar "?"
$fin = (Get-Date).AddSeconds(3); $esPF = $false; $nodo = "?"; $unido = $false
while ((Get-Date) -lt $fin) {
  $l = LeerLinea; if (-not $l) { continue }
  if ($l -match "Nodo L10.*(HELTEC \d)") { $nodo = $Matches[1] }
  if ($l -match "^PF: nivel") { $esPF = $true }
  if ($l -match "^DevAddr") { $unido = $true }
}
Linea "Nodo en $Puerto : $nodo · firmware PF: $esPF · unido a la red: $unido"
if (-not $esPF) { Linea "Este nodo no tiene las órdenes nivel/temp/libre. Usa la Heltec 1 (-Puerto)." Red; $sp.Close(); exit 1 }
if (-not $unido) { Linea "El nodo aún no está unido. ¿El gateway apunta a este PC? (lns <IP> en la LoPy4)" Red; $sp.Close(); exit 1 }

# 3) escucha de planta/erp/solicitud
$dur = 60 * ($Tramas + 2)
$job = Start-Job -ArgumentList $dur {
  param($d)
  docker exec tab-broker sh -c "timeout $d mosquitto_sub -t planta/erp/solicitud -v" |
    ForEach-Object { (Get-Date).ToUniversalTime().ToString("HH:mm:ss.fff") + " UTC  MQTT  " + $_ }
}
$histIni = @(Get-Hist | ForEach-Object { $_.ts })

# 4) forzar el valor justo después de un TX (el nodo atiende la consola entre transmisiones)
Linea "Esperando el próximo uplink para enviar la orden…"
$enviado = $false; $conAlarma = 0; $vistos = @{}; $creada = $null; $t0 = $null
$limite = (Get-Date).AddSeconds($dur)
while ((Get-Date) -lt $limite -and $conAlarma -lt $Tramas) {
  $l = LeerLinea
  if ($l -and $l -match "^TX,(\d+),.*?,(\d+\.\d),(\d+\.\d),(\d),(\d),") {
    $fc, $tC, $nP, $aT, $aN = $Matches[1], $Matches[2], $Matches[3], $Matches[4], $Matches[5]
    $alm = ($aT -eq '1' -or $aN -eq '1')
    Linea ("NODO   FCnt {0} · {1} °C · {2} % · ALM_T {3} · ALM_N {4}" -f $fc, $tC, $nP, $aT, $aN) $(if ($alm) { 'Red' } else { 'Gray' })
    if (-not $enviado) { Enviar $orden; $enviado = $true }
    elseif ($alm) { $conAlarma++; if (-not $t0) { $t0 = Get-Date } }
  } elseif ($l -match "forzad") { Linea "NODO   $l" }
  foreach ($h in (Get-Hist | Sort-Object ts)) {
    if ($histIni -contains $h.ts -or $vistos.ContainsKey($h.ts)) { continue }
    $vistos[$h.ts] = 1
    $col = if ($h.k -eq 'c') { 'Green' } elseif ($h.k -eq 'e') { 'Red' } else { 'DarkYellow' }
    Linea "GESTIÓN $($h.txt)" $col
    if ($h.k -eq 'c') { $creada = $h }
  }
}

# 5) liberar el nodo y esperar el último eco de Gestión
Enviar "libre"
Start-Sleep 4
foreach ($h in (Get-Hist | Sort-Object ts)) {
  if ($histIni -contains $h.ts -or $vistos.ContainsKey($h.ts)) { continue }
  $vistos[$h.ts] = 1; Linea "GESTIÓN $($h.txt)" $(if ($h.k -eq 'c') { 'Green' } else { 'DarkYellow' })
  if ($h.k -eq 'c') { $creada = $h }
}
$sp.Close()

# 6) resumen
Write-Host ""
Stop-Job $job -ErrorAction SilentlyContinue
$mq = Receive-Job $job; Remove-Job $job -Force
if ($mq) { $mq | ForEach-Object { Write-Host $_ -ForegroundColor Magenta } } else { Write-Host "(sin mensajes en planta/erp/solicitud)" -ForegroundColor DarkGray }
$e = Invoke-RestMethod "$NR/pf/estado" -TimeoutSec 3
if ($creada) {
  Write-Host "`nRESULTADO: solicitud $($e.odoo.ult) creada ($($e.odoo.motivo)); $($vistos.Count - 1) uplink(s) más con alarma sin duplicar." -ForegroundColor Green
} elseif ($vistos.Count) {
  Write-Host "`nRESULTADO: no se creó solicitud porque TR-01 ya tiene una abierta (antirrepetición). Ciérrala en Odoo y repite." -ForegroundColor DarkYellow
} else {
  Write-Host "`nRESULTADO: Gestión no respondió. ¿Llegaron los uplinks a ChirpStack? (docker logs l10-chirpstack)" -ForegroundColor Red
}
