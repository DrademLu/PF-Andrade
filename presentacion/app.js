// Escena 3D del PF: pirámide IEC 62264-1 con los equipos, los enlaces animados y las evidencias de cada fase.
// Datos en vivo: GET http://localhost:1880/pf/estado (Node-RED, pestaña Supervisión). Sin Node-RED entra en modo
// DEMOSTRACIÓN y lo dice en pantalla: esos valores son simulados y no son mediciones.
import * as THREE from 'three';
import { OrbitControls } from './vendor/OrbitControls.js';
import { CSS2DRenderer, CSS2DObject } from './vendor/CSS2DRenderer.js';
import { Gemelo } from './gemelo.js';

const EV = '../Evidencias/';
const URL_ESTADO = 'http://localhost:1880/pf/estado';
const H = 3.8;                       // separación vertical entre niveles

// ------------------------------------------------------------------ modelo (textos de PIRAMIDE_PF.md y TABLAS_PF.md)
const NIVELES = [
  { n: 0, nombre: 'N0 · Proceso', esc: 'variables físicas', w: 38, d: 11, color: 0x2e7d32, css: '#43a047' },
  { n: 1, nombre: 'N1 · Control', esc: '100 ms (ciclo del PLC)', w: 34, d: 10, color: 0x1565c0, css: '#1e88e5' },
  { n: 2, nombre: 'N2 · Supervisión', esc: '1 s bomba · ~39 s tanque', w: 30, d: 9, color: 0x6a1b9a, css: '#ab47bc' },
  { n: 3, nombre: 'N3 · Operaciones (MOM)', esc: '10 s (R1) · min – h', w: 16, d: 7, color: 0xef6c00, css: '#fb8c00' },
  { n: 4, nombre: 'N4 · Empresa (ERP)', esc: 'días – meses', w: 10, d: 6, color: 0xc62828, css: '#e53935' },
];

