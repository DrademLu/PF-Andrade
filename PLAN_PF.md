# Plan del PF (versión 2): la pirámide completa sobre el ot-lab, más LoRaWAN real

**Estado:** propuesta del 2026-12-14, pendiente de que Luis la confirme.

**Por qué cambia.** El enunciado presencial (`ii-pf-presencial-v1.pdf`) suponía un Controllino y un PLC 14 físicos. Según el Taller 5 (`Taller2_Practicas_guiadas_otlab_INI.pdf`) y el reto en clase (`AndradeLuisRetoEnClase.pdf`), el PF se hace sobre los **contenedores del ot-lab**. La única parte física es el **enlace LoRaWAN real**: nodos Heltec y gateway LoPy4.

**Lo que sigue en pie:**
- LoRaWAN no cierra lazos.
- La protección vive en el PLC, que ahora es OpenPLC.
- Node-RED y Odoo solo informan y proponen.

## 1. La pirámide

| Nivel (IEC 62264) | Componente | Dirección | Protocolo hacia arriba |
|---|---|---|---|
| 0 · Campo | `modbus-sim`: estación de bombeo simulada (presión, marcha, paro, rearme, bomba, baliza) | 172.28.0.30:5020 | Modbus TCP (esclavo) |
| 0 · Campo remoto | Heltec TR-01 (y la Heltec 2): tanque con temperatura y nivel | 903,9 MHz SF10 | LoRaWAN → gateway LoPy4 → UDP 1700 |
| 1 · Control | `openplc`: lógica ST de la bomba (disparo > 818, rearme con < 716). Maestro de modbus-sim y esclavo en el 502 | 172.28.0.10:502 | Modbus TCP |
| 2 · Supervisión | `opcua-py`, con el objeto `Bombeo` generado desde OpenPLC | 172.28.0.21:4840/lab/ | OPC UA |
| 2 · Supervisión | ChirpStack (pila l10) → broker MQTT | :8089, 1883 | MQTT `application/…/up` |
| 2 · SCADA | Ignition (Perspective) y Node-RED (pasarela + tablero `/ui`) | :8088, :1880 | OPC UA, Modbus, MQTT |
| 3/4 · MES/ERP | Odoo 17 Mantenimiento: reglas R1 y R2 con antirrepetición | :8069 | JSON-RPC |
| Transversal · Tráfico | netshoot y Wireshark: Modbus 5020/502, OPC UA None frente a cifrado, MQTT, UDP 1700 | — | — |
| Transversal · Seguridad | Conpot (señuelo S7/Modbus), nmap y correlación del log | 172.28.0.90 | — |

## 2. Qué se reutiliza de lo ya hecho

| Pieza | Antes | Ahora |
|---|---|---|
| Lógica de la bomba (`firmware/Controllino_Bombeo`) | Arduino en el Controllino | Se pasa a **ST en OpenPLC**, con el mismo contrato de registros: HR0 presión, HR1 marcha, HR4 orden, HR5 alarma. Hay que verificar el mapeo `%QW0..5` del esclavo 502 de OpenPLC. |
| `opcua/objeto_Bombeo.json` | `host` 192.168.10.11 | `host` **172.28.0.10** (OpenPLC). Se conservan los nombres `ns=2;s=Bombeo.*` y el parche del generador. |
| Camino LoRaWAN: Heltec, LoPy4, ChirpStack l10, decodificador | Plan B | **Camino principal.** Sin cambios: ya funciona (bitácora del 2026-12-14). |
| Node-RED (`generar_flows.py`, pestañas Supervisión y Gestión, `/ui`) | Ya probado en F4 | Igual; la URL OPC UA ya es la de opcua-py. Solo cambia de dónde viene la presión. |
| Odoo (`odoo_setup.py`, R1 y R2) | Pendiente | Igual. |
| Nodo PLC 14 + RN2903 | Camino principal | **Fuera del alcance.** El firmware se conserva, pero no se usa. |
| Capturas F4 del 2026-12-14 | Evidencia F4 | Sirven para la parte LoRaWAN → Node-RED. |

## 3. Fases nuevas y entregables

| Fase | Qué se hace | Evidencia mínima |
|---|---|---|
| A · Entorno | ot-lab con sus 9 contenedores, pila l10, broker, Odoo; las cinco marcas del Taller 4 | `docker compose ps`, Modbus `[25, 72, 0]`, OPC UA 20–80 |
| B · Campo y control (Modbus) | `server.json` de la estación de bombeo; OpenPLC maestro con la lógica ST; pymodbus para mover la presión | Tabla de PDU (como la Tabla II del reto), Monitoring de OpenPLC, disparo y rearme |
| C · OPC UA | Objeto `Bombeo` sobre OpenPLC; UaExpert/asyncua; escritura rechazada | Atributos, valores en Good, `BadNotWritable` |
| D · LoRaWAN | Heltec → LoPy4 → ChirpStack → MQTT | Eventos `join` y `up`, consola del LoPy, `mosquitto_sub` |
| E · SCADA | Node-RED `/ui` con los dos caminos; Ignition Perspective con el Bombeo | Las capturas F4 ya hechas, más el lado de la bomba |
| F · ERP | R1 (bomba, prioridad 3, más de 10 s) y R2 (tanque, prioridad 2) en Odoo, sin duplicados | Solicitudes y antirrepetición |
| G · Tráfico | Una captura por frontera de la pirámide: `.pcapng` de Modbus, OPC UA None y cifrado, MQTT y UDP 1700 | Archivos en `captures/`, filtro y campo señalado |
| H · Seguridad | Conpot: nmap y ataque FC06 con correlación del log | Las dos terminales |
| Informe | Artículo IEEE corto, como el reto: pirámide con IP y puerto, tablas medidas y conclusiones | PDF |

## 4. Lo que hay que decidir o verificar
1. **El enunciado.** Si hay una versión corregida, contrastar este plan con ella. Hasta entonces, esto es una interpretación.
2. **¿Cómo entra la presión «de campo»?**
   - Opción (a): un HR de modbus-sim que se escribe con pymodbus, simulando el sensor.
   - Opción (b): una función de Node-RED que la varía.
   - Se recomienda la (a), porque el campo queda en el nivel 0.
3. **¿Ignition, Node-RED o ambos como SCADA?** Node-RED ya está hecho. Ignition aporta Perspective, pero tiene la licencia en modo trial.
4. **¿Qué broker?** El ot-lab trae `mosquitto` (172.28.0.60) y ChirpStack usa `tab-broker` (192.168.1.50).
   - Se puede dejar como está: Node-RED ya está en las dos redes.
   - O se puede apuntar ChirpStack a uno solo.
5. **Autoría:** informe individual de Luis. Claudia tendrá su propia guía para reproducirlo.
