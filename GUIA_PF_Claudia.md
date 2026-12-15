# Proyecto final PF: guía para reproducirlo (ot-lab + LoRaWAN real)

**Para:** Claudia Estefanía Padilla Guamán, que hace su PF individual con sus propias Heltec, su propio gateway y su propio Odoo.

Esta guía explica cómo montar el PF sobre los contenedores del ot-lab (Taller 5) con un enlace LoRaWAN real, y qué evidencias sacar en cada fase de la rúbrica «Verificación del Proyecto». Los scripts están en este repositorio. **Todos los identificadores son tuyos:** DevEUI, AppKey, gateway EUI, nombres de dispositivo, IP del PC y credenciales de Odoo. No copies los de otra persona ni sus capturas.

> **Reglas que el docente revisa**
> - **Mediciones propias.** El informe se basa solo en lo que tú ejecutes y midas. Un PF «sin verificación experimental» tiene cero. No copies valores de otro informe ni del banco virtual.
> - **Autoría.** Los scripts de este repositorio los escribió Luis Andrade. Si los usas, decláralo en el informe («código adaptado de…») y pon tus cambios con tu nombre.
> - **Secretos.** La AppKey, la contraseña de Odoo y la contraseña Wi-Fi del LoPy4 **no** van a git, a capturas ni al informe. No captures con Wireshark el tráfico al puerto 8069 (lleva la contraseña de Odoo).
> - **No tocar** la pasarela «TTS» del laboratorio (`40D63CFFFE8411DB`), que es del docente, ni los equipos de otros bancos.

---

## 0. El sistema

La planta tiene dos caminos de datos que terminan en Odoo.

```
CABLE  modbus-sim :5020 ─Modbus─► OpenPLC :502 ─Modbus─► opcua-py :4840 ─OPC UA─► Node-RED :1880 ─JSON-RPC─► Odoo :8069
RADIO  Heltec V3 ─LoRaWAN─► gateway (LoPy4 de 1 canal u 8 canales) ─UDP 1700─► ChirpStack ─MQTT 1883─► tab-broker ─► Node-RED
```

| Nivel (IEC 62264-1) | Elemento | Dirección (red `ot-lab_ot-lab`) |
|---|---|---|
| 0 · Campo | `modbus-sim`: transmisor de presión y pulsadores de la estación de bombeo EB-01 | 172.28.0.30:5020 |
| 0 · Campo | Nodo Heltec V3 del tanque TR-01 (temperatura y nivel) | radio |
| 1 · Control | `openplc`: lógica ST de la bomba y protección | 172.28.0.10:502 (web :8080) |
| 2 · Supervisión | `opcua-py` (pasarela Modbus → OPC UA) | 172.28.0.21:4840/lab/ |
| 2 · Supervisión | Gateway LoRaWAN + ChirpStack (pila l10) + `tab-broker` | UDP 1700 · :8089 · 192.168.1.50:1883 |
| 2/3 · SCADA y reglas | Node-RED (pestañas «Supervisión» y «Gestión», tablero `/ui`) | 172.28.0.52 / 192.168.1.203:1880 |
| 4 · ERP | Odoo 17 (Mantenimiento) | :8069 |

**Contrato de datos** (no lo cambies: el docente comprueba estos nombres).
- OpenPLC, holding registers base 0: 0 = presión (0–1023), 1 = bomba en marcha, 4 = orden de la bomba (FC6), 5 = alarma.
- OPC UA: `ns=2;s=Bombeo.Presion|BombaMarcha|Bomba|Alarma`, UInt16, solo lectura.
- Protección: disparo por encima de **818** cuentas; rearme con el pulsador de rearme y presión por debajo de **716**.
- Trama LoRaWAN: 9 B en FPort 1 (versión y bits de alarma, temperatura ×10, nivel ×10, hora Unix, big-endian). Alarmas: temperatura fuera de [5, 30] °C, nivel fuera de [20, 90] %.
- MQTT: `planta/bombeo/{presion,bomba,alarma}`, `planta/lorawan/{temperatura,nivel,alarma,calidad}`, `planta/erp/solicitud`.
- Odoo, `maintenance.request`:
  - **R1:** alarma de la bomba sostenida más de 10 s → solicitud sobre B-101, prioridad '3'.
  - **R2:** uplink con alarma → solicitud sobre TR-01, prioridad '2'.
  - Antes de crear, `search_count` con `[['equipment_id','=',id],['stage_id.done','=',False]]`: si ya hay una abierta, no se duplica.

