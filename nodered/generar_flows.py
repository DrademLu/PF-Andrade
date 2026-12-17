"""Genera flows.json del proyecto final para el Node-RED del ot-lab (http://localhost:1880).

Pestañas:
  «Supervisión» (Nivel 2): camino cableado OPC UA -> MQTT y tablero; camino de radio ChirpStack -> MQTT y tablero;
                           antigüedad de cada dato y aviso «sin datos».
  «Gestión» (Nivel 3):     reglas R1 (bomba) y R2 (tanque) -> Odoo JSON-RPC con antirrepetición (search_count).
Tablero (node-red-dashboard, /ui): página «Planta» con los grupos «Cadena de datos (en vivo)», «EB-01 Bombeo»,
«TR-01 Tanque» y «Odoo · solicitudes». La cadena dibuja cada eslabón (N0 a N4) en verde, ámbar o rojo según la
antigüedad del dato y anima los enlaces mientras circulan datos; hay tendencias de presión, nivel y temperatura.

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
G_C = add(id="pfUiGC", type="ui_group", name="Cadena de datos (en vivo)", tab=UI_TAB, order=1, disp=True, width="18", collapse=False)
G_B = add(id="pfUiGB", type="ui_group", name="EB-01 Bombeo", tab=UI_TAB, order=2, disp=True, width="6", collapse=False)
G_T = add(id="pfUiGT", type="ui_group", name="TR-01 Tanque", tab=UI_TAB, order=3, disp=True, width="6", collapse=False)
G_E = add(id="pfUiGE", type="ui_group", name="Odoo · solicitudes", tab=UI_TAB, order=4, disp=True, width="6", collapse=False)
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
def ui_chart(z, x, y, group, label, order, ymin, ymax, older, unit_s, colors, interp="linear", dot=False, h=4):
    return add(id=nid("ch"), type="ui_chart", z=z, name=label, group=group, order=order, width=0, height=h, label=label,
               chartType="line", legend="true", xformat="HH:mm", interpolate=interp, nodata="esperando datos…", dot=dot,
               ymin=str(ymin), ymax=str(ymax), removeOlder=older, removeOlderPoints="", removeOlderUnit=str(unit_s),
               cutout=0, useOneColor=False, useUTC=False, colors=list(colors) + ["#9467bd"] * (9 - len(colors)),
               outputs=1, useDifferentColor=False, className="", x=x, y=y, wires=[[]])
def ui_template(z, x, y, group, name, order, html, w=0, h=0):
    return add(id=nid("tp"), type="ui_template", z=z, group=group, name=name, order=order, width=w, height=h, format=html,
               storeOutMessages=True, fwdInMessages=False, resendOnRefresh=True, templateScope="local", className="",
               x=x, y=y, wires=[[]])
def status_in(z, x, y, name, scope, wires):
    return add(id=nid("st"), type="status", z=z, name=name, scope=scope, x=x, y=y, wires=wires)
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
const B = flow.get('bomba') || {};                         // estado para el diagrama de la cadena
if (id.endsWith('Bombeo.Presion')) {
    const bar = Math.round(v * 100 / 1023) / 10;          // 0-1023 cuentas = 0-10 bar
    flow.set('presion', { cuentas: v, bar });
    B.cuentas = v; B.bar = bar; B.cambio = Date.now();
    out[0] = { topic: 'planta/bombeo/presion', payload: { cuentas: v, bar } };
    out[1] = { payload: bar };
} else if (id.endsWith('Bombeo.BombaMarcha')) {
    B.marcha = v; B.cambio = Date.now();
    out[0] = { topic: 'planta/bombeo/bomba', payload: v };
    out[2] = { payload: v ? 'EN MARCHA' : 'parada' };
} else if (id.endsWith('Bombeo.Alarma')) {
    B.alarma = v; B.cambio = Date.now();
    if (v && !flow.get('alarma_desde')) flow.set('alarma_desde', Date.now());   // cuenta atrás de R1 en el diagrama
    if (!v) flow.set('alarma_desde', null);
    out[0] = { topic: 'planta/bombeo/alarma', payload: v };
    out[3] = { payload: v ? '⚠ ALARMA (protección del PLC)' : 'normal' };
    out[4] = { payload: { alarma: v, presion: flow.get('presion') || null, ts: new Date().toISOString() } };
}
flow.set('bomba', B);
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
ui_tmp = ui_gauge(TAB_S, 1010, 600, G_T, "Temperatura", 2, "°C", 40, 5, 30, ("#ca3838", "#00b500", "#ca3838"))
ui_alt = ui_text(TAB_S, 1010, 640, G_T, "Alarmas", 3)
ui_cal = ui_text(TAB_S, 1010, 680, G_T, "Enlace", 4)
ui_ch_t = ui_chart(TAB_S, 1010, 760, G_T, "Nivel y temperatura (cada punto es un uplink, 2 h)", 7, 0, 100, 2, 3600,
                   ("#1e88e5", "#fb8c00"), dot=True)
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
flow.set('tanque', { nivel: d.nivel, temp: d.temperatura, aT: alarma.temperatura, aN: alarma.nivel,
                     rssi: cal.rssi, snr: cal.snr, sf: cal.sf, fcnt: cal.fcnt, rx: Date.now() });
return [
  [ { topic: 'planta/lorawan/temperatura', payload: d.temperatura },
    { topic: 'planta/lorawan/nivel',       payload: d.nivel },
    { topic: 'planta/lorawan/alarma',      payload: alarma },
    { topic: 'planta/lorawan/calidad',     payload: cal } ],
  { payload: d.nivel }, { payload: d.temperatura },
  { payload: (alarma.temperatura ? '⚠ temperatura ' : '') + (alarma.nivel ? '⚠ nivel' : '') || 'normal' },
  { payload: `RSSI ${cal.rssi} dBm · SNR ${cal.snr} dB · SF${cal.sf} · FCnt ${cal.fcnt}` },
  { payload: { alarma_temp: alarma.temperatura, alarma_nivel: alarma.nivel, nivel: d.nivel,
               temperatura: d.temperatura, ts: d.ts_iso, fcnt: cal.fcnt } },
  [ { topic: 'Nivel (%)', payload: d.nivel }, { topic: 'Temperatura (°C)', payload: d.temperatura } ]
];""", outputs=7, wires=[[pub_t], [ui_niv], [ui_tmp], [ui_alt], [ui_cal], [], [ui_ch_t]])
MQTT_UP = add(id=nid("m"), type="mqtt in", z=TAB_S, name="application/+/device/+/event/up", topic="application/+/device/+/event/up",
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

# ================================================================ SUPERVISIÓN · diagrama vivo de la cadena
comment(TAB_S, 230, 1020, "Diagrama vivo de la cadena (N0 a N4): estado de cada eslabón, cada 1 s",
        "Verde: dato al día. Ámbar (radio): se ha perdido al menos una trama. Rojo: sin datos o conexión caída. "
        "Los enlaces se animan mientras circulan datos: el cableado por lectura cada 1 s; la radio, 4 s tras cada uplink.")
f_st = func(TAB_S, 620, 1180, "guardar estado de conexión", r"""
// Nodos status: estado de los clientes OPC UA y del mqtt in (connected / disconnected).
const s = msg.status || {};
flow.set(msg.topic, { fill: s.fill || 'grey', text: s.text || '' });
return null;""")
f_tag_o = func(TAB_S, 400, 1160, "topic = st_opcua", "msg.topic = 'st_opcua'; return msg;", wires=[[f_st]])
f_tag_m = func(TAB_S, 400, 1200, "topic = st_mqtt", "msg.topic = 'st_mqtt'; return msg;", wires=[[f_st]])
status_in(TAB_S, 180, 1160, "estado OPC UA", [sub_cli, rd_cli], [[f_tag_o]])
status_in(TAB_S, 180, 1200, "estado MQTT", [MQTT_UP], [[f_tag_m]])

CADENA_HTML = r"""<style>
.pfc{display:grid;grid-template-columns:minmax(100px,1fr) 64px minmax(100px,1fr) 64px minmax(100px,1fr) 64px minmax(105px,1fr) 64px minmax(120px,1.15fr);row-gap:12px;font:12px/1.3 Roboto,Arial,sans-serif;color:#222;padding:4px}
.pfc .bx{border:2px solid #9e9e9e;border-radius:8px;padding:5px 8px;background:#fafafa;transition:background .4s,box-shadow .4s}
.pfc .bx.ok{border-color:#43a047;background:#f1f8e9}
.pfc .bx.warn{border-color:#fb8c00;background:#fff3e0}
.pfc .bx.bad{border-color:#e53935;background:#ffebee}
.pfc .bx.nuevo{box-shadow:0 0 0 4px #90caf9}
.pfc .nv{font-size:10px;color:#666;text-transform:uppercase;letter-spacing:.4px}
.pfc .tt{font-weight:700;font-size:13px}
.pfc .v{font-size:18px;font-weight:700;margin:2px 0}
.pfc .s{font-size:11px;color:#555}
.pfc .tag{display:inline-block;border-radius:4px;padding:0 5px;margin:2px 2px 0 0;font-size:11px;font-weight:700;color:#fff;background:#9e9e9e}
.pfc .tag.g{background:#43a047}.pfc .tag.r{background:#e53935}.pfc .tag.a{background:#fb8c00}
.pfc .fl{display:flex;flex-direction:column;justify-content:center;font-size:10px;color:#555;text-align:center;padding:0 2px}
.pfc .ln{position:relative;height:5px;border-radius:3px;background:#bdbdbd;overflow:hidden;margin:3px 0}
.pfc .fl.ok .ln{background:#a5d6a7}.pfc .fl.warn .ln{background:#ffcc80}.pfc .fl.bad .ln{background:#ef9a9a}
.pfc .fl.on .ln:after{content:'';position:absolute;top:0;left:-40%;width:40%;height:100%;background:#1e88e5;animation:pfmv .9s linear infinite}
@keyframes pfmv{from{left:-40%}to{left:100%}}
.pfc .fl.bad{color:#c62828;font-weight:700}
.pfley{font-size:10px;color:#777;margin-top:6px}
</style>
<div class="pfc" ng-if="msg.payload">
  <!-- camino cableado -->
  <div class="bx" ng-class="[msg.payload.b.ok?'ok':'bad', msg.payload.b.nuevo?'nuevo':'']" style="grid-column:1;grid-row:1">
    <div class="nv">N0 · campo</div><div class="tt">P1 · modbus-sim</div>
    <div class="v">{{msg.payload.b.bar}} bar</div><div class="s">{{msg.payload.b.cuentas}} cuentas</div>
  </div>
  <div class="fl" ng-class="msg.payload.b.ok?'ok on':'bad'" style="grid-column:2;grid-row:1">Modbus TCP<div class="ln"></div>:5020</div>
  <div class="bx" ng-class="[msg.payload.b.ok?'ok':'bad', msg.payload.b.nuevo?'nuevo':'']" style="grid-column:3;grid-row:1">
    <div class="nv">N1 · control</div><div class="tt">OpenPLC</div>
    <span class="tag" ng-class="msg.payload.b.marcha?'g':''">{{msg.payload.b.marcha?'EN MARCHA':'PARADA'}}</span>
    <span class="tag r" ng-if="msg.payload.b.alarma">ALARMA &gt;818</span>
    <div class="s" ng-if="msg.payload.b.alarma">{{msg.payload.b.r1 > 0 ? 'R1 → Odoo en ' + msg.payload.b.r1 + ' s' : 'R1 cumplida (> 10 s)'}}</div>
    <div class="s" ng-if="!msg.payload.b.alarma">protección local activa</div>
  </div>
  <div class="fl" ng-class="msg.payload.b.ok?'ok on':'bad'" style="grid-column:4;grid-row:1">Modbus TCP<div class="ln"></div>:502</div>
  <div class="bx" ng-class="msg.payload.opc.ok?'ok':'bad'" style="grid-column:5;grid-row:1">
    <div class="nv">N2 · pasarela</div><div class="tt">opcua-py</div>
    <div class="s">calidad: <b>{{msg.payload.b.estado}}</b></div><div class="s">antigüedad {{msg.payload.b.edad}}</div>
  </div>
  <div class="fl" ng-class="msg.payload.opc.ok?'ok on':'bad'" style="grid-column:6;grid-row:1">OPC UA<div class="ln"></div>:4840</div>
  <!-- camino de radio -->
  <div class="bx" ng-class="[msg.payload.t.est, msg.payload.t.pulso?'nuevo':'']" style="grid-column:1;grid-row:2">
    <div class="nv">N0 · campo (radio)</div><div class="tt">Heltec V3 · TR-01</div>
    <div class="v">{{msg.payload.t.nivel}} % · {{msg.payload.t.temp}} °C</div>
    <span class="tag r" ng-if="msg.payload.t.aN">nivel</span><span class="tag r" ng-if="msg.payload.t.aT">temperatura</span>
  </div>
  <div class="fl" ng-class="[msg.payload.t.est, msg.payload.t.pulso?'on':'']" style="grid-column:2;grid-row:2">LoRa 903,9 MHz<div class="ln"></div>SF10 · ~39 s</div>
  <div class="bx" ng-class="msg.payload.t.est" style="grid-column:3;grid-row:2">
    <div class="nv">N2 · pasarela</div><div class="tt">LoPy4 (1 canal)</div>
    <div class="s">RSSI {{msg.payload.t.rssi}} dBm</div><div class="s">SNR {{msg.payload.t.snr}} dB</div>
  </div>
  <div class="fl" ng-class="[msg.payload.t.est, msg.payload.t.pulso?'on':'']" style="grid-column:4;grid-row:2">UDP<div class="ln"></div>:1700</div>
  <div class="bx" ng-class="msg.payload.t.est" style="grid-column:5;grid-row:2">
    <div class="nv">N2 · servidor de red</div><div class="tt">ChirpStack l10</div>
    <div class="s">FCnt {{msg.payload.t.fcnt}}</div><div class="s">antigüedad {{msg.payload.t.edad}}</div>
  </div>
  <div class="fl" ng-class="[msg.payload.mqtt.ok?'ok':'bad', msg.payload.t.pulso&&msg.payload.mqtt.ok?'on':'']" style="grid-column:6;grid-row:2">MQTT<div class="ln"></div>:1883</div>
  <!-- convergencia -->
  <div class="bx" ng-class="msg.payload.mqtt.ok?'ok':'warn'" style="grid-column:7;grid-row:1 / span 2;display:flex;flex-direction:column;justify-content:center">
    <div class="nv">N2 SCADA · N3 MES</div><div class="tt">Node-RED</div>
    <div class="s">Supervisión → planta/#</div><div class="s">Gestión → R1, R2</div>
    <div class="s">broker: {{msg.payload.mqtt.txt || '?'}}</div>
  </div>
  <div class="fl" ng-class="[msg.payload.odoo.cfg?'ok':'bad', msg.payload.odoo.pulso?'on':'']" style="grid-column:8;grid-row:1 / span 2">JSON-RPC<div class="ln"></div>:8069</div>
  <div class="bx" ng-class="[msg.payload.odoo.cfg?'ok':'bad', msg.payload.odoo.pulso?'nuevo':'']" style="grid-column:9;grid-row:1 / span 2;display:flex;flex-direction:column;justify-content:center">
    <div class="nv">N4 · ERP</div><div class="tt">Odoo 17 · Mantenimiento</div>
    <div class="v">{{msg.payload.odoo.ult}}</div><div class="s">{{msg.payload.odoo.motivo}}</div>
    <div class="s" ng-if="msg.payload.odoo.ts">{{msg.payload.odoo.ts | date:'HH:mm:ss'}}</div>
    <div class="s" ng-if="!msg.payload.odoo.cfg">faltan las credenciales</div>
  </div>
</div>
<div class="pfley">Verde: dato al día · ámbar: falta al menos una trama de radio · rojo: sin datos o conexión caída ·
barra animada: datos circulando (cableado: lectura cada 1 s; radio: 4 s tras cada uplink) · halo azul: valor nuevo.</div>"""
ui_cad = ui_template(TAB_S, 1010, 1060, G_C, "diagrama de la cadena", 1, CADENA_HTML, w=18, h=6)
ui_ch_b = ui_chart(TAB_S, 1010, 1100, G_B, "Presión, disparo y rearme (10 min)", 6, 0, 10, 10, 60,
                   ("#1e88e5", "#e53935", "#fb8c00"), interp="step")
f_cad = func(TAB_S, 620, 1080, "estado de la cadena", r"""
const ahora = Date.now();
const fmt = s => s === null ? '—' : (s < 120 ? s.toFixed(0) + ' s' : (s / 60).toFixed(1) + ' min');
const B = flow.get('bomba') || {}, T = flow.get('tanque') || {};
const ob = flow.get('bomba_origen'), ot = flow.get('tanque_ts_nodo');
const ab = ob ? (ahora - ob) / 1000 : null, at = ot ? (ahora - ot) / 1000 : null;
const estado = flow.get('bomba_estado') || '?';
const okB = ab !== null && ab <= LIM_B && /^Good/.test(estado);
const stO = flow.get('st_opcua') || {}, stM = flow.get('st_mqtt') || {};
// radio: verde hasta ~2 periodos (90 s), ámbar hasta el límite de «sin datos», rojo después
const estT = at === null || at > LIM_T ? 'bad' : (at > 90 ? 'warn' : 'ok');
const desde = flow.get('alarma_desde');
const sol = global.get('pf_ultima_sol');
const odoo = { cfg: !!global.get('pf_odoo_cfg'), ult: sol ? '#' + sol.id + ' · ' + sol.equipo : 'sin solicitudes',
               motivo: sol ? sol.motivo : '', ts: sol ? sol.ts : null,
               pulso: !!sol && ahora - new Date(sol.ts).getTime() < 6000,
               ev: global.get('pf_ultimo_evento') || null };      // último evento de Gestión (creada / no se duplica / error)
const diag = { payload: {
  b: { ok: okB, bar: B.bar ?? '—', cuentas: B.cuentas ?? '—', marcha: !!B.marcha, alarma: !!B.alarma,
       estado, edad: fmt(ab), nuevo: ahora - (B.cambio || 0) < 2000,
       r1: desde ? Math.max(0, Math.ceil(10 - (ahora - desde) / 1000)) : null },
  opc: { ok: okB && stO.fill !== 'red', txt: stO.text || '' },
  t: { est: estT, nivel: T.nivel ?? '—', temp: T.temp ?? '—', aT: !!T.aT, aN: !!T.aN, rssi: T.rssi ?? '—',
       snr: T.snr ?? '—', fcnt: T.fcnt ?? '—', edad: fmt(at), pulso: ahora - (T.rx || 0) < 4000 },
  // sin estado registrado (se conectó antes de desplegar): se deduce de que lleguen ascendentes
  mqtt: { ok: stM.fill ? stM.fill === 'green' : estT !== 'bad', txt: stM.fill ? (stM.fill === 'green' ? 'conectado' : 'desconectado') : (estT !== 'bad' ? 'recibiendo' : '?') },
  seg: flow.get('seg') || { n: 0 },                        // tráfico registrado por el honeypot Conpot
  odoo } };
// tendencia de presión: sólo con dato al día (el hueco del gráfico ES el corte)
const tend = okB && B.bar !== undefined ? [ { topic: 'Presión (bar)', payload: B.bar },
  { topic: 'Disparo 8,0 bar', payload: 8.0 }, { topic: 'Rearme 7,0 bar', payload: 7.0 } ] : null;
flow.set('diag', diag.payload);                            // lo sirve GET /pf/estado (presentación 3D)
return [diag, tend];""".replace("LIM_B", str(LIM_BOMBA_S)).replace("LIM_T", str(LIM_TANQUE_S)),
             outputs=2, wires=[[ui_cad], [ui_ch_b]])

# estado de la cadena en JSON, de solo lectura, para presentacion/ (escena 3D)
comment(TAB_S, 230, 1260, "GET /pf/estado: estado de la cadena en JSON (solo lectura) para la escena 3D de presentacion/")
http_resp = add(id=nid("hr"), type="http response", z=TAB_S, name="", statusCode="", headers={}, x=830, y=1300, wires=[])
f_est = func(TAB_S, 620, 1300, "estado (JSON)", r"""
msg.payload = Object.assign({ ts: new Date().toISOString() }, flow.get('diag') || {});
msg.headers = { 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store' };
return msg;""", wires=[[http_resp]])
add(id=nid("hi"), type="http in", z=TAB_S, name="", url="/pf/estado", method="get", upload=False, swaggerDoc="",
    x=400, y=1300, wires=[[f_est]])

# tráfico que registra el honeypot (lo envía otlab/vigia_conpot.py leyendo el log de Conpot)
comment(TAB_S, 230, 1360, "POST /pf/seguridad: cada petición que registra Conpot (otlab/vigia_conpot.py lee su log)")
http_resp2 = add(id=nid("hr"), type="http response", z=TAB_S, name="", statusCode="", headers={}, x=830, y=1400, wires=[])
f_seg = func(TAB_S, 620, 1400, "registrar tráfico Conpot", r"""
const e = msg.payload || {};
const s = flow.get('seg') || { n: 0, lista: [] };
s.n++;
s.ultimo = { ts: new Date().toISOString(), proto: e.proto || '?', ip: e.ip || '?', fc: e.fc ?? '?', unidad: e.unidad ?? '?',
             req: String(e.req || '').slice(0, 40) };
s.lista = [s.ultimo, ...(s.lista || [])].slice(0, 10);
flow.set('seg', s);
node.status({ fill: 'red', shape: 'dot', text: `Conpot: ${s.n} peticiones · última ${s.ultimo.ip} FC${s.ultimo.fc}` });
msg.payload = { ok: true, n: s.n };
return msg;""", wires=[[http_resp2]])
add(id=nid("hi"), type="http in", z=TAB_S, name="", url="/pf/seguridad", method="post", upload=False, swaggerDoc="",
    x=400, y=1400, wires=[[f_seg]])

add(id=nid("i"), type="inject", z=TAB_S, name="cada 1 s", props=[], repeat="1", crontab="", once=True, onceDelay="2",
    topic="", x=380, y=880, wires=[[f_ant, f_cad]])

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
HIST_HTML = r"""<style>.pfh{width:100%;border-collapse:collapse;font:12px Roboto,Arial,sans-serif}
.pfh td{padding:3px 4px;border-bottom:1px solid #eee;vertical-align:top}.pfh td:first-child{color:#777;white-space:nowrap}
.pfh tr.c td:last-child{color:#2e7d32;font-weight:700}.pfh tr.n td:last-child{color:#555}.pfh tr.e td:last-child{color:#c62828}</style>
<table class="pfh"><tr ng-repeat="r in msg.payload" ng-class="r.k"><td>{{r.ts | date:'HH:mm:ss'}}</td><td>{{r.txt}}</td></tr>
<tr ng-if="!msg.payload.length"><td></td><td>sin eventos todavía</td></tr></table>"""
ui_hist = ui_template(TAB_G, 1500, 840, G_E, "historial de gestión", 3, HIST_HTML, w=6, h=4)
f_hist = func(TAB_G, 1260, 840, "historial (8 últimos)", r"""
// creadas en verde, «no se duplica» en gris, errores en rojo
const t = String(msg.payload);
const k = /^creada/.test(t) ? 'c' : (/error/.test(t) ? 'e' : 'n');
const h = flow.get('hist') || [];
h.unshift({ ts: new Date().toISOString(), txt: t, k });
global.set('pf_ultimo_evento', h[0]);                    // para /pf/estado (presentación 3D)
h.length = Math.min(h.length, 8);
flow.set('hist', h);
return { payload: h };""", wires=[[ui_hist]])

f_fin = func(TAB_G, 1260, 760, "resultado create", r"""
if (msg.payload.error) { node.warn(msg.payload.error); return [null, null, { payload: 'error create: ' + msg.payload.error.data.message }]; }
const sol = msg.solicitud;
const eco = { id: msg.payload.result, equipo: sol.equipo, motivo: sol.motivo, prioridad: sol.vals.priority, ts: new Date().toISOString() };
global.set('pf_ultima_sol', eco);                         // para el diagrama de la cadena (pestaña Supervisión)
return [{ payload: eco }, { payload: `#${eco.id} · ${eco.equipo} · ${eco.motivo}` }, { payload: 'creada la solicitud #' + eco.id }];""",
              outputs=3, wires=[[pub_erp], [ui_sol], [ui_log, f_hist]])
h_create = http(TAB_G, 1060, 760, "Odoo create", [[f_fin]])
f_cnt = func(TAB_G, 860, 680, "¿hay abierta?", r"""
if (msg.payload.error) { node.warn(msg.payload.error); return [null, { payload: 'error search_count' }]; }
const n = msg.payload.result;
if (n > 0) return [null, { payload: `${msg.solicitud.equipo}: ya hay ${n} solicitud(es) abierta(s) -> no se duplica` }];
const o = flow.get('odoo');
msg.payload = { jsonrpc: '2.0', method: 'call', id: 3, params: { service: 'object', method: 'execute_kw',
  args: [o.db, flow.get('uid'), o.password, 'maintenance.request', 'create', [msg.solicitud.vals]] } };
msg.headers = { 'Content-Type': 'application/json' };
return [msg, null];""", outputs=2, wires=[[h_create], [ui_log, f_hist]])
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
flow.set('odoo', msg.payload); flow.set('uid', null); global.set('pf_odoo_cfg', true);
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