const EQ = {
  campo: { nombre: 'modbus-sim', sub: 'bomba EB-01 · campo simulado', nivel: 0, pos: [-12, 0], color: 0x66bb6a,
    ficha: { 'IP:puerto': '172.28.0.30:5020', 'Protocolo': 'Modbus TCP (esclavo)' },
    desc: 'Transmisor de presión P1 y pulsadores de la bomba. campo.py escribe la presión: 0–1023 cuentas = 0–10 bar.',
    datos: ['Lectura HR 0–5 = [presión, marcha, –, –, orden, alarma]', 'OpenPLC lo consulta cada 100 ms (FC3 / FC15)'],
    caps: ['F1_01_lectura_HR0-5.png', 'G1_modbus5020_1.png', 'F5_11a_campo_disparo_sol9.png'] },
  heltec: { nombre: 'Heltec V3', sub: 'tanque TR-01 · nodo LoRaWAN', nivel: 0, pos: [12, 0], color: 0x66bb6a,
    ficha: { 'DevEUI': '…E747A8', 'Protocolo': 'LoRaWAN 1.0.4 · US915 FSB2', 'Trama': '9 B · FPort 1' },
    desc: 'Temperatura y nivel del tanque (simulados en el nodo), con marca de tiempo de la red. Solo informa: no cierra lazos.',
    datos: ['SF10 · 370 ms en el aire por trama', 'Un uplink cada ~39 s (regla del 1 %)', 'Alarma: T fuera de [5, 30] °C o nivel fuera de [20, 90] %'],
    caps: ['F3_03_monitor_serie_fcnt3.png', 'PF7_tanque_serie.png'] },
  plc: { nombre: 'OpenPLC', sub: 'lógica y protección de la bomba', nivel: 1, pos: [-12, 0], color: 0x42a5f5,
    ficha: { 'IP:puerto': '172.28.0.10:502', 'Programa': 'bombeo.st · ciclo 100 ms' },
    desc: 'La protección vive aquí y funciona sin red: disparo por encima de 818 cuentas; rearme con presión por debajo de 716.',
    datos: ['HR0 presión · HR1 marcha · HR4 orden (FC6) · HR5 alarma', 'F6: con el enlace cortado, la bomba quedó protegida'],
    caps: ['G2_modbus502_Query.png', 'G2_modbus502_response.png', 'PF7_bomba_800.png'] },
  vacio: { nombre: 'LoRaWAN no cierra lazos', sub: 'N1 vacío en el camino de radio', nivel: 1, pos: [12, 0], fantasma: true },
  opcua: { nombre: 'opcua-py', sub: 'pasarela OPC UA · objeto Bombeo', nivel: 2, pos: [-12, 0], color: 0xba68c8,
    ficha: { 'Endpoint': 'opc.tcp://172.28.0.21:4840/lab/', 'NodeId': 'ns=2;s=Bombeo.Presion …' },
    desc: 'Expone Bombeo.Presion, BombaMarcha, Bomba y Alarma como UInt16 de solo lectura.',
    datos: ['P1 → OPC UA en 0,166 s (piden < 2 s)', 'Escritura en Bombeo.Bomba: BadNotWritable', 'Con Basic256Sha256 el tráfico va cifrado'],
    caps: ['F2_01.png', 'F2_04.png', 'G3_opcua_None.png', 'G5_opcua_Basic256.png'] },
  lopy: { nombre: 'LoPy4', sub: 'gateway de 1 canal', nivel: 2, pos: [12, 0], color: 0x4dd0e1,
    ficha: { 'EUI': '30AEA4FFFE50578C', 'Radio': '903,9 MHz · SF10 · 125 kHz', 'Hacia el LNS': 'Semtech UDP :1700' },
    desc: 'Pasarela de un canal, por sugerencia del docente, en lugar del HT-M7603. Solo reenvía tramas.',
    datos: ['Bajada (JoinAccept) en 923,3 MHz', 'IP por DHCP del campus: se indica con lns <IP>'],
    caps: ['F3_01_gateway_online.png'] },
  chirp: { nombre: 'ChirpStack', sub: 'servidor de red (pila l10)', nivel: 2, pos: [6, 0], color: 0x4dd0e1,
    ficha: { 'IP': '192.168.1.80/.81', 'Web': ':8089', 'Región': 'us915_1 (1 canal)' },
    desc: 'OTAA, deduplicación, decodificador JavaScript y publicación de cada uplink en MQTT.',
    datos: ['Decodificador: temperatura, nivel, alarmas, ts_nodo', 'Evento join y uplinks con FCnt creciente (F3)'],
    caps: ['F3_02_chirpstack_events_fcnt3.png', 'PF7_tanque_chirpstack.png', 'F0_03_odoo_chirpstack.png'] },
  broker: { nombre: 'tab-broker', sub: 'Mosquitto', nivel: 2, pos: [0, 0], color: 0x64b5f6,
    ficha: { 'IP:puerto': '192.168.1.50:1883', 'Protocolo': 'MQTT 3.1.1, sin TLS' },
    desc: 'Bus de mensajes de la planta: event/up de ChirpStack, planta/bombeo/*, planta/lorawan/* y planta/erp/solicitud.',
    datos: ['Sin TLS: el tráfico se lee en claro (G4)'],
    caps: ['F3_04_mosquitto_sub_fcnt3.png', 'G4_mqtt1883.png', 'F5_11_mqtt_erp_solicitud.png'] },
  scada: { nombre: 'Node-RED «Supervisión»', sub: 'SCADA y tablero /ui', nivel: 2, pos: [-6, 0], color: 0xba68c8,
    ficha: { 'IP:puerto': '192.168.1.203:1880', 'Entradas': 'OPC UA (suscripción) + MQTT' },
    desc: 'Junta los dos caminos, calcula la antigüedad de cada dato y avisa «sin datos».',
    datos: ['Tanque: «SIN DATOS» a los ~216 s sin uplink', 'Bomba: aviso en cuanto se corta el enlace del PLC'],
    caps: ['F4_01_supervision.png', 'F6_00.png', 'F6_01.png', 'F6_02_reconexion_bomba_protegida.png', 'F4_08_sin_datos_tanque.png', 'PF7_tanque_tablero.jpeg'] },
  mes: { nombre: 'Node-RED «Gestión»', sub: 'reglas R1, R2 y antirrepetición', nivel: 3, pos: [0, 0], color: 0xffb74d,
    ficha: { 'R1': 'alarma bomba > 10 s → B-101, prioridad 3', 'R2': 'uplink con alarma → TR-01, prioridad 2' },
    desc: 'Antes de crear consulta search_count de solicitudes abiertas del equipo: si hay una, no duplica.',
    datos: ['R1: solicitud a los 10,6 s del disparo', 'Con una solicitud abierta: «no se duplica»'],
    caps: ['F4_02.png', 'F5_08_tablero_tanque_no_duplica.png', 'F5_13_tablero_creada_8.png'] },
  odoo: { nombre: 'Odoo 17', sub: 'Mantenimiento', nivel: 4, pos: [0, 0], color: 0xef5350,
    ficha: { 'IP:puerto': '192.168.1.63:8069', 'Modelo': 'maintenance.request', 'API': 'JSON-RPC' },
    desc: 'Recibe las solicitudes correctivas de B-101 y TR-01. Solo informa y propone: no controla nada.',
    datos: ['Una sola solicitud abierta por equipo', 'Cerrada (Reparado) y repetida: se crea una nueva'],
    caps: ['F5_04.png', 'F5_12_odoo_B101_una_abierta.png', 'F5_09_tanque_sol7.png', 'F5_08b_odoo_6_y_5_abiertas.png'] },
  conpot: { nombre: 'Conpot', sub: 'honeypot · seguridad transversal', nivel: 1, pos: [27, 6], color: 0xff5252, fuera: true,
    ficha: { 'IP': '172.28.0.90', 'Servicios': 'Modbus :5020 · S7 :10201' },
    desc: 'Señuelo en la red OT: registra el reconocimiento y los ataques.',
    datos: ['H1: reconocimiento con nmap', 'H2: ataque Modbus y su registro en el log'],
    caps: ['H2_01_ataque_y_log_conpot.png'] },
  atac: { nombre: 'Atacante', sub: 'campo-pf en la red OT', nivel: 0, pos: [24, 10], color: 0xff1744, fuera: true,
    ficha: { 'IP': '172.28.0.2', 'Herramientas': 'nmap · attack_modbus.py' },
    desc: 'Equipo dentro de la red OT que hace reconocimiento y envía peticiones Modbus (FC03 y FC06) al Conpot. Modbus TCP no autentica: contra un PLC real, la escritura se aceptaría.',
    datos: ['H1: reconocimiento con nmap', 'H2: FC06 y FC03 contra el honeypot, todas registradas'],
    caps: ['H2_01_ataque_y_log_conpot.png'] },
};