---

## 1. Instalación (una sola vez)

### 1.1 Programas
| Programa | Para qué |
|---|---|
| Docker Desktop (WSL 2) | Todos los servidores. Unos 30 GB libres. |
| Git y Python 3 | Repositorios y scripts (`pip install pyserial` para la consola de la Heltec) |
| Arduino IDE 2 | Firmware de la Heltec: placa `esp32:esp32:heltec_wifi_lora_32_V3`, librería **RadioLib** |
| UaExpert | Cliente OPC UA (F2) |
| Wireshark | Capturas de tráfico (G) |

### 1.2 Repositorios
```powershell
git clone https://github.com/Pbarbecho/ot-lab
git clone https://github.com/jeanaucapina/Practicas-Banco-Deet
git clone <URL de este repositorio> PF
```

### 1.3 Arreglos del entorno (sin ellos, F2 y F3 fallan)
**(a) Pasarela OPC UA del ot-lab.** Con UInt16 desde Modbus, o cuando el PLC deja de responder, el opcua-py generado se cae.
```powershell
cd ot-lab
git apply ..\PF\parches\ot-lab_generator_modbus.patch
```
**(b) ChirpStack l10 no crea sus tablas** (el initdb tiene saltos de línea CRLF). Se arregla tras arrancar la pila (§2.3).

**(c) La pila l10 no publica el UDP 1700.** Se copia el override (§2.3) y se abre el puerto en el cortafuegos (PowerShell como administrador):
```powershell
New-NetFirewallRule -DisplayName "LoRaWAN UDP 1700" -Direction Inbound -Protocol UDP -LocalPort 1700 -Action Allow
```
Declara los tres arreglos en el informe (Observaciones).

---

## 2. F0 · Arranque del entorno

### 2.1 Banco virtual (aporta `tab-broker` y la red `tab_lan`)
```powershell
cd Practicas-Banco-Deet
.\lab.ps1 navegador
```
**Nunca pulses «Preparar el tablero» en el portal: borra las pilas.** Si tienes encendido otro ChirpStack, Node-RED o Mosquitto (por ejemplo, el de la L10), apágalo: chocan en los puertos 1700, 1880 y 1883.

### 2.2 ot-lab
1. Copia el campo de la EB-01 sobre el del ot-lab (guarda el original):
   ```powershell
   cd ot-lab
   Copy-Item modbus\server.json modbus\server.json.antes_pf
   Copy-Item ..\PF\otlab\server.json modbus\server.json
   ```
   Ojo con un detalle de la imagen `oitc/modbus-server`: **la clave del JSON es la dirección + 1** (la clave «1» es el HR0).
2. En `opcua/modelo.json` y en `opcua/server.py` cambia el host Modbus a **172.28.0.10** (OpenPLC). La referencia del objeto está en `PF/opcua/objeto_Bombeo.json`.
3. Arranca:
   ```powershell
   docker compose up -d --build modbus-sim openplc opcua-py node-red opcua-explorer
   ```
   Conpot (`conpot`) y opc-plc solo hacen falta para las fases G y H.
4. Si el Node-RED no queda en la red del banco (192.168.1.203), ejecuta `.\lab.ps1 otlab` en la carpeta del banco.

