"""Genera flows.json del proyecto final para el Node-RED del ot-lab (http://localhost:1880).

Pestañas:
  «Supervisión» (Nivel 2): camino cableado OPC UA -> MQTT y tablero; camino de radio ChirpStack -> MQTT y tablero;
                           antigüedad de cada dato y aviso «sin datos».
  «Gestión» (Nivel 3):     reglas R1 (bomba) y R2 (tanque) -> Odoo JSON-RPC con antirrepetición (search_count).
Tablero (node-red-dashboard, /ui): página «Planta» con los grupos «EB-01 Bombeo» y «TR-01 Tanque».

Las credenciales de Odoo NO van en flows.json: se leen al arrancar de /data/odoo_credenciales.json
(carpeta de datos de Node-RED, fuera del repositorio). Uso: python generar_flows.py [salida.json]
"""
import json, sys

OPCUA_URL = "opc.tcp://172.28.0.21:4840/lab/"     # desde el contenedor: IP del contenedor opcua-py, no localhost
BROKER = "192.168.1.50"                           # tab-broker (banco virtual 3D)
ODOO_URL = "http://host.docker.internal:8069/jsonrpc"
EQUIPO_B101, EQUIPO_TR01 = 1, 2                   # ids de Mantenimiento -> Equipos (Paso 30): comprobarlos en la URL de la ficha
LIM_BOMBA_S = 5                                   # sin datos: 5 lecturas OPC UA perdidas (1 s cada una)
LIM_TANQUE_S = 210                                # sin datos: con el periodo real de ~39 s (SF10, regla del 1 %) son ~5 tramas perdidas

nodes = []
_n = [0]
def nid(p):
    _n[0] += 1
    return f"pf{p}{_n[0]:03d}"
def add(**k):
    nodes.append(k)
    return k["id"]

# ---------------------------------------------------------------- configuración
TAB_S, TAB_G = "pfTabSup", "pfTabGes"
add(id=TAB_S, type="tab", label="Supervisión", info="Nivel 2 · Supervisión: los dos caminos de datos y el tablero.")
add(id=TAB_G, type="tab", label="Gestión", info="Nivel 3 · MES: reglas de alarma, antirrepetición y solicitudes en Odoo.")
BRK = add(id="pfBroker", type="mqtt-broker", name="tab-broker", broker=BROKER, port="1883", clientid="",
          autoConnect=True, usetls=False, protocolVersion="4", keepalive="60", cleansession=True,
          birthTopic="", closeTopic="", willTopic="")
EP = add(id="pfOpcEp", type="OpcUa-Endpoint", endpoint=OPCUA_URL, secpol="None", secmode="None",
         none=True, login=False, usercert=False, usercertificate="", userprivatekey="")
UI_TAB = add(id="pfUiTab", type="ui_tab", name="Planta", icon="dashboard", order=1, disabled=False, hidden=False)
G_B = add(id="pfUiGB", type="ui_group", name="EB-01 Bombeo", tab=UI_TAB, order=1, disp=True, width="6", collapse=False)
G_T = add(id="pfUiGT", type="ui_group", name="TR-01 Tanque", tab=UI_TAB, order=2, disp=True, width="6", collapse=False)
G_E = add(id="pfUiGE", type="ui_group", name="Odoo · solicitudes", tab=UI_TAB, order=3, disp=True, width="12", collapse=False)
add(id="pfUiBase", type="ui_base", theme={"name": "theme-light"}, site={"name": "PF · Del campo al ERP", "hideToolbar": "false",
    "allowSwipe": "false", "lockMenu": "false", "allowTempTheme": "true", "dateFormat": "DD/MM/YYYY", "sizes":
    {"sx": 48, "sy": 48, "gx": 6, "gy": 6, "cx": 6, "cy": 6, "px": 0, "py": 0}})

def comment(z, x, y, txt, info=""):
    return add(id=nid("c"), type="comment", z=z, name=txt, info=info, x=x, y=y, wires=[])
def func(z, x, y, name, code, outputs=1, wires=None, init=""):
    return add(id=nid("f"), type="function", z=z, name=name, func=code, outputs=outputs, timeout=0, noerr=0,
               initialize=init, finalize="", libs=[], x=x, y=y, wires=wires or [[] for _ in range(outputs)])
def mqtt_out(z, x, y, name, topic=""):
    return add(id=nid("o"), type="mqtt out", z=z, name=name, topic=topic, qos="0", retain="false", broker=BRK, x=x, y=y, wires=[])
