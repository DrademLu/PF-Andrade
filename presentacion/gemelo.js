// Gemelo digital en tiempo real: bomba EB-01 con manómetro, tanque TR-01 con nivel y termómetro, tendencias,
// tarjetas de solicitud de Odoo y registro de eventos. Todo se mueve con el estado de GET /pf/estado.
import * as THREE from 'three';
import { CSS2DObject } from './vendor/CSS2DRenderer.js';

const DISPARO = 8.0, REARME = 7.0;          // bar (818 y 716 cuentas)
const N_MIN = 20, N_MAX = 90, T_MIN = 5, T_MAX = 30;

function lienzo(w, h) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
  return { c, g: c.getContext('2d'), tex };
}
const hora = d => d.toLocaleTimeString('es-EC', { hour12: false });

export class Gemelo {
  constructor(scene, { bomba, tanque, odoo, pantallaIzq, pantallaDer }) {
    this.scene = scene;
    this.barVis = 0; this.barObj = 0; this.rpm = 0; this.marcha = false; this.alarma = false;
    this.nivVis = 50; this.nivObj = 50; this.tmpVis = 20; this.tmpObj = 20; this.onda = 0; this.aN = false; this.aT = false;
    this.histP = []; this.histT = [];
    this.tarjetas = []; this.odooPos = odoo;
    this.crearBomba(bomba);
    this.crearTanque(tanque);
    this.pIzq = this.crearPantalla(pantallaIzq, 'Presión EB-01 · en vivo (1 s)');
    this.pDer = this.crearPantalla(pantallaDer, 'Tanque TR-01 · un punto por uplink');
    this.listaEv = document.getElementById('eventos-lista');
  }