### 2.3 ChirpStack (pila l10 del banco)
```powershell
cd Practicas-Banco-Deet\tablero
mkdir run\pc -Force
Copy-Item -Recurse practicas\L10\pc run\pc\L10
Copy-Item ..\..\PF\parches\l10_docker-compose.override.yml run\pc\L10\docker-compose.override.yml
cd run\pc\L10
docker compose -p l10 up -d
docker exec l10-postgres psql -U chirpstack -d chirpstack -c "create extension if not exists pg_trgm; create extension if not exists hstore;"
docker restart l10-chirpstack
```
ChirpStack queda en http://localhost:8089.

### 2.4 Odoo 17 (pila l11)
```powershell
cd Practicas-Banco-Deet\tablero
Copy-Item -Recurse practicas\L11\pc run\pc\L11
cd run\pc\L11
docker compose -p l11 up -d odoo
```
Odoo queda en http://localhost:8069. Si usas el Odoo del Ing. Galo, sirve igual.

### 2.5 Contenedor auxiliar `campo-pf`
Simula al operador de campo (mueve la presión y pulsa marcha, paro y rearme). Se crea una vez y se deja corriendo:
```powershell
docker run -d --name campo-pf --network ot-lab_ot-lab -v "<ruta>\PF\otlab:/w" python:3.12-slim sleep infinity
docker exec campo-pf pip -q install pymodbus
```
Desde ahí: `docker exec campo-pf python /w/campo.py <orden>`. Las órdenes son `estado`, `presion <0-1023>`, `marcha`, `paro`, `rearme`, `rampa <desde> <hasta> <paso> <s>`, `plc` (lee HR 0–5 de OpenPLC) y `orden <0|1>` (FC6 al HR4).

### Evidencias F0
| Id | Qué | Cómo |
|---|---|---|
| F0_01 | Contenedores arriba | `docker ps --format "table {{.Names}}\t{{.Status}}"` |
| F0_02 | Node-RED conectado al broker | Nodo MQTT «connected» contra 192.168.1.50 |
| F0_03 | ChirpStack y Odoo abiertos | Las dos interfaces |
| — | Borrador de la pirámide | A mano, con IP y puerto en cada elemento |

---

## 3. F1 · Nivel 0/1: OpenPLC y protección

1. Abre http://localhost:8080 (usuario y contraseña por defecto `openplc`/`openplc`; cámbialos si quieres).
2. **Slave Devices → Add:** nombre `EB01_campo`, TCP, IP 172.28.0.30, puerto 5020.
   - Coils: start 0, size 2 → `%QX100.0` (bomba) y `%QX100.1` (baliza).
   - Holding Registers – Read: start 0, size 4 → `%IW100–103` (presión, marcha, paro, rearme).
   - Discrete inputs, input registers y HR – Write: 0.
3. **Programs → Upload:** `PF/otlab/bombeo.st` → compilar («Compilation finished successfully») → **Start PLC**.
   - Alternativa por script, desde la red del ot-lab: `docker exec campo-pf python /w/openplc_web.py add`, luego `upload /w/bombeo.st` y `start`. Mira la cabecera de `openplc_web.py`.
4. **OpenPLC arranca detenido** cuando se reinicia su contenedor: pulsa Start PLC cada vez.
5. Prueba la protección:
   ```powershell
   docker run --rm --network ot-lab_ot-lab -v "<ruta>\PF\otlab:/w" python:3.12-slim sh /w/prueba_proteccion.sh
   ```
   Se espera: marcha → bomba 1; presión 900 → bomba 0 y alarma 1; rearme con 750 → sigue la alarma; orden por FC6 con alarma → se ignora; presión 600 + rearme → alarma 0.

### Evidencias F1
| Id | Qué |
|---|---|
| F1_01 | `campo.py plc` antes y después de `campo.py presion <valor>` (HR 0–5 con la hora) |
| F1_02 | Wireshark: FC3 hacia OpenPLC :502 y una escritura FC6 en HR4 (ver §9) |
| F1_03 | Salida de `prueba_proteccion.sh` (disparo > 818, rearme < 716, orden ignorada con alarma) |