def ui_text(z, x, y, group, label, order, fmt="{{msg.payload}}"):
    return add(id=nid("t"), type="ui_text", z=z, group=group, order=order, width=0, height=0, name=label, label=label,
               format=fmt, layout="row-spread", className="", x=x, y=y, wires=[])
def ui_gauge(z, x, y, group, label, order, unit, mx, seg1, seg2, colors=("#00b500", "#e6e600", "#ca3838")):
    return add(id=nid("g"), type="ui_gauge", z=z, name=label, group=group, order=order, width=0, height=0, gtype="gage",
               title=label, label=unit, format="{{value | number:1}}", min=0, max=mx, colors=list(colors),
               seg1=str(seg1), seg2=str(seg2), className="", x=x, y=y, wires=[])
def http(z, x, y, name, wires):
    return add(id=nid("h"), type="http request", z=z, name=name, method="POST", ret="obj", paytoqs="ignore", url=ODOO_URL,
               tls="", persist=False, proxy="", insecureHTTPParser=False, authType="", senderr=False, headers=[],
               x=x, y=y, wires=wires)
def link_out(z, x, y, name, targets):
    return add(id=nid("lo"), type="link out", z=z, name=name, mode="link", links=targets, x=x, y=y, wires=[])
def link_in(z, x, y, name, nid_, wires, sources):
    return add(id=nid_, type="link in", z=z, name=name, links=sources, x=x, y=y, wires=wires)

LIN_B, LIN_T = "pfLinkInBomba", "pfLinkInTanque"

# ================================================================ SUPERVISIÓN · camino cableado
comment(TAB_S, 200, 40, "Camino cableado: modbus-sim -Modbus 5020-> OpenPLC -Modbus 502-> opcua-py -OPC UA (suscripción)-> Node-RED",
        "Campo simulado (modbus-sim 172.28.0.30:5020), PLC OpenPLC (172.28.0.10:502) y pasarela opcua-py (172.28.0.21:4840). "
        "Suscripción a ns=2;s=Bombeo.* (Tabla PF.2). Cada cambio se publica en planta/bombeo/... (Tabla PF.3).")
pub_b = mqtt_out(TAB_S, 1010, 120, "planta/bombeo/...")
ui_pres = ui_gauge(TAB_S, 1010, 160, G_B, "Presión de impulsión", 1, "bar", 10, 7, 8)
ui_bomba = ui_text(TAB_S, 1010, 200, G_B, "Bomba B-101", 2)
ui_alb = ui_text(TAB_S, 1010, 240, G_B, "Alarma de sobrepresión", 3)
f_trad_b = func(TAB_S, 770, 160, "traducir Bombeo", r"""
// Suscripción OPC UA -> tópicos de la Tabla PF.3, tablero y pestaña Gestión.
const v = Number(msg.payload);
const id = String(msg.topic || '');
const out = [null, null, null, null, null];
if (id.endsWith('Bombeo.Presion')) {
    const bar = Math.round(v * 100 / 1023) / 10;          // 0-1023 cuentas = 0-10 bar
    flow.set('presion', { cuentas: v, bar });
    out[0] = { topic: 'planta/bombeo/presion', payload: { cuentas: v, bar } };
    out[1] = { payload: bar };
} else if (id.endsWith('Bombeo.BombaMarcha')) {
    out[0] = { topic: 'planta/bombeo/bomba', payload: v };
    out[2] = { payload: v ? 'EN MARCHA' : 'parada' };
} else if (id.endsWith('Bombeo.Alarma')) {
    out[0] = { topic: 'planta/bombeo/alarma', payload: v };
    out[3] = { payload: v ? '⚠ ALARMA (protección del PLC)' : 'normal' };
    out[4] = { payload: { alarma: v, presion: flow.get('presion') || null, ts: new Date().toISOString() } };
}
return out;""", outputs=5, wires=[[pub_b], [ui_pres], [ui_bomba], [ui_alb], []])
sub_cli = add(id=nid("u"), type="OpcUa-Client", z=TAB_S, endpoint=EP, action="subscribe", deadbandtype="a", deadbandvalue=0,
              time="1", timeUnit="s", certificate="n", localfile="", localkeyfile="", securitymode="None",
              securitypolicy="None", useTransport=False, maxChunkCount=1, maxMessageSize=8192, receiveBufferSize=8192,
              sendBufferSize=8192, setstatusandtime=False, keepsessionalive=False, name="suscripción Bombeo", x=530, y=160,
              wires=[[f_trad_b], []])