  // ------------------------------------------------------------ bomba + manómetro
  crearBomba(p) {
    const g = new THREE.Group(); g.position.copy(p); g.scale.setScalar(1.35); this.scene.add(g);
    const metal = new THREE.MeshStandardMaterial({ color: 0x78909c, metalness: 0.7, roughness: 0.35 });
    this.matCuerpo = new THREE.MeshStandardMaterial({ color: 0x546e7a, metalness: 0.5, roughness: 0.4, emissive: 0x000000 });
    const base = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.25, 1.6), metal); base.position.y = 0.12; g.add(base);
    const cuerpo = new THREE.Mesh(new THREE.CylinderGeometry(0.75, 0.75, 1.8, 32), this.matCuerpo);
    cuerpo.rotation.z = Math.PI / 2; cuerpo.position.set(-0.3, 1.0, 0); g.add(cuerpo);
    const voluta = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.95, 0.5, 32), metal);
    voluta.rotation.z = Math.PI / 2; voluta.position.set(0.85, 1.0, 0); g.add(voluta);
    // impulsor visible en la cara frontal
    this.impulsor = new THREE.Group(); this.impulsor.position.set(1.12, 1.0, 0); g.add(this.impulsor);
    const matAspa = new THREE.MeshStandardMaterial({ color: 0xffca28, metalness: 0.4, roughness: 0.3, emissive: 0x332200 });
    for (let i = 0; i < 5; i++) {
      const a = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.7, 0.16), matAspa);
      const piv = new THREE.Group(); piv.rotation.x = i * Math.PI * 2 / 5; a.position.y = 0.36; piv.add(a); this.impulsor.add(piv);
    }
    this.impulsor.add(new THREE.Mesh(new THREE.SphereGeometry(0.14, 16, 16), matAspa));
    // tubería de impulsión que sube al manómetro
    const tubo = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 1.6, 16), metal); tubo.position.set(0.85, 2.1, 0); g.add(tubo);
    this.matTubo = new THREE.MeshStandardMaterial({ color: 0x29b6f6, emissive: 0x0d47a1, emissiveIntensity: 0.4, transparent: true, opacity: 0.85 });
    const flujo = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 1.62, 12), this.matTubo); flujo.position.copy(tubo.position); g.add(flujo);
    // manómetro
    this.mano = lienzo(256, 256);
    const dial = new THREE.Mesh(new THREE.CircleGeometry(0.95, 48), new THREE.MeshBasicMaterial({ map: this.mano.tex }));
    dial.position.set(0.85, 3.25, 0.12); g.add(dial);
    const aro = new THREE.Mesh(new THREE.TorusGeometry(0.97, 0.07, 12, 48), metal); aro.position.copy(dial.position); g.add(aro);
    const caja = new THREE.Mesh(new THREE.CylinderGeometry(0.97, 0.97, 0.2, 48), metal);
    caja.rotation.x = Math.PI / 2; caja.position.set(0.85, 3.25, 0.0); g.add(caja);
    this.etBomba = new CSS2DObject(Object.assign(document.createElement('div'), { className: 'gem' }));
    this.etBomba.position.set(-0.3, 2.0, 0.9); g.add(this.etBomba);
    this.dibujarManometro(0);
  }
  dibujarManometro(bar) {
    const { g, c, tex } = this.mano, cx = 128, cy = 132, r = 104;
    const ang = v => (135 + v / 10 * 270) * Math.PI / 180;
    g.clearRect(0, 0, c.width, c.height);
    g.fillStyle = '#f5f7fa'; g.beginPath(); g.arc(cx, cy - 4, 124, 0, Math.PI * 2); g.fill();
    const zona = (a, b, col) => { g.strokeStyle = col; g.lineWidth = 14; g.beginPath(); g.arc(cx, cy, r - 8, ang(a), ang(b)); g.stroke(); };
    zona(0, REARME, '#66bb6a'); zona(REARME, DISPARO, '#ffb300'); zona(DISPARO, 10, '#e53935');
    g.fillStyle = '#263238'; g.font = 'bold 18px Segoe UI, Arial'; g.textAlign = 'center'; g.textBaseline = 'middle';
    for (let v = 0; v <= 10; v++) {
      const a = ang(v), x1 = cx + Math.cos(a) * (r - 20), y1 = cy + Math.sin(a) * (r - 20);
      g.strokeStyle = '#263238'; g.lineWidth = v % 2 ? 2 : 4;
      g.beginPath(); g.moveTo(x1, y1); g.lineTo(cx + Math.cos(a) * (r - 32), cy + Math.sin(a) * (r - 32)); g.stroke();
      if (v % 2 === 0) g.fillText(v, cx + Math.cos(a) * (r - 48), cy + Math.sin(a) * (r - 48));
    }
    g.font = '13px Segoe UI, Arial'; g.fillStyle = '#607d8b'; g.fillText('bar', cx, cy + 34);
    g.font = 'bold 26px Segoe UI, Arial'; g.fillStyle = bar > DISPARO ? '#c62828' : '#263238';
    g.fillText(bar.toFixed(1), cx, cy + 62);
    const a = ang(Math.max(0, Math.min(10, bar)));
    g.strokeStyle = '#c62828'; g.lineWidth = 5; g.lineCap = 'round';
    g.beginPath(); g.moveTo(cx - Math.cos(a) * 14, cy - Math.sin(a) * 14); g.lineTo(cx + Math.cos(a) * (r - 22), cy + Math.sin(a) * (r - 22)); g.stroke();
    g.fillStyle = '#37474f'; g.beginPath(); g.arc(cx, cy, 10, 0, Math.PI * 2); g.fill();
    tex.needsUpdate = true;
  }

  // ------------------------------------------------------------ tanque + termómetro
  crearTanque(p) {
    const g = new THREE.Group(); g.position.copy(p); g.scale.setScalar(1.15); this.scene.add(g);
    this.H = 3.0; const R = 1.3;
    const metal = new THREE.MeshStandardMaterial({ color: 0x90a4ae, metalness: 0.7, roughness: 0.3 });
    const vidrio = new THREE.Mesh(new THREE.CylinderGeometry(R, R, this.H, 40, 1, true), new THREE.MeshStandardMaterial({
      color: 0xb3e5fc, transparent: true, opacity: 0.16, side: THREE.DoubleSide, depthWrite: false, roughness: 0.1 }));
    vidrio.position.y = this.H / 2 + 0.15; g.add(vidrio);
    for (const y of [0.15, this.H + 0.15]) {
      const aro = new THREE.Mesh(new THREE.TorusGeometry(R, 0.06, 10, 40), metal); aro.rotation.x = Math.PI / 2; aro.position.y = y; g.add(aro);
    }
    const fondo = new THREE.Mesh(new THREE.CylinderGeometry(R, R, 0.15, 40), metal); fondo.position.y = 0.075; g.add(fondo);
    this.matAgua = new THREE.MeshStandardMaterial({ color: 0x1e88e5, emissive: 0x0d47a1, emissiveIntensity: 0.35,
      transparent: true, opacity: 0.78, roughness: 0.15 });
    this.agua = new THREE.Mesh(new THREE.CylinderGeometry(R - 0.07, R - 0.07, 1, 40), this.matAgua); g.add(this.agua);
    this.superficie = new THREE.Mesh(new THREE.CircleGeometry(R - 0.07, 40), new THREE.MeshBasicMaterial({
      color: 0x90caf9, transparent: true, opacity: 0.6, side: THREE.DoubleSide }));
    this.superficie.rotation.x = -Math.PI / 2; g.add(this.superficie);
    // marcas de alarma de nivel (20 % y 90 %)
    for (const [n, col] of [[N_MIN, 0xffb300], [N_MAX, 0xe53935]]) {
      const m = new THREE.Mesh(new THREE.TorusGeometry(R + 0.03, 0.035, 8, 40), new THREE.MeshBasicMaterial({ color: col }));
      m.rotation.x = Math.PI / 2; m.position.y = 0.15 + this.H * n / 100; g.add(m);
    }
    // termómetro
    const tg = new THREE.Group(); tg.position.set(R + 0.6, 0.15, 0.4); g.add(tg);
    const tuboT = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 2.6, 16), new THREE.MeshStandardMaterial({
      color: 0xffffff, transparent: true, opacity: 0.25, depthWrite: false }));
    tuboT.position.y = 1.4; tg.add(tuboT);
    this.matTerm = new THREE.MeshStandardMaterial({ color: 0xef5350, emissive: 0xb71c1c, emissiveIntensity: 0.5 });
    const bulbo = new THREE.Mesh(new THREE.SphereGeometry(0.24, 16, 16), this.matTerm); bulbo.position.y = 0.1; tg.add(bulbo);
    this.term = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 1, 12), this.matTerm); tg.add(this.term);
    this.etTanque = new CSS2DObject(Object.assign(document.createElement('div'), { className: 'gem' }));
    this.etTanque.position.set(0, this.H + 0.9, 0.6); g.add(this.etTanque);
    this.colocarAgua(this.nivVis, this.tmpVis);
  }
  colocarAgua(niv, tmp) {
    const h = Math.max(0.02, this.H * niv / 100);
    this.agua.scale.y = h; this.agua.position.y = 0.15 + h / 2;
    this.superficie.position.y = 0.15 + h + 0.005;
    const ht = 2.4 * Math.max(0.02, Math.min(1, tmp / 40));
    this.term.scale.y = ht; this.term.position.y = 0.2 + ht / 2;
  }

  // ------------------------------------------------------------ pantallas de tendencia
  crearPantalla({ pos, rotY = 0 }, titulo) {
    const l = lienzo(640, 300);
    const m = new THREE.Mesh(new THREE.PlaneGeometry(8.4, 3.94), new THREE.MeshBasicMaterial({ map: l.tex, transparent: true, side: THREE.DoubleSide }));
    m.position.copy(pos); m.rotation.y = rotY; this.scene.add(m);
    return { ...l, titulo };
  }
  marco(p, ymin, ymax) {
    const { g, c, titulo } = p, X0 = 54, X1 = c.width - 16, Y0 = 52, Y1 = c.height - 34;
    g.clearRect(0, 0, c.width, c.height);
    g.fillStyle = 'rgba(10,16,34,0.88)'; g.strokeStyle = 'rgba(120,150,220,0.6)'; g.lineWidth = 3;
    g.beginPath(); g.roundRect(2, 2, c.width - 4, c.height - 4, 18); g.fill(); g.stroke();
    g.fillStyle = '#e8ecf4'; g.font = 'bold 22px Segoe UI, Arial'; g.textAlign = 'left'; g.fillText(titulo, 18, 34);
    g.strokeStyle = 'rgba(255,255,255,0.08)'; g.lineWidth = 1; g.font = '14px Segoe UI, Arial'; g.fillStyle = '#8ea0c4';
    for (let i = 0; i <= 4; i++) {
      const v = ymin + (ymax - ymin) * i / 4, y = Y1 - (Y1 - Y0) * i / 4;
      g.beginPath(); g.moveTo(X0, y); g.lineTo(X1, y); g.stroke(); g.textAlign = 'right'; g.fillText(v.toFixed(0), X0 - 8, y + 5);
    }
    const Y = v => Y1 - (Y1 - Y0) * (v - ymin) / (ymax - ymin);
    return { g, X0, X1, Y0, Y1, Y };
  }
  dibujarPresion() {
    const f = this.marco(this.pIzq, 0, 10), { g, X0, X1, Y } = f, N = 120;
    const linea = (v, col, txt) => { g.strokeStyle = col; g.setLineDash([8, 6]); g.lineWidth = 2; g.beginPath(); g.moveTo(X0, Y(v)); g.lineTo(X1, Y(v)); g.stroke();
      g.setLineDash([]); g.fillStyle = col; g.textAlign = 'right'; g.font = '13px Segoe UI'; g.fillText(txt, X1 - 4, Y(v) - 6); };
    linea(DISPARO, '#ef5350', 'disparo 8,0'); linea(REARME, '#ffb300', 'rearme 7,0');
    const h = this.histP, x = i => X0 + (X1 - X0) * (N - h.length + i) / (N - 1);
    g.lineWidth = 4; g.strokeStyle = '#42a5f5'; g.beginPath();
    let pend = false;
    h.forEach((v, i) => { if (v === null) { pend = false; return; } if (!pend) { g.moveTo(x(i), Y(v)); pend = true; } else g.lineTo(x(i), Y(v)); });
    g.stroke();
    // huecos = sin datos (corte del enlace)
    g.fillStyle = 'rgba(239,83,80,0.18)';
    h.forEach((v, i) => { if (v === null) g.fillRect(x(i) - 2, f.Y0, (X1 - X0) / (N - 1) + 1, f.Y1 - f.Y0); });
    const ult = [...h].reverse().find(v => v !== null);
    g.font = 'bold 22px Segoe UI'; g.textAlign = 'right'; g.fillStyle = ult > DISPARO ? '#ff8a80' : '#e8ecf4';
    g.fillText(ult !== undefined ? ult.toFixed(1) + ' bar' : '—', this.pIzq.c.width - 18, 34);
    g.font = '13px Segoe UI'; g.fillStyle = '#8ea0c4'; g.textAlign = 'left'; g.fillText('últimos 2 min', X0, this.pIzq.c.height - 10);
    this.pIzq.tex.needsUpdate = true;
  }
  dibujarTanque() {
    const f = this.marco(this.pDer, 0, 100), { g, X0, X1, Y } = f, h = this.histT, N = 30;
    g.fillStyle = 'rgba(102,187,106,0.10)'; g.fillRect(X0, Y(N_MAX), X1 - X0, Y(N_MIN) - Y(N_MAX));
    const x = i => X0 + (X1 - X0) * (N - h.length + i) / (N - 1);
    for (const [k, col] of [['niv', '#42a5f5'], ['tmp', '#ffa726']]) {
      g.strokeStyle = col; g.lineWidth = 3; g.beginPath();
      h.forEach((p, i) => i ? g.lineTo(x(i), Y(p[k])) : g.moveTo(x(i), Y(p[k]))); g.stroke();
      h.forEach((p, i) => { g.fillStyle = (k === 'niv' ? p.aN : p.aT) ? '#ef5350' : col; g.beginPath(); g.arc(x(i), Y(p[k]), 5, 0, Math.PI * 2); g.fill(); });
    }
    const u = h[h.length - 1];
    g.font = 'bold 20px Segoe UI'; g.textAlign = 'right';
    g.fillStyle = '#42a5f5'; g.fillText(u ? u.niv.toFixed(1) + ' %' : '—', this.pDer.c.width - 120, 34);
    g.fillStyle = '#ffa726'; g.fillText(u ? u.tmp.toFixed(1) + ' °C' : '', this.pDer.c.width - 18, 34);
    g.font = '13px Segoe UI'; g.fillStyle = '#8ea0c4'; g.textAlign = 'left';
    g.fillText(u ? `FCnt ${u.fcnt} · banda verde: nivel normal [20, 90] %` : 'esperando uplinks…', X0, this.pDer.c.height - 10);
    this.pDer.tex.needsUpdate = true;
  }

  // ------------------------------------------------------------ tarjetas de Odoo
  tarjeta(txt, sub, tipo = 'creada') {
    const l = lienzo(420, 130), g = l.g, nd = tipo === 'nodup';
    g.fillStyle = nd ? '#fff3e0' : '#fff'; g.beginPath(); g.roundRect(4, 4, 412, 122, 14); g.fill();
    g.fillStyle = nd ? '#fb8c00' : '#714b67'; g.beginPath(); g.roundRect(4, 4, 14, 122, [14, 0, 0, 14]); g.fill();
    g.fillStyle = nd ? '#e65100' : '#263238'; g.font = 'bold 34px Segoe UI'; g.fillText((nd ? '↺ ' : '') + txt, 32, 54);
    g.fillStyle = '#607d8b'; g.font = '20px Segoe UI'; g.fillText(sub.slice(0, 34), 32, 96);
    const m = new THREE.Sprite(new THREE.SpriteMaterial({ map: l.tex, transparent: true, depthWrite: false }));
    m.scale.set(4.2, 1.3, 1); m.position.copy(this.odooPos); this.scene.add(m);
    this.tarjetas.push({ m, t: 0 });
  }

  // ------------------------------------------------------------ eventos
  evento(txt, tipo = '') {
    if (!this.listaEv) return;
    const li = document.createElement('li'); li.className = tipo;
    li.innerHTML = `<time>${hora(new Date())}</time>${txt}`;
    this.listaEv.prepend(li);
    while (this.listaEv.children.length > 7) this.listaEv.lastChild.remove();
  }

  // ------------------------------------------------------------ estado -> gemelo
  actualizar(s, ant, primera) {
    const b = s.b, t = s.t;
    this.histP.push(b.ok && typeof b.bar === 'number' ? b.bar : null);
    if (this.histP.length > 120) this.histP.shift();
    if (typeof b.bar === 'number') this.barObj = b.bar;
    this.marcha = !!b.marcha; this.alarma = !!b.alarma; this.cableOk = !!b.ok;
    const nuevoUp = t.fcnt !== ant.fcnt && t.fcnt !== '—';
    if (t.nivel !== '—') { this.nivObj = +t.nivel; this.tmpObj = +t.temp; this.aN = !!t.aN; this.aT = !!t.aT; }
    if (nuevoUp && t.nivel !== '—') {
      const ultimo = this.histT[this.histT.length - 1];
      if (!ultimo || ultimo.fcnt !== t.fcnt) {
        this.histT.push({ niv: +t.nivel, tmp: +t.temp, aN: !!t.aN, aT: !!t.aT, fcnt: t.fcnt });
        if (this.histT.length > 30) this.histT.shift();
      }
      if (!primera) {
        this.onda = 1;
        this.evento(`Uplink FCnt ${t.fcnt}: ${t.nivel} % · ${t.temp} °C · RSSI ${t.rssi} dBm` +
                    (t.aN || t.aT ? ' · <b>alarma</b>' : ''), t.aN || t.aT ? 'mal' : 'radio');
      }
    }
    if (!primera) {
      if (b.alarma && !ant.alarma) this.evento(`<b>Bomba: disparo por sobrepresión</b> (${b.cuentas} cuentas, ${b.bar} bar)`, 'mal');
      if (!b.alarma && ant.alarma) this.evento('Bomba rearmada', 'bien');
      if (!b.ok && ant.ok) this.evento('<b>Enlace PLC → SCADA perdido</b>: SIN DATOS', 'mal');
      if (b.ok && ant.ok === false) this.evento('Enlace PLC → SCADA recuperado', 'bien');
      if (t.est === 'bad' && ant.est !== 'bad') this.evento('Tanque: SIN DATOS (sin uplinks)', 'mal');
      if (s.odoo.ult !== ant.ult && s.odoo.ult !== 'sin solicitudes') {
        this.evento(`<b>Odoo: creada la solicitud ${s.odoo.ult}</b>`, 'odoo');
        this.tarjeta(s.odoo.ult.split(' · ')[0] + ' · ' + (s.odoo.ult.split(' · ')[1] || ''), s.odoo.motivo || '');
      }
    }
    this.etBomba.element.innerHTML = `<b>EB-01</b> ${b.ok ? (b.alarma ? '<em class="mal">ALARMA</em>' : b.marcha ? '<em class="bien">EN MARCHA</em>' : 'parada') : '<em class="mal">SIN DATOS</em>'}`;
    this.etTanque.element.innerHTML = `<b>TR-01</b> ${t.nivel} % · ${t.temp} °C${t.aN || t.aT ? ' <em class="mal">ALARMA</em>' : ''}`;
    this.dibujarPresion(); this.dibujarTanque();
  }

  animar(dt, t) {
    // manómetro: la aguja sigue al valor con suavidad
    const objetivo = this.cableOk ? this.barObj : 0;
    if (Math.abs(objetivo - this.barVis) > 0.005) { this.barVis += (objetivo - this.barVis) * Math.min(1, dt * 4); this.dibujarManometro(this.barVis); }
    // impulsor: acelera con la marcha, frena al parar
    this.rpm += ((this.marcha && this.cableOk ? 14 : 0) - this.rpm) * Math.min(1, dt * 1.5);
    this.impulsor.rotation.x += this.rpm * dt;
    const pul = 0.5 + 0.5 * Math.sin(t * 8);
    this.matCuerpo.color.setHex(this.alarma ? 0xc62828 : this.marcha ? 0x2e7d32 : 0x546e7a);
    this.matCuerpo.emissive.setHex(this.alarma ? 0xff1744 : 0x000000); this.matCuerpo.emissiveIntensity = this.alarma ? 0.6 * pul : 0;
    this.matTubo.emissiveIntensity = 0.2 + (this.rpm / 14) * (0.5 + 0.4 * Math.sin(t * 10));
    this.matTubo.color.setHex(this.barObj > DISPARO ? 0xef5350 : 0x29b6f6);
    // tanque: el agua sube o baja hasta el nivel medido; onda al llegar un uplink
    this.nivVis += (this.nivObj - this.nivVis) * Math.min(1, dt * 1.2);
    this.tmpVis += (this.tmpObj - this.tmpVis) * Math.min(1, dt * 1.2);
    this.onda = Math.max(0, this.onda - dt * 0.7);
    this.colocarAgua(this.nivVis + Math.sin(t * 9) * this.onda * 1.5, this.tmpVis);
    this.superficie.scale.setScalar(1 + this.onda * 0.04 * Math.sin(t * 14));
    this.matAgua.color.setHex(this.aN ? 0xe53935 : 0x1e88e5);
    this.matAgua.emissiveIntensity = 0.35 + this.onda * 0.9 + (this.aN ? 0.4 * pul : 0);
    this.matTerm.emissiveIntensity = this.aT ? 0.4 + 0.6 * pul : 0.5;
    // tarjetas de Odoo: suben y se desvanecen
    for (let i = this.tarjetas.length - 1; i >= 0; i--) {
      const c = this.tarjetas[i]; c.t += dt;
      c.m.position.y = this.odooPos.y + 1.2 + c.t * 0.9;
      c.m.material.opacity = c.t < 0.4 ? c.t / 0.4 : Math.max(0, 1 - (c.t - 4) / 2);
      if (c.t > 6) { this.scene.remove(c.m); this.tarjetas.splice(i, 1); }
    }
  }
}
