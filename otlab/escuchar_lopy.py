"""Escucha la consola serie de los LoPy4 (115200, DTR activo, RTS inactivo) y oculta las líneas con contraseñas.

python escuchar_lopy.py <segundos> COM17 [COM18 ...]  > salida.txt
"""
import sys
import threading
import time
from datetime import datetime, timezone

import serial

SECRETOS = ("pass", "clave", "pwd", "psk")


def escuchar(port, fin):
    try:
        s = serial.Serial()
        s.port, s.baudrate, s.timeout = port, 115200, 0.3
        s.dtr, s.rts = True, False
        s.open()
    except Exception as e:
        print(f"[{port}] no se pudo abrir: {e}", flush=True)
        return
    buf = b""
    while time.time() < fin:
        try:
            buf += s.read(4096)
        except Exception as e:
            print(f"[{port}] lectura interrumpida: {e}", flush=True)
            break
        while b"\n" in buf:
            linea, buf = buf.split(b"\n", 1)
            t = linea.decode(errors="replace").rstrip()
            if any(k in t.lower() for k in SECRETOS):
                t = "<línea con credenciales oculta>"
            if t:
                print(f"{datetime.now(timezone.utc):%H:%M:%S} [{port}] {t}", flush=True)
    s.close()


fin = time.time() + float(sys.argv[1])
hilos = [threading.Thread(target=escuchar, args=(p, fin)) for p in sys.argv[2:]]
for h in hilos:
    h.start()
for h in hilos:
    h.join()