f_items = func(TAB_S, 330, 160, "4 NodeId", r"""
return [['Presion', 'BombaMarcha', 'Bomba', 'Alarma'].map(n => ({ topic: 'ns=2;s=Bombeo.' + n }))];""",
               wires=[[sub_cli]])
add(id=nid("i"), type="inject", z=TAB_S, name="al arrancar", props=[], repeat="", crontab="", once=True, onceDelay="3",
    topic="", x=140, y=160, wires=[[f_items]])

# lectura periódica de Presion: estado y marca de tiempo de origen (Paso 27)
comment(TAB_S, 230, 300, "Vigilancia del PLC: lectura periódica de Bombeo.Presion (código de estado y SourceTimestamp)",
        "Un valor quieto no genera notificaciones de la suscripción. La lectura cada 1 s devuelve el estado y la marca de "
        "tiempo de ORIGEN: si el PLC deja de responder, opcua-py congela el valor y esa marca deja de avanzar.")
f_vig_b = func(TAB_S, 770, 360, "guardar origen", r"""
// msg.sourceTimestamp: cuándo leyó opcua-py el registro del PLC. msg.statusCode: calidad OPC UA.
const src = msg.sourceTimestamp || msg.serverTimestamp;
const st = msg.statusCode && msg.statusCode.name ? msg.statusCode.name : String(msg.statusCode || '?');
if (src) flow.set('bomba_origen', new Date(src).getTime());
flow.set('bomba_estado', st);
return null;""")
rd_cli = add(id=nid("u"), type="OpcUa-Client", z=TAB_S, endpoint=EP, action="read", deadbandtype="a", deadbandvalue=0,
             time="", timeUnit="s", certificate="n", localfile="", localkeyfile="", securitymode="None", securitypolicy="None",
             useTransport=False, maxChunkCount=1, maxMessageSize=8192, receiveBufferSize=8192, sendBufferSize=8192,
             setstatusandtime=False, keepsessionalive=False, name="leer Presion", x=530, y=360, wires=[[f_vig_b], []])
add(id=nid("i"), type="inject", z=TAB_S, name="cada 1 s", props=[{"p": "topic", "vt": "str"}], repeat="1", crontab="",
    once=True, onceDelay="5", topic="ns=2;s=Bombeo.Presion", x=330, y=360, wires=[[rd_cli]])

# ================================================================ SUPERVISIÓN · camino de radio
comment(TAB_S, 220, 460, "Camino de radio: nodo Heltec V3 -LoRaWAN-> gateway LoPy4 -UDP 1700-> ChirpStack -MQTT-> Node-RED",
        "Trío de nodos de la práctica L10, Parte V: entrada MQTT, traducción y salida MQTT a planta/lorawan/... (sin renombrar).")
pub_t = mqtt_out(TAB_S, 1010, 520, "planta/lorawan/...")
ui_niv = ui_gauge(TAB_S, 1010, 560, G_T, "Nivel", 1, "%", 100, 20, 90, ("#ca3838", "#00b500", "#ca3838"))
ui_tmp = ui_text(TAB_S, 1010, 600, G_T, "Temperatura", 2, "{{msg.payload}} °C")
ui_alt = ui_text(TAB_S, 1010, 640, G_T, "Alarmas", 3)
ui_cal = ui_text(TAB_S, 1010, 680, G_T, "Enlace", 4)
f_trad_t = func(TAB_S, 560, 580, "traducir ascendente", r"""
// Evento up de ChirpStack (objeto del decodificador de la L10) -> tópicos de la L10, Parte V, sin renombrar.
const d = msg.payload.object;
if (!d || d.nivel === undefined) return null;               // tramas que no son del tanque
const rx = (msg.payload.rxInfo || [])[0] || {};
const lora = ((msg.payload.txInfo || {}).modulation || {}).lora || {};
const alarma = { temperatura: !!d.alarma_temp, nivel: !!d.alarma_nivel };
flow.set('tanque_ts_nodo', d.ts_nodo * 1000);               // antigüedad con la marca del NODO (Paso 26)
const cal = { rssi: rx.rssi, snr: rx.snr, sf: lora.spreadingFactor, fcnt: msg.payload.fCnt,
              dispositivo: msg.payload.deviceInfo.deviceName, ts_nodo: d.ts_iso };
return [
  [ { topic: 'planta/lorawan/temperatura', payload: d.temperatura },
    { topic: 'planta/lorawan/nivel',       payload: d.nivel },
    { topic: 'planta/lorawan/alarma',      payload: alarma },
    { topic: 'planta/lorawan/calidad',     payload: cal } ],
  { payload: d.nivel }, { payload: d.temperatura },
  { payload: (alarma.temperatura ? '⚠ temperatura ' : '') + (alarma.nivel ? '⚠ nivel' : '') || 'normal' },
  { payload: `RSSI ${cal.rssi} dBm · SNR ${cal.snr} dB · SF${cal.sf} · FCnt ${cal.fcnt}` },
  { payload: { alarma_temp: alarma.temperatura, alarma_nivel: alarma.nivel, nivel: d.nivel,
               temperatura: d.temperatura, ts: d.ts_iso, fcnt: cal.fcnt } }
];""", outputs=6, wires=[[pub_t], [ui_niv], [ui_tmp], [ui_alt], [ui_cal], []])
add(id=nid("m"), type="mqtt in", z=TAB_S, name="application/+/device/+/event/up", topic="application/+/device/+/event/up",
    qos="0", datatype="json", broker=BRK, nl=False, rap=True, rh=0, inputs=0, x=230, y=580, wires=[[f_trad_t]])

