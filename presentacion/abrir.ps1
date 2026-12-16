# Abre la escena 3D del PF. Hace falta un servidor HTTP local: el navegador no carga módulos ni texturas desde file://.
# Uso (desde cualquier carpeta):  powershell -ExecutionPolicy Bypass -File presentacion\abrir.ps1
# Si Node-RED (localhost:1880) está encendido, la escena muestra el estado en vivo; si no, entra en modo demostración.
$raiz = Split-Path $PSScriptRoot -Parent
$puerto = 8765
$ocupado = Get-NetTCPConnection -LocalPort $puerto -State Listen -ErrorAction SilentlyContinue
if (-not $ocupado) {
    Start-Process python -ArgumentList '-m', 'http.server', $puerto, '--bind', '127.0.0.1' -WorkingDirectory $raiz -WindowStyle Minimized
    Start-Sleep 1
}
Start-Process "http://127.0.0.1:$puerto/presentacion/"