const P = { ataque: 0xff1744, modbus: 0xffa726, opcua: 0xce93d8, lora: 0x69f0ae, udp: 0x26c6da, mqtt: 0x42a5f5, rpc: 0xff4081, int: 0xb0bec5 };
const ENL = [
  { de: 'campo', a: 'plc', p: 'modbus', txt: 'Modbus TCP :5020' },
  { de: 'plc', a: 'opcua', p: 'modbus', txt: 'Modbus TCP :502' },
  { de: 'opcua', a: 'scada', p: 'opcua', txt: 'OPC UA :4840' },
  { de: 'heltec', a: 'lopy', p: 'lora', txt: 'LoRa 903,9 MHz SF10', alto: 4.5, discontinuo: true },
  { de: 'lopy', a: 'chirp', p: 'udp', txt: 'UDP :1700' },
  { de: 'chirp', a: 'broker', p: 'mqtt', txt: 'MQTT event/up' },
  { de: 'broker', a: 'scada', p: 'mqtt', txt: 'MQTT :1883' },
  { de: 'scada', a: 'mes', p: 'int', txt: 'enlace interno' },
  { de: 'mes', a: 'odoo', p: 'rpc', txt: 'JSON-RPC :8069' },
  { de: 'mes', a: 'broker', p: 'mqtt', txt: 'planta/erp/solicitud' },
  { de: 'atac', a: 'conpot', p: 'ataque', txt: 'Modbus :5020 (ataque)', discontinuo: true, alto: 2.5 },
];
const LEYENDA = [['ataque', 'Ataque (honeypot)'], ['modbus', 'Modbus TCP'], ['opcua', 'OPC UA'], ['lora', 'LoRaWAN (radio)'], ['udp', 'Semtech UDP'],
                 ['mqtt', 'MQTT'], ['rpc', 'JSON-RPC (Odoo)']];

const RECORRIDO = [
  { id: 'Vivo', t: 'Proceso en tiempo real', foco: null, caps: [],
    vista: { pos: [0, 8.5, 33], target: [0, 3.2, 2] },
    txt: 'Gemelo digital alimentado por Node-RED cada segundo: el manómetro y el impulsor siguen a la bomba EB-01; el agua del tanque TR-01 sube o baja con cada uplink. Las pantallas muestran la tendencia y la lista de la izquierda, los eventos.' },
  { id: 'Vista', t: 'Vista general', foco: null,
    txt: 'Dos caminos que terminan en Odoo: el cableado (bomba, izquierda) y el de radio (tanque, derecha). Se juntan en Node-RED.',
    caps: ['../ReporteLatex/Img/piramide_pf.png'] },
  { id: 'F0', t: 'F0 · Entorno', foco: null,
    txt: 'Contenedores del ot-lab y pila l10 en marcha; ChirpStack en :8089 y Odoo en :8069 con Mantenimiento; Node-RED conectado al broker 192.168.1.50:1883.',
    caps: ['F0_01_docker_ps.png', 'F0_02_nodered_mqtt_connected.png', 'F0_03_odoo_chirpstack.png'] },
  { id: 'F1', t: 'F1 · PLC Modbus TCP', foco: 'plc', txt: 'Lectura de los registros HR 0–5 del OpenPLC y su tráfico Modbus.',
    caps: ['F1_01_lectura_HR0-5.png', 'G2_modbus502_Query.png', 'G2_modbus502_response.png'] },
  { id: 'F2', t: 'F2 · OPC UA', foco: 'opcua',
    txt: 'Objects → Bombeo, estado Good; el cambio de P1 llega en 0,166 s. La escritura de Bombeo.Bomba es rechazada.',
    caps: ['F2_01.png', 'F2_04.png'] },
  { id: 'F3', t: 'F3 · LoRaWAN', foco: 'chirp',
    txt: 'Gateway en línea; join y uplinks con FCnt creciente; el objeto decodificado coincide con el monitor serie y llega al broker.',
    caps: ['F3_01_gateway_online.png', 'F3_02_chirpstack_events_fcnt3.png', 'F3_03_monitor_serie_fcnt3.png', 'F3_04_mosquitto_sub_fcnt3.png'] },
  { id: 'F4', t: 'F4 · Node-RED', foco: 'scada',
    txt: 'Un solo tablero «Planta» con EB-01 y TR-01, antigüedad de cada dato (la del tanque con ts_nodo) y aviso «sin datos».',
    caps: ['F4_01_supervision.png', 'F4_02.png', 'F6_00.png', 'F4_08_sin_datos_tanque.png'] },
  { id: 'F5', t: 'F5 · Odoo', foco: 'odoo',
    txt: 'Alarma forzada: una solicitud. Sostenida: no se duplica. Cerrada y repetida: una nueva. Cada creación se publica en planta/erp/solicitud.',
    caps: ['F5_04.png', 'F5_12_odoo_B101_una_abierta.png', 'F5_09_tanque_sol7.png', 'F5_11_mqtt_erp_solicitud.png'] },
  { id: 'F6', t: 'F6 · Cierre', foco: 'plc',
    txt: 'Corte del enlace PLC → SCADA: aviso «SIN DATOS» y bomba protegida por el PLC. Tablas PF.7 y PF.8 y pirámide CIM.',
    caps: ['F6_01.png', 'F6_02_reconexion_bomba_protegida.png', 'PF7_bomba_800.png', '../ReporteLatex/Img/piramide_pf.png'] },
  { id: 'Seg', t: 'Tráfico y seguridad', foco: 'conpot',
    txt: 'Modbus, OPC UA None y MQTT viajan en claro; con Basic256Sha256 OPC UA va cifrado. Conpot registra el ataque.',
    caps: ['G3_opcua_None.png', 'G5_opcua_Basic256.png', 'G4_mqtt1883.png', 'H2_01_ataque_y_log_conpot.png'] },
];