# ================================================================ SUPERVISIÓN · antigüedad y «sin datos»
comment(TAB_S, 200, 780, f"Antigüedad de cada dato y aviso «sin datos» (bomba > {LIM_BOMBA_S} s, tanque > {LIM_TANQUE_S} s)")
ui_ant_b = ui_text(TAB_S, 1010, 820, G_B, "Antigüedad", 4)
ui_sd_b = ui_text(TAB_S, 1010, 860, G_B, "Estado del dato", 5)
ui_ant_t = ui_text(TAB_S, 1010, 900, G_T, "Antigüedad (ts_nodo)", 5)
ui_sd_t = ui_text(TAB_S, 1010, 940, G_T, "Estado del dato", 6)
f_ant = func(TAB_S, 620, 880, "antigüedades", f"""
const ahora = Date.now();
const fmt = s => s === null ? '—' : (s < 120 ? s.toFixed(0) + ' s' : (s / 60).toFixed(1) + ' min');
const ob = flow.get('bomba_origen'), ot = flow.get('tanque_ts_nodo');
const ab = ob ? (ahora - ob) / 1000 : null, at = ot ? (ahora - ot) / 1000 : null;
const sdB = ab === null || ab > {LIM_BOMBA_S}, sdT = at === null || at > {LIM_TANQUE_S};
return [
  {{ payload: fmt(ab) + ' · ' + (flow.get('bomba_estado') || '?') }},
  {{ payload: sdB ? '⛔ SIN DATOS' : '✔ actualizado' }},
  {{ payload: fmt(at) }},
  {{ payload: sdT ? '⛔ SIN DATOS' : '✔ actualizado' }}
];""", outputs=4, wires=[[ui_ant_b], [ui_sd_b], [ui_ant_t], [ui_sd_t]])
add(id=nid("i"), type="inject", z=TAB_S, name="cada 1 s", props=[], repeat="1", crontab="", once=True, onceDelay="2",
    topic="", x=380, y=880, wires=[[f_ant]])

# enlaces hacia Gestión
lo_b = link_out(TAB_S, 1010, 280, "a Gestión: bomba", [LIN_B])
lo_t = link_out(TAB_S, 1010, 720, "a Gestión: tanque", [LIN_T])
nodes[[n["id"] for n in nodes].index(f_trad_b)]["wires"][4] = [lo_b]
nodes[[n["id"] for n in nodes].index(f_trad_t)]["wires"][5] = [lo_t]

# ================================================================ GESTIÓN
comment(TAB_G, 260, 40, "R1 (bomba): Bombeo.Alarma = 1 durante más de 10 s -> solicitud correctiva sobre B-101, prioridad '3'")
comment(TAB_G, 260, 300, "R2 (tanque): ascendente con alarma_temp o alarma_nivel -> solicitud correctiva sobre TR-01, prioridad '2'")
comment(TAB_G, 300, 520, "Odoo JSON-RPC (POST /jsonrpc): login una vez -> search_count (antirrepetición) -> create",
        "Sin paletas de terceros: function + http request + function. Dominio de la antirrepetición: "
        "[['equipment_id','=',id], ['stage_id.done','=',False]]. Sólo si cuenta 0 se crea la solicitud.")

