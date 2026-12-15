"""Despliega flows.json en Node-RED (API v2, tipo «nodes»: solo reinicia los nodos cambiados)."""
import json, sys, urllib.request

URL = "http://localhost:1880/flows"
H = {"Node-RED-API-Version": "v2", "Content-Type": "application/json"}

cur = json.load(urllib.request.urlopen(urllib.request.Request(URL, headers=H)))
flows = json.load(open(sys.argv[1], encoding="utf-8"))
body = json.dumps({"rev": cur["rev"], "flows": flows}).encode()
req = urllib.request.Request(URL, body, dict(H, **{"Node-RED-Deployment-Type": "nodes"}), method="POST")
print("respuesta:", urllib.request.urlopen(req).read().decode())
new = json.load(urllib.request.urlopen(urllib.request.Request(URL, headers=H)))["flows"]
print(len(new), "nodos")
for n in new:
    if n.get("type") == "comment" and n.get("name", "").startswith("Camino"):
        print(" ", n["name"])