// ------------------------------------------------------------------ escena
const cont = document.getElementById('escena');
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
cont.appendChild(renderer.domElement);
const etiquetas = new CSS2DRenderer();
etiquetas.setSize(innerWidth, innerHeight);
Object.assign(etiquetas.domElement.style, { position: 'absolute', top: '0', pointerEvents: 'none' });
cont.appendChild(etiquetas.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0x0b1020, 60, 140);
const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 400);
const VISTA = { pos: new THREE.Vector3(0, 24, 40), target: new THREE.Vector3(0, 7.5, 0) };
camera.position.copy(VISTA.pos);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.copy(VISTA.target);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * 0.49;
controls.minDistance = 6; controls.maxDistance = 110;

scene.add(new THREE.HemisphereLight(0xbfd4ff, 0x10131f, 0.9));
const sol = new THREE.DirectionalLight(0xffffff, 1.1); sol.position.set(12, 30, 18); scene.add(sol);

const grid = new THREE.GridHelper(120, 60, 0x24335f, 0x172241);
grid.position.y = -0.4; scene.add(grid);

// estrellas
{
  const g = new THREE.BufferGeometry(), n = 700, v = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    const r = 90 + Math.random() * 60, a = Math.random() * Math.PI * 2, e = Math.random() * Math.PI * 0.45;
    v.set([r * Math.cos(a) * Math.cos(e), r * Math.sin(e) + 5, r * Math.sin(a) * Math.cos(e)], i * 3);
  }
  g.setAttribute('position', new THREE.BufferAttribute(v, 3));
  scene.add(new THREE.Points(g, new THREE.PointsMaterial({ color: 0x6f86c6, size: 0.35, fog: false })));
}

function div(cls, html) { const d = document.createElement('div'); d.className = cls; d.innerHTML = html; return d; }
const yNivel = n => n * H;

// franjas de la pirámide
for (const L of NIVELES) {
  const geo = new THREE.BoxGeometry(L.w, 0.35, L.d);
  const losa = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: L.color, transparent: true, opacity: 0.22,
    roughness: 0.6, metalness: 0.1, depthWrite: false }));
  losa.position.y = yNivel(L.n);
  scene.add(losa);
  const bordes = new THREE.LineSegments(new THREE.EdgesGeometry(geo), new THREE.LineBasicMaterial({ color: L.color }));
  bordes.position.copy(losa.position); scene.add(bordes);
  const et = new CSS2DObject(div('niv', `<b style="color:${L.css}">${L.nombre}</b><i>${L.esc}</i>`));
  et.position.set(-L.w / 2 - 0.6, yNivel(L.n) + 0.4, L.d / 2);
  et.center.set(1, 0.5);
  scene.add(et);
}

// glow reutilizable
const texGlow = (() => {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const g = c.getContext('2d'), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(0.3, 'rgba(255,255,255,.45)'); r.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = r; g.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
})();
function glow(color, s) {
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: texGlow, color, blending: THREE.AdditiveBlending,
    depthWrite: false, transparent: true }));
  sp.scale.set(s, s, 1); return sp;
}

// equipos
const pick = [];
const posEq = k => {
  const e = EQ[k];
  return new THREE.Vector3(e.pos[0], yNivel(e.nivel) + 0.85, e.pos[1]);
};
for (const [k, e] of Object.entries(EQ)) {
  const p = posEq(k);
  if (e.fantasma) {
    const caja = new THREE.Mesh(new THREE.BoxGeometry(7, 1.2, 3), new THREE.MeshBasicMaterial({ color: 0x90a4ae,
      transparent: true, opacity: 0.08, depthWrite: false }));
    caja.position.copy(p); scene.add(caja);
    const lin = new THREE.LineSegments(new THREE.EdgesGeometry(caja.geometry), new THREE.LineDashedMaterial({
      color: 0x90a4ae, dashSize: 0.4, gapSize: 0.3 }));
    lin.position.copy(p); lin.computeLineDistances(); scene.add(lin);
    const t = new CSS2DObject(div('niv', `<b style="color:#90a4ae;text-align:center">${e.nombre}</b><i>${e.sub}</i>`));
    t.position.copy(p); scene.add(t);
    continue;
  }
  const mat = new THREE.MeshStandardMaterial({ color: e.color, emissive: e.color, emissiveIntensity: 0.25,
    roughness: 0.35, metalness: 0.3 });
  const m = new THREE.Mesh(new THREE.BoxGeometry(2.8, 1.3, 1.9), mat);
  m.position.copy(p); m.userData.k = k; scene.add(m); pick.push(m);
  const halo = glow(e.color, 5); halo.position.copy(p); halo.material.opacity = 0.35; scene.add(halo);
  if (e.fuera) {   // poste hasta el suelo para el equipo transversal
    const poste = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, p.y + 0.4), new THREE.MeshBasicMaterial({ color: e.color }));
    poste.position.set(p.x, (p.y - 0.4) / 2, p.z); scene.add(poste);
  }
  const d = div('eq', `<b>${e.nombre}</b><i>${e.sub}</i><span></span>`);
  d.addEventListener('click', ev => { ev.stopPropagation(); seleccionar(k); });
  const et = new CSS2DObject(d); et.position.copy(p); scene.add(et);
  e.mesh = m; e.halo = halo; e.dom = d; e.flash = 0;
}