---

## 4. F2 · OPC UA y UaExpert

1. UaExpert → *Add Server* → `opc.tcp://localhost:4840/lab/` (Security None).
2. Arrastra `Bombeo.Presion`, `BombaMarcha`, `Bomba` y `Alarma` a la *Data Access View*.
3. Escribe una presión con `campo.py presion 700` y anota la hora que imprime el script. Compárala con el *SourceTimestamp* de UaExpert: el retardo debería ser de décimas de segundo. Ten en cuenta que UaExpert muestra la hora local (UTC − 5).
4. Intenta escribir en `Bombeo.Bomba`: debe dar **BadNotWritable**.
5. Comprobación por script (opcional): `otlab/leer_opcua.py`.

### Evidencias F2
| Id | Qué |
|---|---|
| F2_01 | Árbol Objects → Bombeo y *Data Access View* con las 4 variables, UInt16, Good |
| F2_03 | *Attributes* de `Presion`: DataType UInt16, AccessLevel solo lectura y timestamps |
| F2_04 | Valor tras escribirlo en el campo, con la hora, y el intento de escritura rechazado |

---

## 5. F3 · Tanque por LoRaWAN

### 5.1 ChirpStack
1. **Gateways → Add:** el EUI de **tu** gateway.
2. **Applications → Add:** por ejemplo `banco-l10`.
3. **Device profiles → Add:** región US915, configuración **`us915_1`** (sub-banda 2), OTAA, **LoRaWAN 1.0.4** y *Regional parameters* RP002-1.0.3 para las Heltec con RadioLib. Codec: *JavaScript functions* con `PF/chirpstack_decoder.js`.
4. **Devices → Add:** nombre en formato `nombre-apellido-heltec1`, el DevEUI que imprime tu Heltec y una AppKey generada por ti. Apúntala solo en tu firmware.

### 5.2 Gateway: dos opciones
- **Gateway de 8 canales** (HT-M7603 u otro): canales 8–15 y 65, servidor = IP de tu PC, puertos 1700/1700. Es lo normal y la unión es inmediata.
- **Gateway LoPy4 de un canal** (firmware `lora_dashboard`):
  - Escucha **903,9 MHz, SF10, 125 kHz** y reenvía a `<IP del PC>:1700`.
  - Va por la **Wi-Fi del campus**, y la IP del PC cambia por DHCP. En cada sesión: `ipconfig` y, en la consola serie del LoPy4 (115200 baudios, DTR activo y RTS inactivo), `lns <IP del PC>` y luego `status`.
  - En ChirpStack, limita la región `us915_1` a un solo canal y sin ADR: `PF/parches/l10_region_us915_1_canal_unico.md`.
  - Las Heltec necesitan `node->scanGuardA = 50;` (si no, `-1116`: no oyen el JoinAccept). Ante `-1124` hay que enviar una trama vacía (con SF10 solo caben 11 B).
  - La unión tarda varios intentos: la Heltec reparte los JoinRequest en 8 canales y el gateway oye uno solo.
  - Periodo efectivo de unos 39 s por la regla del 1 % con SF10. Declara el gateway de un canal y sus límites en el informe.
- Comprueba que llega algo con `docker logs l10-gateway-bridge`, y el join con `docker logs l10-chirpstack` (busca tu DevEUI).

