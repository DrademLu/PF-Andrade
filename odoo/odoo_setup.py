"""Pasos 29-30 del PF: base 'banco', aplicación Mantenimiento y equipos B-101 / TR-01 (JSON-RPC)."""
import getpass, json, os, urllib.request
URL = "http://localhost:8069/jsonrpc"
# Sin contraseñas en el repositorio: se piden al ejecutar (o variables ODOO_USER, ODOO_PASS, ODOO_MASTER).
DB = os.environ.get("ODOO_DB", "banco")
USER = os.environ.get("ODOO_USER") or input("Usuario de Odoo: ")
PWD = os.environ.get("ODOO_PASS") or getpass.getpass("Contraseña de Odoo: ")

def rpc(service, method, *args, timeout=600):
    body = {"jsonrpc": "2.0", "method": "call", "params": {"service": service, "method": method, "args": list(args)}, "id": 1}
    r = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(r, timeout=timeout).read())
    if "error" in d:
        raise RuntimeError(d["error"]["data"]["message"])
    return d["result"]

dbs = rpc("db", "list")
print("bases:", dbs)
if DB not in dbs:
    # master_pwd, nombre, demo, idioma, clave admin, login, país
    print("creando base:", rpc("db", "create_database", os.environ.get("ODOO_MASTER") or getpass.getpass("Contraseña maestra de Odoo: "), DB, False, "es_EC", PWD, USER, "ec"))
uid = rpc("common", "login", DB, USER, PWD)
print("uid:", uid)
kw = lambda model, method, *a, **k: rpc("object", "execute_kw", DB, uid, PWD, model, method, list(a), k)

mod = kw("ir.module.module", "search_read", [["name", "=", "maintenance"]], fields=["id", "state"])
print("modulo maintenance:", mod)
if mod and mod[0]["state"] != "installed":
    kw("ir.module.module", "button_immediate_install", [mod[0]["id"]])
    print("instalado")

ids = {}
for nombre in ("B-101 Bomba de impulsión", "TR-01 Tanque de reserva"):
    e = kw("maintenance.equipment", "search", [["name", "=", nombre]])
    ids[nombre] = e[0] if e else kw("maintenance.equipment", "create", {"name": nombre})
print("equipos:", ids)
print("etapas:", kw("maintenance.stage", "search_read", [], fields=["name", "done", "sequence"]))
print("campos priority:", kw("maintenance.request", "fields_get", ["priority", "maintenance_type"], attributes=["selection"]))
