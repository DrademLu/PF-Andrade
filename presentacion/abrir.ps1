# Abre la escena 3D del PF. Hace falta un servidor HTTP local: el navegador no carga módulos ni texturas desde file://.
# Uso (desde cualquier carpeta):  powershell -ExecutionPolicy Bypass -File presentacion\abrir.ps1
# Si Node-RED (localhost:1880) está encendido, la escena muestra el estado en vivo; si no, entra en modo demostración.
# También arranca otlab\vigia_conpot.py, que pasa a Node-RED el tráfico que registra el honeypot Conpot.
$raiz = Split-Path $PSScriptRoot -Parent
$puerto = 8765
$ocupado = Get-NetTCPConnection -LocalPort $puerto -State Listen -ErrorAction SilentlyContinue
if (-not $ocupado) {
    Start-Process python -ArgumentList '-m', 'http.server', $puerto, '--bind', '127.0.0.1' -WorkingDirectory $raiz -WindowStyle Minimized
    Start-Sleep 1
}
$vigia = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | Where-Object { $_.CommandLine -match 'vigia_conpot' }
if (-not $vigia) {
    Start-Process python -ArgumentList 'otlab\vigia_conpot.py' -WorkingDirectory $raiz -WindowStyle Minimized
}
Start-Process "http://127.0.0.1:$puerto/presentacion/"
