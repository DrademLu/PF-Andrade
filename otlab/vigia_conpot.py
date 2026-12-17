"""Vigía del honeypot: lee en vivo el log de Conpot y envía cada petición registrada a Node-RED (POST /pf/seguridad).

La detección la hace Conpot (su log); este script solo la transporta para que se vea en el tablero y en la
presentación 3D. Se ejecuta en Windows, con Docker y Node-RED en marcha:

    python otlab/vigia_conpot.py [http://localhost:1880/pf/seguridad]

presentacion/abrir.ps1 lo arranca en segundo plano. Si Conpot se detiene, reintenta cada 5 s.
"""
import json
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:1880/pf/seguridad"
PAT = re.compile(r"(\w+) traffic from ([\d.]+): (\{.*\})")


def campo(texto, nombre, patron=r"(\w+)"):
    m = re.search(rf"'{nombre}': {patron}", texto)
    return m.group(1) if m else None


def enviar(ev):
    req = urllib.request.Request(URL, json.dumps(ev).encode(), {"Content-Type": "application/json"}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=3).read()
        return True
    except Exception as e:  # Node-RED apagado: se informa y se sigue leyendo
        print(f"  (no se pudo avisar a Node-RED: {e})", flush=True)
        return False


def main():
    print(f"Vigilando el log de Conpot -> {URL}", flush=True)
    while True:
        p = subprocess.Popen(["docker", "logs", "-f", "--since", "1s", "conpot"], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for linea in p.stdout:
            m = PAT.search(linea)
            if not m:
                continue
            proto, ip, resto = m.groups()
            fc = campo(resto, "function_code")
            req = campo(resto, "request", r"b'([0-9a-fA-F]*)'") or ""
            if fc in (None, "None") and len(req) >= 16:  # Conpot no la decodificó: byte 8 de la trama (tras la cabecera MBAP)
                fc = str(int(req[14:16], 16))
            ev = {"proto": proto, "ip": ip, "fc": None if fc in (None, "None") else int(fc),
                  "unidad": campo(resto, "slave_id", r"(\d+)"), "req": req}
            hora = datetime.now(timezone.utc).strftime("%H:%M:%S.%f")[:-3]
            print(f"{hora} UTC  {proto} de {ip}  FC{ev['fc']}  unidad {ev['unidad']}  {ev['req']}", flush=True)
            enviar(ev)
        p.wait()
        time.sleep(5)  # Conpot detenido o docker reiniciado: reintentar


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
