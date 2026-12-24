# Fig. PF.3 · Cómo dibujar la pirámide CIM (IEC 62264-1)

Los datos salen de la **Tabla PF.8** de `TABLAS_PF.md`. Esta figura cierra la fila F6_05 de la rúbrica. El docente comprueba tres cosas:
- que cada elemento esté en su nivel;
- que cada elemento lleve **IP y puerto**;
- que cada frontera entre niveles diga su **protocolo**.

---y 

## 1. Herramienta y archivos
- **draw.io** (diagrams.net), en el escritorio o en el navegador. Es gratis y exporta a PNG y SVG.
- Guarda el fuente en `informe/figuras/piramide_pf.drawio`, para poder corregirlo.
- Exporta `piramide_pf.png` a **300 dpi** y con fondo blanco, que es lo que pide IEEE. Exporta también `piramide_pf.svg`.
- En la página 1 del informe IEEE (dos columnas), la figura va a **ancho completo** (`figure*`). Si no, las IP no se leen.
- La sección 4 trae un borrador en Mermaid para ver la estructura antes de dibujar.

---

## 2. Estructura

```
                    ┌───────────────┐
        N4 Empresa  │     Odoo      │                          días – meses
                  ┌─┴───────────────┴─┐
        N3 MOM    │ Node-RED «Gestión» │                       segundos – horas
                ┌─┴────────────────────┴─┐
        N2 Superv.│ opcua-py │ Node-RED «Supervisión» │ broker │ ChirpStack │   1 s – 40 s
              ┌─┴──────────────────────────────────────┴─┐
        N1 Control │        OpenPLC (100 ms)       │      (vacío: la radio no controla)  ms
            ┌─┴──────────────────────────────────────────┴─┐
        N0 Proceso │ modbus-sim (bomba EB-01) │   Heltec V3 (tanque TR-01) → LoPy4  │
            └──────────────────────────────────────────────┘
             ◄──────── camino CABLE ───────►  ◄──── camino RADIO ────►
```

1. Dibuja **5 franjas horizontales** en forma de trapecio: N0 abajo y más ancha, N4 arriba y más estrecha. En draw.io sirve la forma *Trapezoid* apilada, o un triángulo grande con 4 líneas horizontales.
2. A la **izquierda** de cada franja pon el nombre del nivel según IEC 62264-1. A la **derecha**, la escala de tiempo de ese nivel con **tus** valores medidos (sección 3).
3. Divide la pirámide en **dos columnas**:
   - **izquierda, camino cableado** (bomba): modbus-sim → OpenPLC → opcua-py → Node-RED;
   - **derecha, camino de radio** (tanque): Heltec → LoPy4 → ChirpStack → broker → Node-RED.
4. La franja **N1 del camino de radio queda vacía** a propósito. Escribe dentro, en gris: «LoRaWAN no cierra lazos de control». La flecha del tanque sube directamente de N0 a N2, en trazo discontinuo.
5. Los dos caminos **se juntan en Node-RED** (N2). De ahí sube una sola flecha a N3 y luego a Odoo.
6. Fuera de la pirámide, a un costado, pon un recuadro **transversal** para la seguridad: Conpot y las capturas G1–G6.

---

## 3. Texto de cada caja y de cada flecha

Pon cada caja en 2 o 3 líneas: nombre en negrita, función y `IP:puerto`.

| Nivel | Caja | Texto |
|---|---|---|
| N0 | Bomba EB-01 | **modbus-sim** · transmisor de presión y pulsadores · `172.28.0.30:5020` |
| N0 | Tanque TR-01 | **Heltec V3** · nivel y temperatura · DevEUI `…E747A8` |
| N1 | PLC | **OpenPLC** · lógica y protección (disparo > 818, rearme < 716) · `172.28.0.10:502` · ciclo 100 ms |
| N2 | Gateway | **LoPy4** (1 canal, 903,9 MHz SF10) · IP DHCP del campus |
| N2 | Servidor de red | **ChirpStack** · `192.168.1.80/.81`, web `:8089` |
| N2 | Broker | **tab-broker** · `192.168.1.50:1883` |
| N2 | Pasarela | **opcua-py** · objeto Bombeo · `opc.tcp://172.28.0.21:4840/lab/` |
| N2 | SCADA | **Node-RED «Supervisión»** y tablero `/ui` · `192.168.1.203:1880` |
| N3 | Reglas | **Node-RED «Gestión»** · R1, R2 y antirrepetición |
| N4 | ERP | **Odoo 17 Mantenimiento** · `maintenance.request` · `:8069` |
| — | Seguridad | **Conpot** `172.28.0.90` (Modbus :5020, S7 :10201) · capturas G1–G6 |

Escribe el protocolo y el puerto **sobre** cada flecha:

| Flecha | Etiqueta |
|---|---|
| modbus-sim ↔ OpenPLC | Modbus TCP :5020 · FC3 / FC15 cada 100 ms (OpenPLC es el maestro) |
| OpenPLC → opcua-py | Modbus TCP :502 · FC3 de HR 0, 1, 4 y 5 |
| opcua-py → Node-RED | OPC UA :4840 · suscripción, seguridad None |
| Heltec → LoPy4 | LoRaWAN 1.0.4 · 903,9 MHz SF10 · 9 B FPort 1 · ~39 s |
| LoPy4 → ChirpStack | Semtech UDP :1700 |
| ChirpStack → broker | MQTT :1883 · `application/+/device/+/event/up` |
| broker ↔ Node-RED | MQTT :1883 · `planta/bombeo/*`, `planta/lorawan/*` |
| Node-RED → Odoo | HTTP JSON-RPC :8069 · `search_count` + `create` |
| Node-RED → broker | MQTT `planta/erp/solicitud` |

