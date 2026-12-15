"""Simulador de campo de la EB-01: mueve el transmisor de presión y los pulsadores en modbus-sim.

Ejecutar dentro de la red del ot-lab, por ejemplo:
  docker run --rm -it --network ot-lab_ot-lab -v "%cd%/otlab:/w" python:3.12-slim \
    sh -c "pip -q install pymodbus && python /w/campo.py estado"

Órdenes:
  estado                  lee los HR 0-3 y las coils 0-1 del simulador
  presion <0-1023>        escribe el transmisor de presión (HR0, FC6)
  marcha | paro | rearme  pulso de 1 s en el pulsador (HR1, HR2 o HR3)
  rampa <desde> <hasta> <paso> <s>   barrido de presión (para el disparo y el rearme)
  plc                     lee el contrato del PLC: HR 0-5 de OpenPLC (172.28.0.10:502)
  orden <0|1>             escribe HR4 de OpenPLC con FC6 (orden de la bomba por red)
"""
import sys
import time

from pymodbus.client import ModbusTcpClient

SIM = ("172.28.0.30", 5020)
PLC = ("172.28.0.10", 502)
PULSADOR = {"marcha": 1, "paro": 2, "rearme": 3}


def plc(orden=None):
    c = ModbusTcpClient(PLC[0], port=PLC[1])
    if not c.connect():
        sys.exit(f"sin conexión con {PLC}")
    if orden is not None:
        r = c.write_register(4, orden, device_id=1)
        print("FC6 HR4 =", orden, "->", "excepción" if r.isError() else "aceptada")
        time.sleep(0.5)
    hr = c.read_holding_registers(0, count=6, device_id=1).registers
    print(f"PLC: presion={hr[0]} marcha={hr[1]} orden={hr[4]} alarma={hr[5]}  (HR0-5 = {hr})")
    c.close()


def estado(c):
    hr = c.read_holding_registers(0, count=4, device_id=1).registers
    co = c.read_coils(0, count=2, device_id=1).bits[:2]
    print(f"presion={hr[0]}  marcha={hr[1]} paro={hr[2]} rearme={hr[3]}  |  bomba(R0)={int(co[0])} baliza(R1)={int(co[1])}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    orden, args = sys.argv[1], sys.argv[2:]
    if orden in ("plc", "orden"):
        plc(int(args[0]) if orden == "orden" else None)
        return
    c = ModbusTcpClient(SIM[0], port=SIM[1])
    if not c.connect():
        sys.exit(f"sin conexión con {SIM}")
    if orden == "presion":
        c.write_register(0, int(args[0]), device_id=1)
        from datetime import datetime, timezone
        print(f"presion {args[0]} escrita a las {datetime.now(timezone.utc):%H:%M:%S.%f}"[:-3] + " UTC")
    elif orden in PULSADOR:
        c.write_register(PULSADOR[orden], 1, device_id=1)
        time.sleep(1)
        c.write_register(PULSADOR[orden], 0, device_id=1)
    elif orden == "rampa":
        desde, hasta, paso, t = int(args[0]), int(args[1]), int(args[2]), float(args[3])
        paso = paso if hasta >= desde else -abs(paso)
        for p in range(desde, hasta + (1 if paso > 0 else -1), paso):
            c.write_register(0, p, device_id=1)
            time.sleep(t)
            estado(c)
    time.sleep(0.5)
    estado(c)
    c.close()


if __name__ == "__main__":
    main()