// enlaces
for (const l of ENL) {
  const a = posEq(l.de), b = posEq(l.a);
  const mid = a.clone().lerp(b, 0.5); mid.y += l.alto ?? 1.4 + a.distanceTo(b) * 0.06;
  l.curva = new THREE.QuadraticBezierCurve3(a, mid, b);
  const tubo = new THREE.Mesh(new THREE.TubeGeometry(l.curva, 48, 0.07, 8), new THREE.MeshBasicMaterial({
    color: P[l.p], transparent: true, opacity: l.discontinuo ? 0.28 : 0.45 }));
  scene.add(tubo); l.tubo = tubo;
  const et = new CSS2DObject(div('enl', l.txt));
  et.position.copy(l.curva.getPoint(0.5)); et.position.y += 0.35; scene.add(et);
  l.clave = `${l.de}>${l.a}`;
}
const enl = k => ENL.find(l => l.clave === k);

// gemelo digital: bomba y tanque en la franja N0, tendencias a los lados, tarjetas desde Odoo
const gem = new Gemelo(scene, {
  bomba: new THREE.Vector3(-17, yNivel(0) + 0.18, 3), tanque: new THREE.Vector3(17, yNivel(0) + 0.18, 3),
  odoo: posEq('odoo'),
  pantallaIzq: { pos: new THREE.Vector3(-25, 9, 0), rotY: 0.4 }, pantallaDer: { pos: new THREE.Vector3(25, 9, 0), rotY: -0.4 },
});

// leyenda
document.getElementById('leyenda').innerHTML = LEYENDA.map(([p, t]) =>
  `<div><s style="background:#${P[p].toString(16).padStart(6, '0')}"></s>${t}</div>`).join('');

// ------------------------------------------------------------------ paquetes
const paquetes = [];
const geoPq = new THREE.SphereGeometry(0.2, 12, 12);
const RUTAS = {
  cable: ['campo>plc', 'plc>opcua', 'opcua>scada'],
  cableAlarma: ['campo>plc', 'plc>opcua', 'opcua>scada', 'scada>mes'],
  radio: ['heltec>lopy', 'lopy>chirp', 'chirp>broker', 'broker>scada', 'scada>mes'],
  erp: ['mes>odoo'],
  eco: ['mes>broker'],
  ataque: ['atac>conpot'],
};
const DUR = { lora: 1.6, rpc: 1.3, int: 0.7 };
function lanzar(ruta, color) {
  const g = new THREE.Group();
  const l0 = enl(ruta[0]);
  const c = color ?? P[l0.p];
  g.add(new THREE.Mesh(geoPq, new THREE.MeshBasicMaterial({ color: c })));
  g.add(glow(c, 1.6));
  scene.add(g);
  paquetes.push({ g, ruta, i: 0, t: 0, fijo: color });
}
function moverPaquetes(dt) {
  for (let j = paquetes.length - 1; j >= 0; j--) {
    const q = paquetes[j], l = enl(q.ruta[q.i]);
    q.t += dt / (DUR[l.p] ?? 0.9);
    if (q.t >= 1) {
      const dest = EQ[l.a]; if (dest.mesh) dest.flash = 1;
      q.i++; q.t = 0;
      if (q.i >= q.ruta.length) { scene.remove(q.g); paquetes.splice(j, 1); continue; }
      if (!q.fijo) { const c = P[enl(q.ruta[q.i]).p]; q.g.children[0].material.color.setHex(c); q.g.children[1].material.color.setHex(c); }
    }
    q.g.position.copy(enl(q.ruta[q.i]).curva.getPoint(Math.min(q.t, 1)));
  }
}

