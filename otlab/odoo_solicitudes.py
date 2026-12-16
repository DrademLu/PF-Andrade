"""Lista los equipos y las solicitudes de mantenimiento de Odoo (no imprime credenciales).

docker run --rm -v "<ruta a nodered-data>:/data:ro" -v "<ruta>/otlab:/w" python:3.12-slim \
  python /w/odoo_solicitudes.py http://host.docker.internal:8069
"""
import json
import sys
import urllib.request

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://host.docker.internal:8069") + "/jsonrpc"
cred = json.load(open("/data/odoo_credenciales.json"))


def rpc(service, method, *args):
    body = json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1,
                       "params": {"service": service, "method": method, "args": list(args)}}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=20))
    if "error" in r:
        sys.exit(r["error"]["data"]["message"])
    return r["result"]


uid = rpc("common", "login", cred["db"], cred["user"], cred["password"])
kw = lambda model, method, *a, **k: rpc("object", "execute_kw", cred["db"], uid, cred["password"], model, method, list(a), k)
print("base:", cred["db"], "uid:", uid)
for e in kw("maintenance.equipment", "search_read", [], fields=["id", "name"]):
    print("equipo", e["id"], e["name"])
for s in kw("maintenance.request", "search_read", [], fields=["id", "name", "equipment_id", "priority", "stage_id", "create_date"], order="id"):
    print(f"#{s['id']:<3} {s['create_date']}  prio {s['priority']}  {s['stage_id'][1]:<12} {s['equipment_id'] and s['equipment_id'][1]}  | {s['name']}")
