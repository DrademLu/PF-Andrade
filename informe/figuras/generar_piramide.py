"""Genera piramide_pf.drawio (Fig. PF.3, pirámide CIM según IEC 62264-1) con los datos de la Tabla PF.8.

python generar_piramide.py piramide_pf.drawio
Luego: abrir en draw.io → File → Export as → PNG (zoom 200 %, fondo blanco) → ReporteLatex/Img/piramide_pf.png
"""
import html
import os
import sys

out = sys.argv[1] if len(sys.argv) > 1 else "piramide_pf.drawio"
cells = []
n = [1]


def nid():
    n[0] += 1
    return f"c{n[0]}"


def vertex(value, x, y, w, h, style):
    i = nid()
    cells.append(f'<mxCell id="{i}" value="{html.escape(value, quote=True)}" style="{style}" vertex="1" parent="1">'
                 f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
    return i


def edge(src, dst, style, sp=None, tp=None):
    i = nid()
    s = f' source="{src}"' if src else ''
    t = f' target="{dst}"' if dst else ''
    pts = ''
    if sp:
        pts += f'<mxPoint x="{sp[0]}" y="{sp[1]}" as="sourcePoint"/>'
    if tp:
        pts += f'<mxPoint x="{tp[0]}" y="{tp[1]}" as="targetPoint"/>'
    cells.append(f'<mxCell id="{i}" value="" style="{style}" edge="1" parent="1"{s}{t}>'
                 f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry></mxCell>')


F = "fontFamily=Arial;html=1;whiteSpace=wrap;"
BAND = F + "shape=trapezoid;perimeter=trapezoidPerimeter;fixedSize=1;size=60;fillColor=#F4F6F9;strokeColor=#6B7A90;strokeWidth=2;"


def box(fill, stroke):
    return F + f"rounded=1;arcSize=8;fillColor={fill};strokeColor={stroke};strokeWidth=2;fontSize=18;"


BLUE = box("#DBE8F6", "#1F5FA8")
ORNG = box("#FDEBD3", "#E07B00")
GREEN = box("#E3F1E4", "#2E7D32")
NOTE = F + "rounded=1;fillColor=#FFFFFF;strokeColor=#E07B00;dashed=1;strokeWidth=2;fontSize=15;fontColor=#8A5A00;"
LVL = F + "text;align=left;verticalAlign=middle;fontSize=20;"
SCALE = F + "rounded=1;fillColor=#FFFFFF;strokeColor=#6B7A90;fontSize=15;"
EL = "edgeStyle=orthogonalEdgeStyle;rounded=0;endArrow=block;endFill=1;strokeWidth=2.5;html=1;"
EBLUE = EL + "strokeColor=#1F5FA8;"
EORNG = EL + "strokeColor=#E07B00;dashed=1;"
EGREEN = EL + "strokeColor=#2E7D32;"
LBL = "fontFamily=Arial;html=1;text;verticalAlign=middle;fontSize=14;"

CX = 980
bands = [  # (nivel, y, h, ancho, escala de tiempo)
    ("<b>N4 · Empresa</b><br>(ERP)", 60, 140, 560, "días<br>(orden de trabajo<br>hasta Reparado)"),
    ("<b>N3 · Gestión</b><br>(MOM: reglas, órdenes de trabajo)", 210, 150, 860, "10 s (R1: alarma sostenida)<br>minutos a horas<br>(vida de una solicitud)"),
    ("<b>N2 · Supervisión</b><br>(SCADA, pasarelas, red LoRaWAN)", 370, 300, 1300, "bomba: lectura cada 1 s<br>(retardo OPC UA 0,2–0,8 s)<br>tanque: ~39 s por uplink"),
    ("<b>N1 · Control</b><br>(PLC, protección)", 680, 140, 1460, "100 ms<br>(ciclo del PLC)"),
    ("<b>N0 · Proceso</b><br>(campo, sensores, actuadores)", 830, 150, 1600, "cable: muestreo cada 100 ms<br>radio: ~39 s"),
]
for lvl, y, h, w, sc in bands:
    vertex("", CX - w / 2, y, w, h, BAND)
    vertex(lvl, 0, y + h / 2 - 40, 175, 80, LVL)
    vertex(sc, 1800, y + h / 2 - 45, 240, 90, SCALE)
vertex("<b>Escala de tiempo</b>", 1800, 15, 240, 34, F + "text;align=center;fontSize=18;")

C, R = 700, 1250  # ejes de los caminos cableado y de radio
odoo = vertex("<b>Odoo 17 · Mantenimiento</b><br>ERP · <i>maintenance.request</i><br>192.168.1.63 · :8069", CX - 200, 90, 400, 85, GREEN)
nrg = vertex("<b>Node-RED «Gestión»</b><br>R1, R2 y antirrepetición<br>172.28.0.52 / 192.168.1.203:1880", CX - 200, 245, 400, 85, GREEN)
nrs = vertex("<b>Node-RED «Supervisión»</b><br>SCADA · tablero /ui (cable + radio)<br>192.168.1.203:1880", C - 200, 390, 400, 85, BLUE)
opc = vertex("<b>opcua-py</b> · pasarela Modbus → OPC UA<br>objeto Bombeo<br>opc.tcp://172.28.0.21:4840/lab/", C - 200, 570, 400, 85, BLUE)
brk = vertex("<b>tab-broker</b> · broker MQTT<br>192.168.1.50:1883", R - 200, 385, 400, 60, ORNG)
cs = vertex("<b>ChirpStack</b> · servidor de red<br>192.168.1.80 / .81 · web :8089", R - 200, 490, 400, 60, ORNG)
gw = vertex("<b>LoPy4</b> · gateway LoRaWAN de 1 canal<br>903,9 MHz SF10 · IP DHCP del campus", R - 200, 595, 400, 65, ORNG)
plc = vertex("<b>OpenPLC</b> · lógica y protección<br>disparo &gt; 818 · rearme &lt; 716 · ciclo 100 ms<br>172.28.0.10:502", C - 210, 707, 420, 85, BLUE)
vertex("«LoRaWAN no cierra lazos de control»<br>(N1 vacío en el camino de radio)", 1280, 715, 300, 70, NOTE)
sim = vertex("<b>modbus-sim</b> · bomba EB-01<br>transmisor de presión y pulsadores<br>172.28.0.30:5020", C - 210, 862, 420, 85, BLUE)
hel = vertex("<b>Heltec V3</b> · tanque TR-01<br>nivel y temperatura<br>DevEUI …E747A8", R - 200, 862, 400, 85, ORNG)

for a, b, st in [(sim, plc, EBLUE + "startArrow=block;startFill=1;"), (plc, opc, EBLUE), (opc, nrs, EBLUE),
                 (hel, gw, EORNG), (gw, cs, EORNG), (cs, brk, EORNG),
                 (brk, nrs, EORNG + "startArrow=block;startFill=1;"),
                 (nrs, nrg, EGREEN + "exitX=0.5;exitY=0;entryX=0;entryY=0.5;"), (nrg, odoo, EGREEN),
                 (nrg, brk, EGREEN + "exitX=1;exitY=0.5;entryX=0.5;entryY=0;")]:
    edge(a, b, st)

# etiquetas de las flechas: textos sueltos junto a la línea, para que no tapen las cajas
for txt, x, y, w, h, al in [
    ("<b>Modbus TCP :5020</b><br>FC3 / FC15 cada 100 ms (maestro: OpenPLC)", 710, 800, 330, 55, "left"),
    ("<b>Modbus TCP :502</b><br>FC3 de HR 0, 1, 4 y 5", 710, 660, 300, 44, "left"),
    ("<b>OPC UA :4840</b><br>suscripción · seguridad None", 710, 500, 320, 44, "left"),
    ("<b>LoRaWAN 1.0.4</b> · 903,9 MHz SF10<br>9 B · FPort 1 · ~39 s", 1000, 700, 240, 54, "right"),
    ("<b>Semtech UDP :1700</b>", 1260, 555, 220, 36, "left"),
    ("<b>MQTT :1883</b><br>application/+/device/+/event/up", 1260, 446, 300, 44, "left"),
    ("<b>MQTT :1883</b><br>planta/bombeo/*<br>planta/lorawan/*", 905, 445, 140, 56, "center"),
    ("eventos de alarma<br>(flujo interno)", 566, 300, 127, 44, "right"),
    ("<b>HTTP JSON-RPC :8069</b><br>search_count + create", 988, 190, 330, 44, "left"),
    ("<b>MQTT :1883</b><br>planta/erp/solicitud", 1260, 305, 230, 44, "left"),
]:
    vertex(txt, x, y, w, h, LBL + f"align={al};")

vertex("◄ <b>CAMINO CABLEADO</b> (estación de bombeo EB-01) ►", C - 260, 990, 520, 32, F + "text;align=center;fontSize=17;")
vertex("◄ <b>CAMINO DE RADIO</b> (tanque TR-01) ►", R - 240, 990, 480, 32, F + "text;align=center;fontSize=17;")

# leyenda
vertex("", 180, 1040, 560, 130, F + "rounded=1;fillColor=#FFFFFF;strokeColor=#6B7A90;")
vertex("<b>Leyenda</b>", 195, 1045, 120, 26, F + "text;align=left;fontSize=15;")
for k, (st, txt) in enumerate([(EBLUE, "Camino cableado (Modbus TCP, OPC UA)"),
                               (EORNG, "Camino de radio (LoRaWAN, UDP, MQTT)"),
                               (EGREEN, "Gestión (MOM) y ERP")]):
    y = 1085 + 28 * k
    edge(None, None, st, sp=(200, y), tp=(280, y))
    vertex(txt, 295, y - 13, 430, 26, F + "text;align=left;fontSize=15;")

# seguridad transversal
vertex("<b>Seguridad (transversal)</b><br>Conpot (honeypot ICS) · 172.28.0.90 · Modbus :5020, S7 :10201<br>"
       "Capturas G1–G6: Modbus y MQTT en claro (G1, G2, G4); OPC UA None y Basic256Sha256 (G3, G5); UDP 1700 (G6)",
       770, 1040, 1270, 130, F + "rounded=1;fillColor=#FDECEA;strokeColor=#C62828;strokeWidth=2;fontSize=15;align=left;spacingLeft=12;")

xml = ('<mxfile host="app.diagrams.net"><diagram id="piramide" name="Fig. PF.3">'
       '<mxGraphModel dx="2060" dy="1200" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" '
       'fold="1" page="1" pageScale="1" pageWidth="2060" pageHeight="1190" background="#FFFFFF" math="0" shadow="0">'
       '<root><mxCell id="0"/><mxCell id="1" parent="0"/>' + ''.join(cells) + '</root></mxGraphModel></diagram></mxfile>')
d = os.path.dirname(out)
if d:
    os.makedirs(d, exist_ok=True)
open(out, 'w', encoding='utf-8').write(xml)
print(out, len(cells), 'celdas')