// ------------------------------------------------------------------ estado (en vivo o demostración)
const modo = document.getElementById('modo');
let estado = null, vivo = false, ant = {}, ultimoAtaque = -1e9, ultimoNoDup = -1e9;
const demo = { t0: performance.now(), nsol: 0, ciclo: -1, ult: null, ts: null };
function estadoDemo() {
  const s = (performance.now() - demo.t0) / 1000, c = s % 60, n = Math.floor(s / 60);
  const alarma = c > 28 && c < 44;
  const cuentas = alarma ? 880 : Math.round(610 + 25 * Math.sin(s / 4));
  if (c > 39 && demo.ciclo !== n) { demo.ciclo = n; demo.nsol++; demo.ult = `#D${demo.nsol} · B-101`; demo.ts = new Date().toISOString(); }
  return {
    b: { ok: true, bar: Math.round(cuentas * 100 / 1023) / 10, cuentas, marcha: !alarma, alarma, estado: 'Good', edad: '1 s',
         r1: alarma ? Math.max(0, Math.ceil(10 - (c - 28))) : null },
    opc: { ok: true }, mqtt: { ok: true, txt: 'conectado' },
    t: { est: 'ok', nivel: (57 + 4 * Math.sin(s / 25)).toFixed(1), temp: (25 + Math.sin(s / 40)).toFixed(1), rssi: -31, snr: 13,
         fcnt: Math.floor(s / 9), edad: Math.round(s % 9) + ' s' },
    odoo: { cfg: true, ult: demo.ult ?? 'sin solicitudes', motivo: demo.ult ? 'R1 (demostración)' : '', ts: demo.ts },
  };
}
async function sondear() {
  try {
    const r = await fetch(URL_ESTADO, { cache: 'no-store', signal: AbortSignal.timeout(1500) });
    const j = await r.json();
    if (!j.b) throw new Error('sin datos');
    estado = j; vivo = true;
    modo.className = 'vivo'; modo.textContent = 'EN VIVO · Node-RED /pf/estado';
  } catch {
    estado = estadoDemo(); vivo = false;
    modo.className = 'demo'; modo.textContent = 'DEMOSTRACIÓN · valores simulados (Node-RED no responde)';
  }
  aplicarEstado(estado);
}
function poner(k, clase, txt) {
  const e = EQ[k]; e.dom.className = 'eq ' + clase; e.dom.querySelector('span').textContent = txt;
  const col = clase === 'bad' ? 0xef5350 : clase === 'warn' ? 0xffa726 : e.color;
  e.mesh.material.color.setHex(col); e.mesh.material.emissive.setHex(col); e.halo.material.color.setHex(col);
}
function aplicarEstado(s) {
  const b = s.b, t = s.t, cab = b.ok ? 'ok' : 'bad';
  poner('campo', cab, `${b.bar} bar · ${b.cuentas} cuentas`);
  poner('plc', b.alarma ? 'bad' : cab, b.alarma ? (b.r1 > 0 ? `ALARMA · R1 en ${b.r1} s` : 'ALARMA · R1 cumplida')
                                              : (b.marcha ? 'bomba EN MARCHA' : 'bomba parada'));
  poner('opcua', s.opc.ok ? 'ok' : 'bad', `${b.estado} · ${b.edad}`);
  poner('heltec', t.est, `${t.nivel} % · ${t.temp} °C${t.aN ? ' · ⚠ nivel' : ''}${t.aT ? ' · ⚠ temp.' : ''}`);
  poner('lopy', t.est, `RSSI ${t.rssi} dBm · SNR ${t.snr} dB`);
  poner('chirp', t.est, `FCnt ${t.fcnt} · hace ${t.edad}`);
  poner('broker', s.mqtt.ok ? 'ok' : 'bad', s.mqtt.txt || '');
  poner('scada', b.ok && t.est !== 'bad' ? 'ok' : 'warn', b.ok ? (t.est === 'bad' ? 'tanque SIN DATOS' : 'tablero /ui') : 'bomba SIN DATOS');
  // antirrepetición: último evento de Gestión (creada / no se duplica / error)
  const ev = s.odoo.ev;
  if (ev && ev.ts !== ant.evTs && ant.evTs !== undefined) {
    if (ev.k === 'n') {
      const m = /^(\S+): ya hay (\d+)/.exec(ev.txt) || [];
      lanzar(RUTAS.erp, 0xffb300);
      setTimeout(() => gem.tarjeta('No se duplica', ` ya tiene ${m[2] || 1} abierta`, 'nodup'), 1300);
      gem.evento(`<b>Odoo: no se duplica</b> · ${m[1] || ''} ya tiene ${m[2] || 1} solicitud abierta (search_count > 0)`, 'nodup');
      ultimoNoDup = performance.now();
    } else if (ev.k === 'e') gem.evento(`<b>Gestión: ${ev.txt}</b>`, 'mal');
  }
  const noDup = performance.now() - ultimoNoDup < 8000;
  poner('mes', b.alarma || noDup ? 'warn' : 'ok', noDup ? 'antirrepetición: no se duplica'
        : b.alarma && b.r1 > 0 ? `R1: ${b.r1} s para la solicitud` : 'R1 · R2');
  poner('odoo', s.odoo.cfg ? 'ok' : 'bad', s.odoo.ult);
  // seguridad: tráfico registrado por el honeypot (vigia_conpot.py -> Node-RED -> /pf/estado)
  const seg = s.seg || { n: 0 };
  if (ant.segN !== undefined && seg.n > ant.segN && seg.ultimo) {
    const k = seg.n - ant.segN, u = seg.ultimo;
    for (let i = 0; i < Math.min(k, 5); i++) setTimeout(() => lanzar(RUTAS.ataque), i * 300);
    gem.evento(`<b>Conpot: ${k} petición(es) ${u.proto} de ${u.ip}</b> (FC${u.fc}, unidad ${u.unidad}) registradas por el honeypot`, 'mal');
    ultimoAtaque = performance.now();
  }
  const atacando = performance.now() - ultimoAtaque < 15000;
  poner('conpot', atacando ? 'bad' : 'ok', seg.n ? `⚠ ${seg.n} peticiones registradas` : '172.28.0.90 · sin tráfico');
  poner('atac', atacando ? 'bad' : 'warn', atacando ? `ATACANDO · FC${seg.ultimo?.fc}` : '172.28.0.2');
  // eventos -> paquetes
  if (b.ok) lanzar(b.alarma !== ant.alarma && ant.alarma !== undefined ? RUTAS.cableAlarma : RUTAS.cable,
                   b.alarma ? 0xff5252 : undefined);
  if (t.fcnt !== ant.fcnt && t.fcnt !== '—' && ant.fcnt !== undefined) lanzar(RUTAS.radio, t.aN || t.aT ? 0xff5252 : undefined);
  if (s.odoo.ult !== ant.ult && ant.ult !== undefined && s.odoo.ult !== 'sin solicitudes') {
    lanzar(RUTAS.erp); setTimeout(() => lanzar(RUTAS.eco), 1300);
  }
  gem.actualizar(s, ant, ant.alarma === undefined);
  ant = { alarma: b.alarma, fcnt: t.fcnt, ult: s.odoo.ult, ok: b.ok, est: t.est, segN: seg.n, evTs: ev ? ev.ts : null };
}
sondear(); setInterval(sondear, 1000);
// abrir directamente en un paso: presentacion/#F3
addEventListener('load', () => {
  const i = RECORRIDO.findIndex(r => '#' + r.id === location.hash);
  if (i >= 0) setTimeout(() => irPaso(i), 300);
});

// ------------------------------------------------------------------ cámara
let vuelo = null;
function volar(pos, target, ms = 1500) {
  vuelo = { p0: camera.position.clone(), t0: controls.target.clone(), p1: pos.clone(), t1: target.clone(), ini: performance.now(), ms };
}
const ease = x => x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;