**Escala de tiempo** (margen derecho), con los valores medidos:
- **N1:** 100 ms (ciclo del PLC).
- **N2:** 1 s para la bomba (OPC UA, retardo 0,2–0,8 s en PF.7); unos 39 s para el tanque (un uplink, PF.7).
- **N3:** 10 s (R1 exige la alarma sostenida); de minutos a horas (vida de una solicitud).
- **N4:** días (orden de trabajo hasta Reparado).

**Colores** (decláralos en una leyenda pequeña):
- **azul, trazo continuo:** camino cableado;
- **naranja, discontinuo:** radio;
- **verde:** gestión y ERP;
- **rojo:** seguridad.

---

## 4. Borrador en Mermaid (solo para ver la estructura)
VS Code lo muestra con la vista previa de Markdown si está instalada la extensión *Markdown Preview Mermaid Support*. No lo pegues en webs externas: lleva las IP del laboratorio.

```mermaid
flowchart BT
  subgraph N0["N0 · Proceso"]
    SIM["modbus-sim<br/>172.28.0.30:5020"]
    HEL["Heltec V3<br/>tanque TR-01"]
  end
  subgraph N1["N1 · Control (100 ms)"]
    PLC["OpenPLC<br/>172.28.0.10:502"]
  end
  subgraph N2["N2 · Supervisión (1 s – 39 s)"]
    OPC["opcua-py<br/>172.28.0.21:4840"]
    GW["LoPy4<br/>1 canal 903,9 MHz"]
    CS["ChirpStack<br/>192.168.1.80/.81"]
    BRK["tab-broker<br/>192.168.1.50:1883"]
    NRS["Node-RED Supervisión<br/>192.168.1.203:1880"]
  end
  subgraph N3["N3 · Gestión (MOM)"]
    NRG["Node-RED Gestión<br/>R1, R2, antirrepetición"]
  end
  subgraph N4["N4 · Empresa"]
    ODOO["Odoo 17 Mantenimiento<br/>:8069"]
  end
  SIM <-->|"Modbus TCP :5020"| PLC
  PLC -->|"Modbus TCP :502"| OPC
  OPC -->|"OPC UA :4840"| NRS
  HEL -.->|"LoRaWAN SF10"| GW
  GW -.->|"UDP :1700"| CS
  CS -.->|"MQTT :1883"| BRK
  BRK -->|"MQTT planta/*"| NRS
  NRS --> NRG
  NRG -->|"JSON-RPC :8069"| ODOO
```

---

## 5. Pie de figura (IEEE)
> **Fig. 3.** Pirámide CIM de la planta según IEC 62264-1. A la izquierda, el camino cableado de la estación de bombeo EB-01 (Modbus TCP → OPC UA); a la derecha, el camino de radio del tanque TR-01 (LoRaWAN → MQTT), que no pasa por el nivel 1. Cada elemento lleva su IP y su puerto, y cada flecha su protocolo.

Cita la norma en las referencias: *IEC 62264-1:2013, Enterprise-control system integration — Part 1: Models and terminology.*

---

## 6. Antes de darla por terminada
- [ ] Los 5 niveles están nombrados según IEC 62264-1.
- [ ] Cada caja tiene IP y puerto (o DevEUI y frecuencia en la radio).
- [ ] Cada flecha tiene protocolo y puerto.
- [ ] N1 queda vacío en el camino de radio, con la nota de que LoRaWAN no controla.
- [ ] Las escalas de tiempo son las medidas (PF.7), no valores de libro.
- [ ] No aparece ninguna clave: ni AppKey, ni contraseña de Odoo, ni Wi-Fi del LoPy4.
- [ ] Se lee al imprimir a ancho completo (texto de 8 pt como mínimo).
- [ ] El `.drawio` y el `.png` están en el repositorio.

---

## 7. Preguntas orales probables sobre la figura
- **¿Por qué el tanque no pasa por N1?** Porque LoRaWAN no garantiza latencia ni entrega: hay ciclo de trabajo, tramas perdidas y unos 39 s entre uplinks. Solo sirve para supervisar; el enunciado prohíbe cerrar lazos por radio.
- **¿Dónde vive la protección y qué pasa si se cae la red?** En OpenPLC (N1). En F6 se cortó opcua-py y el PLC disparó igual a 900 cuentas; Node-RED lo publicó al reconectar.
- **¿Por qué Node-RED aparece en dos niveles?** La pestaña «Supervisión» es SCADA (N2). «Gestión» convierte eventos en órdenes de trabajo (N3, MOM). Es la misma herramienta con dos funciones.
- **¿Qué frontera es la más débil en seguridad?** Modbus :502/:5020 y MQTT :1883 van sin autenticación ni cifrado (capturas G1, G2 y G4). OPC UA puede cifrar (G5, Basic256Sha256).
- **¿Por qué una regla de 10 s en R1?** Para no crear órdenes por picos transitorios. La medida dio unos 10,5 s desde el disparo hasta la solicitud.

