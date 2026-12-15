"""Escucha la consola de la Heltec y envía un comando tras la primera línea TX (o al instante con --ya).
python heltec_consola.py COM6 <segundos> "<comando>" [--ya]
"""
import sys, time
from datetime import datetime, timezone
import serial

port, dur = sys.argv[1], float(sys.argv[2])
cmd = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "--ya" else ""
ya = "--ya" in sys.argv
s = serial.Serial()
s.port, s.baudrate, s.timeout = port, 115200, 0.3
s.dtr = s.rts = False
s.open()
fin = time.time() + dur
buf, enviado = b"", False
if ya and cmd:
    s.write((cmd + "\n").encode()); enviado = True
    print(f"{datetime.now(timezone.utc):%H:%M:%S} >>> {cmd}", flush=True)
while time.time() < fin:
    buf += s.read(4096)
    while b"\n" in buf:
        l, buf = buf.split(b"\n", 1)
        t = l.decode(errors="replace").rstrip()
        if "appkey" in t.lower():
            t = "<línea con AppKey oculta>"
        if t:
            print(f"{datetime.now(timezone.utc):%H:%M:%S} {t}", flush=True)
        if not enviado and cmd and t.startswith("TX,"):
            s.write((cmd + "\n").encode()); enviado = True
            print(f"{datetime.now(timezone.utc):%H:%M:%S} >>> {cmd}", flush=True)
s.close()