// ------------------------------------------------------------------ capturas en 3D
const capas3d = new THREE.Group(); scene.add(capas3d);
const cargador = new THREE.TextureLoader();
const ruta = f => f.startsWith('../') ? f : EV + f;
const pie = f => f.split('/').pop().replace(/\.(png|jpe?g)$/i, '').replace(/_/g, ' ');
function mostrarCapturas3D(caps, centro, camFinal) {
  capas3d.clear();
  const dir = centro.clone().sub(camFinal).setY(0).normalize();
  const der = new THREE.Vector3().crossVectors(dir, new THREE.Vector3(0, 1, 0)).normalize();
  const n = Math.min(caps.length, 4), esc = Math.max(1, centro.distanceTo(camFinal) / 24), paso = 5.4 * esc;
  caps.slice(0, n).forEach((f, i) => {
    cargador.load(ruta(f), tex => {
      tex.colorSpace = THREE.SRGBColorSpace;
      const asp = tex.image.width / tex.image.height, alto = Math.min(3.4, 4.8 / asp) * esc;
      const pl = new THREE.Mesh(new THREE.PlaneGeometry(alto * asp, alto), new THREE.MeshBasicMaterial({ map: tex,
        side: THREE.DoubleSide, transparent: true, opacity: 0 }));
      const marco = new THREE.Mesh(new THREE.PlaneGeometry(alto * asp + 0.16, alto + 0.16),
        new THREE.MeshBasicMaterial({ color: 0x3f6ad8, side: THREE.DoubleSide, transparent: true, opacity: 0 }));
      marco.position.z = -0.02;
      const g = new THREE.Group(); g.add(marco, pl);
      const off = (i - (n - 1) / 2) * paso;
      g.position.copy(centro).addScaledVector(der, off).add(new THREE.Vector3(0, (4.2 + Math.abs(off) * 0.08) * Math.min(esc, 1.2), 0));
      g.userData = { f, caps, nace: performance.now() + i * 120, base: g.position.y };
      pl.userData.cap = { f, caps };
      capas3d.add(g);
    });
  });
}

// ------------------------------------------------------------------ panel, visor y recorrido
const $ = id => document.getElementById(id);
const panel = $('panel');
function llenarPanel({ chip, chipColor, titulo, sub, ficha = {}, desc, datos = [], caps = [] }) {
  $('p-nivel').textContent = chip; $('p-nivel').style.background = chipColor;
  $('p-titulo').textContent = titulo; $('p-sub').textContent = sub || '';
  $('p-ficha').innerHTML = Object.entries(ficha).map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('');
  $('p-desc').textContent = desc || '';
  $('p-datos').innerHTML = datos.map(d => `<li>${d}</li>`).join('');
  $('p-caps').innerHTML = caps.map(f => `<figure data-f="${f}"><img src="${ruta(f)}" loading="lazy" alt=""><figcaption>${pie(f)}</figcaption></figure>`).join('');
  $('p-caps').querySelectorAll('figure').forEach(fg => fg.onclick = () => abrirVisor(fg.dataset.f, caps));
  panel.classList.remove('oculto');
}
// encuadre de un equipo: el panel ocupa la derecha, así que el equipo queda a la izquierda del centro
function encuadre(k) {
  const e = EQ[k], p = posEq(k);
  const tgt = p.clone().add(new THREE.Vector3(4.5, 3, 0));
  return { cam: tgt.clone().add(new THREE.Vector3(e.pos[0] * 0.15, 7, 22)), tgt };
}
function seleccionar(k) {
  const e = EQ[k]; if (!e || e.fantasma) return;
  const L = NIVELES[e.nivel], p = posEq(k);
  const { cam, tgt } = encuadre(k);
  volar(cam, tgt);
  mostrarCapturas3D(e.caps, p, cam);
  llenarPanel({ chip: L.nombre + (e.fuera ? ' · transversal' : ''), chipColor: L.css, titulo: e.nombre, sub: e.sub,
                ficha: e.ficha, desc: e.desc, datos: e.datos, caps: e.caps });
}
let paso = -1, auto = null;
function irPaso(i) {
  paso = (i + RECORRIDO.length) % RECORRIDO.length;
  const r = RECORRIDO[paso];
  document.querySelectorAll('#recorrido button[data-i]').forEach(b => b.classList.toggle('activo', +b.dataset.i === paso));
  if (r.foco) {
    const e = EQ[r.foco], p = posEq(r.foco);
    const { cam, tgt } = encuadre(r.foco);
    volar(cam, tgt); mostrarCapturas3D(r.caps, p, cam);
    llenarPanel({ chip: r.id === 'Vista' ? 'Pirámide' : 'Hoja de verificación', chipColor: '#3f6ad8', titulo: r.t,
                  sub: `foco: ${e.nombre}`, desc: r.txt, datos: e.datos, caps: r.caps });
  } else if (r.vista) {
    // vista del proceso en vivo: sin panel, para que se vean la bomba y el tanque enteros
    volar(new THREE.Vector3(...r.vista.pos), new THREE.Vector3(...r.vista.target));
    capas3d.clear(); panel.classList.add('oculto');
  } else {
    volar(VISTA.pos, VISTA.target);
    mostrarCapturas3D(r.caps, new THREE.Vector3(-3, yNivel(4) - 1, 6), VISTA.pos);
    llenarPanel({ chip: r.id === 'Vista' ? 'Pirámide' : 'Hoja de verificación', chipColor: '#3f6ad8', titulo: r.t,
                  desc: r.txt, caps: r.caps });
  }
}
const nav = $('recorrido');
nav.innerHTML = RECORRIDO.map((r, i) => `<button data-i="${i}" title="${r.t}">${r.id}</button>`).join('') +
  '<button class="auto" title="Recorrido automático (12 s por paso)">▶ Auto</button>';
