"""Lee el objeto Bombeo de opcua-py (valor, StatusCode y SourceTimestamp) e intenta escribir Bombeo.Bomba.

docker run --rm --network ot-lab_ot-lab -v "<ruta>/otlab:/w" python:3.12-slim \
  sh -c "pip -q install asyncua && python /w/leer_opcua.py"
"""
import asyncio

from asyncua import Client, ua

URL = "opc.tcp://172.28.0.21:4840/lab/"
VARS = ["Presion", "BombaMarcha", "Bomba", "Alarma"]


async def main():
    async with Client(URL) as c:
        for v in VARS:
            n = c.get_node(f"ns=2;s=Bombeo.{v}")
            dv = await n.read_data_value()
            print(f"Bombeo.{v:12s} = {dv.Value.Value!s:>5}  {dv.Value.VariantType.name:7s} "
                  f"{dv.StatusCode.name}  src={dv.SourceTimestamp}")
        try:
            await c.get_node("ns=2;s=Bombeo.Bomba").write_value(ua.Variant(1, ua.VariantType.UInt16))
            print("escritura en Bombeo.Bomba: ACEPTADA (no debería)")
        except ua.UaStatusCodeError as e:
            print("escritura en Bombeo.Bomba: rechazada ->", type(e).__name__)


asyncio.run(main())