### 5.3 Firmware de la Heltec
Usa tu firmware de la L10 (trama de 9 B, FPort 1). Para las pruebas de F5 conviene poder **forzar** la alarma por la consola serie. Añade esto a tu `.ino`:
```cpp
int32_t forzT = -1, forzN = -1;   // décimas; -1 = sin forzar

// al final de leerMuestra(), tras calcular m.temp y m.niv:
if (forzT >= 0) m.temp = forzT;
if (forzN >= 0) m.niv  = forzN;

// en el intérprete de comandos serie:
if (c.startsWith("nivel ")) forzN = constrain(c.substring(6).toFloat() * 10, 0, 1000);
else if (c.startsWith("temp ")) forzT = constrain(c.substring(5).toFloat() * 10, 0, 1000);
else if (c == "libre") { forzT = -1; forzN = -1; }
```
Adáptalo a los nombres de tu código. `nivel 95` fuerza la alarma de nivel; `libre` vuelve a la lectura normal.

**Consola sin reiniciar la placa.** Abrir o cerrar el Arduino IDE reinicia la Heltec (DTR/RTS), y tendría que volver a unirse. Para leer y enviar comandos sin reiniciarla:
```powershell
python PF\otlab\heltec_consola.py COM6 120                # escucha 120 s
python PF\otlab\heltec_consola.py COM6 60 "nivel 95"      # envía tras el siguiente TX
python PF\otlab\heltec_consola.py COM6 10 "libre" --ya    # envía enseguida
```
El script oculta las líneas que contienen la AppKey. Cambia COM6 por tu puerto.

**Primer uplink tras arrancar:** lleva como hora los segundos desde el arranque, hasta que llega la hora de la red (DeviceTimeAns). La antigüedad de esa primera trama sale absurda; es normal.

### Evidencias F3
| Id | Qué |
|---|---|
| F3_01 | ChirpStack → Gateways: tu gateway en línea con *last seen* reciente (recarga antes de capturar) |
| F3_02 | ChirpStack → tu dispositivo → *Events*: `join` y `up` con el objeto decodificado desplegado |
| F3_03 | Monitor serie: la línea `TX,<fcnt>,…` con los mismos valores |
| F3_04 | `docker exec tab-broker mosquitto_sub -h localhost -t 'application/+/device/+/event/up' -v` con el mismo FCnt |
| F3_05 | (LoPy4) consola del gateway con el JoinRequest recibido y el JoinAccept enviado |

**Las capturas F3_02, F3_03 y F3_04 deben ser del mismo FCnt.**

---

## 6. F4 · Node-RED (SCADA)

1. http://localhost:1880 → *Manage palette* → instalar **node-red-contrib-opcua** y **node-red-dashboard**.
2. Crea `ot-lab\nodered-data\odoo_credenciales.json` (fuera de git):
   ```json
   {"db": "<tu base>", "user": "<tu usuario>", "password": "<tu contraseña>"}
   ```
3. En `PF/nodered/generar_flows.py` ajusta los ids de tus equipos de Odoo (§7) y los límites de «sin datos». Luego:
   ```powershell
   cd PF\nodered
   python generar_flows.py
   python desplegar_flows.py      # o Menú → Import → flows.json → Deploy
   ```
   **No edites `flows.json` a mano:** se regenera desde el `.py`.
4. Desde el contenedor, los servicios se llaman por IP, nunca `localhost`: OPC UA `opc.tcp://172.28.0.21:4840/lab/`, Odoo `http://host.docker.internal:8069` y el broker `192.168.1.50`.
5. **Límites de «sin datos»** (justifícalos en el informe): bomba 5 s (lectura cada 1 s); tanque unos 210 s, es decir, varias tramas perdidas con tu periodo real. Mide tu periodo y ajústalo.
6. El tablero está en http://localhost:1880/ui. El gauge del navegador no se redibuja si la ventana no tiene el foco: haz clic en ella antes de capturar.

### Evidencias F4
| Id | Qué |
|---|---|
| F4_01 / F4_02 | Pestañas «Supervisión» y «Gestión» |
| F4_03 | `docker exec tab-broker mosquitto_sub -h localhost -t 'planta/#' -v` con `planta/bombeo/*` **y** `planta/lorawan/*` |
| F4_04–06 | Tablero: TR-01 y EB-01 con su antigüedad, que vuelve a ~0 con cada dato |
| F4_07 | EB-01 en «SIN DATOS» sin enlace (por ejemplo, durante la prueba de F6) |
| F4_08 | TR-01 en «SIN DATOS» con la Heltec apagada. Anota la hora del último uplink y la del apagado. |
| F4_09 | Flujos exportados (`F4_flujos_exportados.json`) |