nav.querySelectorAll('button[data-i]').forEach(b => b.onclick = () => { pararAuto(); irPaso(+b.dataset.i); });
const btnAuto = nav.querySelector('.auto');
function pararAuto() { clearInterval(auto); auto = null; btnAuto.classList.remove('activo'); btnAuto.textContent = '▶ Auto'; }
btnAuto.onclick = () => {
  if (auto) return pararAuto();
  btnAuto.classList.add('activo'); btnAuto.textContent = '■ Parar';
  irPaso(paso + 1); auto = setInterval(() => irPaso(paso + 1), 12000);
};
function cerrarTodo() {
  panel.classList.add('oculto'); capas3d.clear(); pararAuto(); paso = -1;
  document.querySelectorAll('#recorrido button[data-i]').forEach(b => b.classList.remove('activo'));
  volar(VISTA.pos, VISTA.target);
}
$('cerrar').onclick = cerrarTodo;

const visor = $('visor'); let visorLista = [], visorI = 0;
function abrirVisor(f, lista) {
  visorLista = lista; visorI = Math.max(0, lista.indexOf(f));
  $('v-img').src = ruta(visorLista[visorI]); $('v-pie').textContent = pie(visorLista[visorI]);
  visor.classList.remove('oculto');
}
function moverVisor(d) { if (!visorLista.length) return; abrirVisor(visorLista[(visorI + d + visorLista.length) % visorLista.length], visorLista); }
visor.onclick = () => visor.classList.add('oculto');

addEventListener('keydown', ev => {
  const abierto = !visor.classList.contains('oculto');
  if (ev.key === 'Escape') { if (abierto) visor.classList.add('oculto'); else cerrarTodo(); }
  else if (ev.key === 'ArrowRight') { if (abierto) moverVisor(1); else { pararAuto(); irPaso(paso + 1); } }
  else if (ev.key === 'ArrowLeft') { if (abierto) moverVisor(-1); else { pararAuto(); irPaso(paso - 1); } }
  else if (/^[0-6]$/.test(ev.key)) { pararAuto(); irPaso(RECORRIDO.findIndex(r => r.id === 'F' + ev.key)); }
});

// clic en la escena: equipos y capturas flotantes
const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
let abajo = null;
renderer.domElement.addEventListener('pointerdown', ev => abajo = [ev.clientX, ev.clientY]);
renderer.domElement.addEventListener('pointerup', ev => {
  if (!abajo || Math.hypot(ev.clientX - abajo[0], ev.clientY - abajo[1]) > 5) return;   // fue un arrastre
  ptr.set(ev.clientX / innerWidth * 2 - 1, -(ev.clientY / innerHeight) * 2 + 1);
  ray.setFromCamera(ptr, camera);
  const capHit = ray.intersectObjects(capas3d.children, true).find(h => h.object.userData.cap);
  if (capHit) return abrirVisor(capHit.object.userData.cap.f, capHit.object.userData.cap.caps);
  const hit = ray.intersectObjects(pick)[0];
  if (hit) { pararAuto(); seleccionar(hit.object.userData.k); }
});

addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight); etiquetas.setSize(innerWidth, innerHeight);
});

// ------------------------------------------------------------------ bucle
const reloj = new THREE.Clock();
renderer.setAnimationLoop(() => {
  const dt = Math.min(reloj.getDelta(), 0.1), t = reloj.elapsedTime, ahora = performance.now();
  if (vuelo) {
    const x = Math.min(1, (ahora - vuelo.ini) / vuelo.ms), k = ease(x);
    camera.position.lerpVectors(vuelo.p0, vuelo.p1, k); controls.target.lerpVectors(vuelo.t0, vuelo.t1, k);
    if (x >= 1) vuelo = null;
  }
  moverPaquetes(dt);
  gem.animar(dt, t);
  for (const e of Object.values(EQ)) {
    if (!e.mesh) continue;
    e.flash = Math.max(0, e.flash - dt * 1.8);
    const alarma = e.dom.classList.contains('bad');
    e.mesh.material.emissiveIntensity = 0.22 + e.flash * 0.9 + (alarma ? 0.35 * (1 + Math.sin(t * 8)) : 0);
    const s = 1 + e.flash * 0.12; e.mesh.scale.set(s, s, s);
    e.halo.material.opacity = 0.25 + e.flash * 0.6 + (alarma ? 0.25 * (1 + Math.sin(t * 8)) : 0);
  }
  // líneas de radio: parpadeo suave (trama esporádica); cableado fijo
  for (const l of ENL) if (l.discontinuo) l.tubo.material.opacity = 0.18 + 0.12 * (1 + Math.sin(t * 2));
  for (const g of capas3d.children) {
    const u = g.userData, a = Math.min(1, Math.max(0, (ahora - u.nace) / 600));
    g.children.forEach((m, i) => m.material.opacity = a * (i === 0 ? 0.9 : 1));
    g.position.y = u.base + Math.sin(t * 1.2 + u.base) * 0.08 + (1 - a) * -1.5;
    g.quaternion.copy(camera.quaternion);
  }
  // de lejos solo nombre y valor; al acercarse, subtítulos y etiquetas de los enlaces
  etiquetas.domElement.classList.toggle('lejos', camera.position.distanceTo(controls.target) > 30);
  controls.update();
  renderer.render(scene, camera);
  etiquetas.render(scene, camera);
});