ui_sol = ui_text(TAB_G, 1500, 760, G_E, "Última solicitud", 1)
ui_log = ui_text(TAB_G, 1500, 800, G_E, "Último evento de gestión", 2)
pub_erp = mqtt_out(TAB_G, 1500, 720, "planta/erp/solicitud", "planta/erp/solicitud")

f_fin = func(TAB_G, 1260, 760, "resultado create", r"""
if (msg.payload.error) { node.warn(msg.payload.error); return [null, null, { payload: 'error create: ' + msg.payload.error.data.message }]; }
const sol = msg.solicitud;
const eco = { id: msg.payload.result, equipo: sol.equipo, motivo: sol.motivo, prioridad: sol.vals.priority, ts: new Date().toISOString() };
return [{ payload: eco }, { payload: `#${eco.id} · ${eco.equipo} · ${eco.motivo}` }, { payload: 'creada la solicitud #' + eco.id }];""",
              outputs=3, wires=[[pub_erp], [ui_sol], [ui_log]])
h_create = http(TAB_G, 1060, 760, "Odoo create", [[f_fin]])
f_cnt = func(TAB_G, 860, 680, "¿hay abierta?", r"""
if (msg.payload.error) { node.warn(msg.payload.error); return [null, { payload: 'error search_count' }]; }
const n = msg.payload.result;
if (n > 0) return [null, { payload: `${msg.solicitud.equipo}: ya hay ${n} solicitud(es) abierta(s) -> no se duplica` }];
const o = flow.get('odoo');
msg.payload = { jsonrpc: '2.0', method: 'call', id: 3, params: { service: 'object', method: 'execute_kw',
  args: [o.db, flow.get('uid'), o.password, 'maintenance.request', 'create', [msg.solicitud.vals]] } };
msg.headers = { 'Content-Type': 'application/json' };
return [msg, null];""", outputs=2, wires=[[h_create], [ui_log]])
h_count = http(TAB_G, 860, 600, "Odoo search_count", [[f_cnt]])
f_q = func(TAB_G, 640, 600, "search_count", r"""
const o = flow.get('odoo');
msg.payload = { jsonrpc: '2.0', method: 'call', id: 2, params: { service: 'object', method: 'execute_kw',
  args: [o.db, flow.get('uid'), o.password, 'maintenance.request', 'search_count',
         [[['equipment_id', '=', msg.solicitud.vals.equipment_id], ['stage_id.done', '=', false]]]] } };
msg.headers = { 'Content-Type': 'application/json' };
return msg;""", wires=[[h_count]])
f_uid = func(TAB_G, 640, 680, "guardar uid", r"""
if (!msg.payload.result) { node.error('login de Odoo fallido', msg); return null; }
flow.set('uid', msg.payload.result);
return msg;""", wires=[[f_q]])
h_login = http(TAB_G, 440, 680, "Odoo login", [[f_uid]])
f_login = func(TAB_G, 440, 600, "¿uid?", r"""
// Identificarse UNA vez (common.login); el uid queda en el contexto del flujo.
const o = flow.get('odoo');
if (!o) { node.error('Faltan /data/odoo_credenciales.json'); return [null, null]; }
if (flow.get('uid')) return [null, msg];
msg.payload = { jsonrpc: '2.0', method: 'call', id: 1, params: { service: 'common', method: 'login', args: [o.db, o.user, o.password] } };
msg.headers = { 'Content-Type': 'application/json' };
return [msg, null];""", outputs=2, wires=[[h_login], [f_q]])
nodes[[n["id"] for n in nodes].index(h_login)]["wires"] = [[f_uid]]

# credenciales de Odoo fuera del repositorio
f_cred = func(TAB_G, 440, 900, "guardar credenciales", r"""
flow.set('odoo', msg.payload); flow.set('uid', null);
node.status({ fill: 'green', shape: 'dot', text: 'Odoo: base ' + msg.payload.db });
return null;""")
add(id=nid("j"), type="json", z=TAB_G, name="", property="payload", action="obj", pretty=False, x=290, y=900, wires=[[f_cred]])
add(id=nid("r"), type="file in", z=TAB_G, name="/data/odoo_credenciales.json", filename="/data/odoo_credenciales.json",
    filenameType="str", format="utf8", chunk=False, sendError=False, encoding="utf8", allProps=False, x=200, y=860, wires=[[nodes[-1]["id"]]])