---

## 7. F5 · Odoo

1. `python PF\odoo\odoo_setup.py`. Pide las credenciales al ejecutarse, instala Mantenimiento y crea **B-101 Bomba de impulsión** y **TR-01 Tanque de reserva**, e imprime sus ids. Si no son 1 y 2, cámbialos en `generar_flows.py` y vuelve a desplegar.
2. **Antes de empezar, cierra (Reparado) las solicitudes viejas:** una abierta bloquea R1 o R2 por la antirrepetición. Es lo esperado, pero confunde.
3. Para ver las solicitudes sin abrir Odoo:
   ```powershell
   docker run --rm -v "<ruta>\ot-lab\nodered-data:/data:ro" -v "<ruta>\PF\otlab:/w" python:3.12-slim python /w/odoo_solicitudes.py http://host.docker.internal:8069
   ```
4. Deja abierta en una terminal el eco de las solicitudes:
   ```powershell
   docker exec tab-broker mosquitto_sub -h localhost -t planta/erp/solicitud -v
   ```

### Ensayos
| Ensayo | Cómo | Resultado esperado |
|---|---|---|
| R1 | `campo.py presion 600`, `marcha`, `presion 880` | A los ~11 s, solicitud B-101, prioridad 3 |
| R1 sin duplicar | Repetir el disparo con la solicitud abierta | No se crea otra |
| R1 tras cerrar | Pasarla a Reparado y disparar de nuevo | Se crea una nueva |
| R2 | `nivel 95` en la Heltec (o una alarma natural) | Solicitud TR-01, prioridad 2, en el siguiente uplink |
| R2 sin duplicar | Dejar la alarma varios uplinks | El tablero dice «no se duplica» |
| R2 tras cerrar | Pasarla a Reparado | Se crea una nueva en el siguiente uplink con alarma |
| Rearme | `campo.py presion 600` y `rearme`; `libre` en la Heltec | Todo vuelve a la normalidad |

### Evidencias F5
- El tablero de Mantenimiento antes y después de cada ensayo (con el número de solicitud).
- Una solicitud abierta con sus campos (equipo, prioridad, descripción).
- El tablero de Node-RED con la alarma y el aviso «no se duplica».
- **F5_11:** la terminal de `mosquitto_sub -t planta/erp/solicitud` con el mensaje `{"id":…,"equipo":…,"prioridad":…,"ts":…}` de cada creación y el reloj visible.

---

## 8. F6 · Prueba extremo a extremo y cierre

### 8.1 Corte del enlace SCADA (la protección vive en el PLC)
`PF/otlab/prueba_f6.ps1` arranca la bomba, desconecta opcua-py de la red, sube la presión a 900 durante el corte, lee el PLC, reconecta y rearma:
```powershell
powershell -ExecutionPolicy Bypass -File PF\otlab\prueba_f6.ps1 > F6_prueba_corte_scada.txt
```
Durante la prueba captura el tablero: antes del corte (EN MARCHA), durante el corte (EB-01 «SIN DATOS») y **tras la reconexión y antes del rearme** (alarma activa, bomba parada). Node-RED tarda unos 15 s en reconectar la sesión OPC UA; el script espera 45 s antes de rearmar.

### 8.2 Tabla PF.7 (un mismo valor por todos los eslabones, con la hora)
- **Bomba:** `PF/otlab/pf7_bomba.ps1 -Valores 400,800` escribe cada valor, lee el PLC y espera el mensaje MQTT, todo con la hora. Mientras tanto, captura UaExpert (*SourceTimestamp*) y el tablero.
- **Tanque:** elige un FCnt y sigue ese uplink: línea `TX` del monitor serie, evento `up` de ChirpStack (nsTime, RSSI, SNR), `mosquitto_sub` y tablero.
- **Odoo:** hora del disparo → hora de creación de la solicitud.
- **Fallos:** corte SCADA (§8.1) y Heltec apagada (F4_08).