add(id=nid("i"), type="inject", z=TAB_G, name="al arrancar", props=[], repeat="", crontab="", once=True, onceDelay="1",
    topic="", x=120, y=820, wires=[[nodes[-1]["id"]]])

# R1: alarma sostenida > 10 s
f_r1 = func(TAB_G, 640, 120, "R1 -> solicitud B-101", f"""
const p = msg.payload.presion || {{}};
msg.solicitud = {{ equipo: 'B-101', motivo: `R1 sobrepresión ${{p.bar}} bar (${{p.cuentas}} cuentas)`, vals: {{
  name: `B-101 · R1 sobrepresión · ${{p.bar}} bar`,
  equipment_id: {EQUIPO_B101}, maintenance_type: 'corrective', priority: '3',
  description: `<p>Valor medido: ${{p.cuentas}} cuentas (${{p.bar}} bar). Umbral: 818 cuentas (8,0 bar).</p>` +
               `<p>Hora del evento: ${{msg.payload.ts}}. Camino: Modbus TCP -> OPC UA (opcua-py) -> Node-RED.</p>` }} }};
return msg;""", wires=[[f_login]])
add(id=nid("tr"), type="trigger", z=TAB_G, name="sostenida > 10 s", op1="", op2="", op1type="nul", op2type="pay",
    duration="10", extend=False, overrideDelay=False, units="s", reset="", bytopic="all", topic="topic", outputs=1,
    x=420, y=120, wires=[[f_r1]])
trig = nodes[-1]["id"]
f_r1g = func(TAB_G, 420, 180, "alarma 0 -> cancelar", "msg.reset = true; return msg;", wires=[[trig]])
add(id=nid("sw"), type="switch", z=TAB_G, name="Alarma 1 / 0", property="payload.alarma", propertyType="msg",
    rules=[{"t": "eq", "v": "1", "vt": "num"}, {"t": "eq", "v": "0", "vt": "num"}], checkall="true", repair=False, outputs=2,
    x=250, y=140, wires=[[trig], [f_r1g]])
link_in(TAB_G, 100, 140, "de Supervisión: bomba", LIN_B, [[nodes[-1]["id"]]], [lo_b])

# R2: ascendente con alarma
f_r2 = func(TAB_G, 420, 360, "R2 -> solicitud TR-01", f"""
const d = msg.payload;
if (!d.alarma_temp && !d.alarma_nivel) return null;
const cual = d.alarma_temp ? `temperatura ${{d.temperatura}} °C fuera de [5, 30]` : `nivel ${{d.nivel}} % fuera de [20, 90]`;
msg.solicitud = {{ equipo: 'TR-01', motivo: 'R2 ' + cual, vals: {{
  name: `TR-01 · R2 ${{d.alarma_temp ? 'temperatura' : 'nivel'}} · ${{d.alarma_temp ? d.temperatura + ' °C' : d.nivel + ' %'}}`,
  equipment_id: {EQUIPO_TR01}, maintenance_type: 'corrective', priority: '2',
  description: `<p>Valor medido: ${{cual}}. Umbrales: temperatura [5, 30] °C, nivel [20, 90] %.</p>` +
               `<p>Hora del evento (ts_nodo): ${{d.ts}}, FCnt ${{d.fcnt}}. Camino: LoRaWAN -> ChirpStack -> MQTT -> Node-RED.</p>` }} }};
return msg;""", wires=[[f_login]])
link_in(TAB_G, 100, 360, "de Supervisión: tanque", LIN_T, [[f_r2]], [lo_t])

# prueba manual (Paso 33)
f_prueba = func(TAB_G, 420, 440, "solicitud de prueba", f"""
msg.solicitud = {{ equipo: 'TR-01', motivo: 'prueba manual (Paso 33)', vals: {{ name: 'TR-01 · prueba manual (Paso 33)',
  equipment_id: {EQUIPO_TR01}, maintenance_type: 'corrective', priority: '2', description: '<p>Prueba del flujo JSON-RPC.</p>' }} }};
return msg;""", wires=[[f_login]])
add(id=nid("i"), type="inject", z=TAB_G, name="Paso 33: prueba", props=[], repeat="", crontab="", once=False, onceDelay="",
    topic="", x=140, y=440, wires=[[f_prueba]])

out = sys.argv[1] if len(sys.argv) > 1 else "flows.json"
json.dump(nodes, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(nodes)} nodos -> {out}")