### 8.3 Tabla PF.8 y pirámide
Una fila por nivel con elemento, IP, puerto y protocolo de cada frontera, y la figura de la pirámide CIM según **IEC 62264-1**. Dibújala con **tus** direcciones.

### 8.4 Ensayo de la demostración
Recorre F0–F6 una vez completo antes del día de la defensa, y cierra las solicitudes abiertas.

---

## 9. Fases G y H (tráfico y honeypot del Taller 5)

**G · Capturas.** Para capturar dentro de la red del ot-lab, engancha un contenedor de captura a la interfaz del servicio, por ejemplo:
```powershell
docker run --rm --net container:openplc -v "<ruta>\evidencias\pcap:/cap" nicolaka/netshoot tcpdump -i eth0 -w /cap/G2_modbus502.pcap port 502
```
| Captura | Frontera |
|---|---|
| G1 | OpenPLC → modbus-sim :5020 (FC3/FC15 cada 100 ms) |
| G2 | opcua-py → OpenPLC :502, más una FC6 en HR4 |
| G3 | OPC UA sin cifrar (Node-RED ↔ opcua-py) |
| G4 | MQTT 1883 en claro (Node-RED → broker) |
| G5 | OPC UA Basic256Sha256 contra opc-plc (`otlab/opcua_cifrado.py`) |
| G6 | UDP 1700 del gateway hacia ChirpStack |

`otlab/resumen_pcap.sh` cuenta tramas por función. **Nunca captures el 8069.**

**H · Honeypot Conpot (172.28.0.90).** Haz el reconocimiento con nmap desde la red del ot-lab y el ataque con `otlab/attack_modbus.py 172.28.0.90 5020`. Correlaciona tu FC6 con el log de Conpot (misma transacción, hora e IP).

---

## 10. Averías frecuentes
| Síntoma | Causa y arreglo |
|---|---|
| `Bombeo.*` en 0 con calidad Good | OpenPLC detenido: Start PLC |
| `campo.py`: «container is not running» | Recrear `campo-pf` con `sleep infinity` (§2.5) |
| Ninguna trama en ChirpStack | Sub-banda, gateway o cortafuegos (UDP 1700); con LoPy4, revisar `lns <IP>` |
| Trama rechazada | AppKey o perfil; «DevNonce already used» → *Flush OTAA device-nonces* |
| «region config ID does not match» | El perfil no está en `us915_1` |
| `-1116` con el LoPy4 | Falta `scanGuardA = 50` |
| `-1124` | Respuestas MAC pendientes con SF10: enviar trama vacía. ChirpStack mostrará un `UPLINK_CODEC ERROR` para esas tramas vacías: decláralo o haz que el decodificador devuelva `{}` con 0 B. |
| JoinRequest a ~−110 dBm con SNR negativo | Fuga de otro canal captada por un gateway muy cercano; se ignora |
| R1 o R2 no crean nada | Hay una solicitud abierta de ese equipo (antirrepetición) |
| Puertos 1700, 1880 o 1883 ocupados | Otro ChirpStack, Node-RED o Mosquitto encendido |

Al terminar cada sesión: `docker compose stop` en cada pila (los datos se conservan).

---

## 11. Informe
- Formato IEEE, con IEC 62264-1 citada y al menos 4 referencias.
- Declara las desviaciones: campo y PLC virtuales en el ot-lab (sin Controllino ni PLC 14), gateway de un canal si lo usas, los parches del entorno y el origen del código.
- Todas las tablas (PF.7, PF.8) con **tus** horas y valores, sacados de tus capturas y registros.
