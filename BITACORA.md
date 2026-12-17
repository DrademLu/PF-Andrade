# Bitácora del proyecto PF

Registro cronológico del trabajo en el banco: qué se hizo, qué se observó y qué quedó pendiente.

- Las horas de los registros de ChirpStack y de las capturas serie están en **UTC**; la hora de Ecuador es UTC − 5.
- Los valores están copiados de los registros (monitor serie, `docker logs`, API del gateway). No se redondearon ni se completaron.
- **Para el informe:** estas pruebas se hicieron con los nodos **Heltec V3** (plan B, Paso 22) y el gateway **LoPy4**, no con el PLC 14 + RN2903 (nodo TR-01). Sirven como verificación del camino de radio, pero las Tablas PF.7 y PF.8 deben llenarse con el nodo que se presente al docente. Declarar el gateway y el nodo usados.

---

## 2026-12-11 · Gateway LoPy4: recuperación, diagnóstico y primera prueba con la Heltec 1

### Respaldo de los LoPy4
- Se iban a usar dos **Pycom LoPy4** como gateway. El PC donde estaba su código falló.
- Por el serie se comprobó que **no corren MicroPython**: corren un firmware compilado en C con ESP-IDF.
  - Proyecto `lora_dashboard`, versión 1, ESP-IDF v6.1, compilado el 2026-10-08.
  - Archivos fuente originales (según las rutas del binario): `main/main.c`, `sx1276.c`, `web.c`, `console.c`, `led.c`.
  - **El código fuente no se puede recuperar** de la placa. El texto de ayuda de su web sugiere que el autor es Jean («AERO-JEAN.local»).
- Se leyó la flash completa (8 MB) de las dos placas con `esptool`, en modo descarga (puente P2/G23–GND y reset):

  | Placa | MAC | Archivo | SHA-256 |
  |---|---|---|---|
  | Gateway | `30:ae:a4:50:57:8c` | `lopy_gateway_30AEA450578C_flash8MB.bin` | `27ae7415…9441e` |
  | Segunda | `b4:e6:2d:f4:8d:dd` | `lopy_B4E62DF48DDD.bin` | `de31b01b…a448f` (verificada contra el MD5 del chip) |

  - El enlace serie de la segunda placa es inestable: se cortó varias veces. Se leyó en bloques de 64 KB con reintentos.
  - Las dos tienen la **misma aplicación** byte a byte; solo cambia la NVS (configuración y calibración).
  - En el área sin particionar quedaron restos de código MicroPython antiguo: un ping-pong LoRa («Lopy2») y el ejemplo *LoRaWAN Nano Gateway* de Pycom. No es el código actual.
  - Todo está en `respaldos_lopy/`, que **no va a git**: la NVS guarda la configuración Wi-Fi.

### Configuración del gateway LoPy4 (`30:ae:a4:50:57:8c`)
- Gateway EUI **`30AEA4FFFE50578C`**. Gateway LoRaWAN de **un solo canal**: escucha 903,9 MHz, SF10, BW125, sincronía 0x34. Reenvía con el protocolo UDP de Semtech al puerto 1700 y transmite bajadas.
- Wi-Fi «Red abierta UCUENCA», IP **10.26.21.115**. Web en `https://<IP>/` y API en `/api/lns`, `/api/radio`, `/api/wifi` y `/api/data`.
- Consola serie (115200 baudios): `gw <MHz> <sf> <bw_khz> [iq] [priv] | scan | status | lns <host> [port]|off`.
- Su servidor LNS apuntaba a `10.26.21.44`, que no respondía. Se cambió a la IP de este PC, **10.26.21.157**: estado «conectado» y el gateway bridge recibe sus `stats`. No hizo falta abrir el cortafuegos.

### ChirpStack (pila l10)
- Región `us915_1`: `enabled_uplink_channels=[8]` y `adr_disabled=true` (ver `parches/l10_region_us915_1_canal_unico.md`).
- Gateway `30AEA4FFFE50578C` registrado. Perfil nuevo **`us915-heltec-104`**: US915, `us915_1`, LoRaWAN 1.0.4, RP002-1.0.3, OTAA, codec `chirpstack_decoder.js`. Dispositivo `luis-heltec1` (DevEUI `3C0F02FFFEE747A8`).
- Errores en el camino, en orden:
  1. «Object does not exist (id: 30aea4fffe50578c)»: el gateway no estaba registrado.
  2. «Aborting as region config ID does not match with device-profile»: el perfil se creó con `us915_0`. Se corrigió a `us915_1`.

### Heltec 1 (`3C0F02FFFEE747A8`): diagnóstico de la unión
1. ChirpStack aceptaba la unión y el LoPy transmitía el JoinAccept, pero la Heltec terminaba con `Join fallido (-1116)` (no llegó el JoinAccept).
   ```
   17:28:35.558 GW-RX 903.900 MHz SF10 BW125 RSSI -47 SNR 13.2 len 23 CRC ok | JoinReq 3C0F02FFFEE747A8
   17:28:40.659 GW-TX 923.300 MHz SF10 BW500 21 dBm len 33 sent (error 0 us) | JoinAccept 33B
   ```
2. **Copias «fantasma»:** el LoPy, a centímetros de la Heltec, capta débilmente (≈ −112 dBm, SNR ≈ −10) los JoinRequest que la Heltec envía en otros canales. ChirpStack responde en la frecuencia del canal 8, pero el nodo escucha en la de su canal real. Las tramas genuinas del canal 8 llegan con ≈ −45 dBm y SNR ≈ +10.
3. **Sniffer:** la segunda LoPy4 se configuró con `lns off` y `gw 923.3 10 500 1` (bajada con IQ invertido). Recibió el JoinAccept **con CRC correcto**, así que el gateway transmite bien:
   ```
   17:42:29.731 GATEWAY GW-TX 923.300 MHz SF10 BW500 21 dBm len 33 sent (error 0 us) | JoinAccept 33B
   17:42:29.763 SNIFFER GW-RX 923.300 MHz SF10 BW500 RSSI -21 SNR 6.5 len 33 CRC ok | JoinAccept 33B
   17:42:30.687 HELTEC  Join fallido (-1116)
   ```
4. **Arreglo 1, ventana RX:** `node->scanGuardA = 50;` (RadioLib 8.0.0). Unión a las **17:54:56**, DevAddr `0001C5AA`.
5. **Arreglo 2, error `-1124` (`RADIOLIB_ERR_MAC_ANSWERS_PENDING`):** con DR0 (SF10) en US915 la carga máxima es de **11 B**. Los 9 B de la trama más la respuesta a `DevStatusReq` (3 B) no caben, y RadioLib bloqueaba todos los envíos. Se añadió una trama vacía que solo lleva las respuestas MAC.
6. **Resultado con los dos arreglos:** unión a las **18:02:20**, DevAddr `0073234D`. Todas las tramas por 903,9 MHz:

   | fCnt | Hora | RSSI (dBm) | SNR (dB) | Contenido |
   |---|---|---|---|---|
   | 1 | 18:03:05 | −43 | 11,2 | 9 B + `DeviceTimeReq` |
   | 2 | 18:03:43 | −31 | 13,8 | trama vacía + `DevStatusAns` |
   | 3 | 18:04:23 | −30 | 11,5 | 9 B |
   | 4 | 18:05:02 | −27 | 11,8 | 9 B |

   ChirpStack publicó un evento `up` por cada una. El periodo real fue de **~39 s**: el firmware aplica la regla del 1 % (ToA a SF10 = 370 ms).

### Firmware del nodo TR-01 (PLC 14 + RN2903)
- Nueva opción `#define CANAL_UNICO 8` con `DR_CANAL_UNICO 0`: solo el canal 8, SF10 fijo, ADR desactivado. Con `-1` vuelve a la sub-banda completa con ADR.
- Compila para `industrialshields:esp32:plc14ios:version=v4,module1=lora-america`. **No se probó todavía en el banco.**

---

## 2026-12-12 · En casa: punto de acceso y enlace por cable de los LoPy4

- Arranque leído por serie después de pulsar reset:
  - Las **dos** placas levantan un punto de acceso propio **`LoPy4-LoRa`** en `https://192.168.4.1`, con la **misma** IP y el mismo nombre. La contraseña se imprime en el arranque. Para configurar una placa, dejar la otra apagada.
  - Solo guardan **una** red Wi-Fi («hotspot»). Al cambiarla, hay que volver a poner «Red abierta UCUENCA» (sin contraseña) en la universidad.
  - `link: wire link on TX GPIO4 / RX GPIO15, role 0` en las dos placas. Los dos cables de la foto van **cruzados** entre P3 (G24) de una placa y P4 (G11) de la otra. El reenvío a ChirpStack no depende de ese enlace.
  - Sin la red de la universidad: `STA disconnected from "Red abierta UCUENCA", reason 201` (red no encontrada).

---

## 2026-12-14 · Universidad: las dos Heltec por el gateway LoPy4

- **La IP del PC cambió** a **10.26.21.10** (DHCP). Se apuntó el gateway con `lns 10.26.21.10` por la consola serie: `server 10.26.21.10 -> 10.26.21.10:1700`.
- Arrancados `tab-broker` y la pila l10. El gateway bridge recibe al LoPy.
- Se perdió la carpeta temporal donde estaba la copia de prueba del firmware de la Heltec. Los dos arreglos se pasaron a la carpeta de la L10, en los dos firmwares:
  - `Practica LoraWAN/NodoHeltecL10/NodoHeltecL10.ino` (Heltec 1);
  - `Practica LoraWAN/NodoHeltecl10_2/NodoHeltecL10/NodoHeltecL10.ino` (Heltec 2).

  Los originales quedaron como `*.ino.antes_lopy`.
- **Heltec 1:** DevAddr `011A59AE`. **45 tramas consecutivas sin pérdidas** (fc1 a las 16:19:21 → fc45 a las 16:48:16), todas por 903,9 MHz, SF10, RSSI entre −27 y −47 dBm y SNR entre +9,2 y +14,0 dB.
- **Heltec 2** (`ACA704FFFE08DC30`): firmware subido y dispositivo `luis-heltec2` registrado con el perfil `us915-heltec-104`. La AppKey coincide con la de su `credenciales.h` (comprobado sin mostrarla).
  - El sniffer vio tres JoinAccept (16:41:28, 16:43:08 y 16:45:32). Los dos primeros terminaron en `-1116` en la Heltec; el tercero fue aceptado. Hubo además un reinicio de la Heltec a las 16:42 sin causa identificada.
  - Unión a las **16:45:32**, DevAddr `00F41CC6`.

    | n | Hora | fCnt | Datos (CSV del nodo) |
    |---|---|---|---|
    | 1 | 16:45:41 | 0 | temp 24,5 °C, nivel 61,2 %, TS 215 (todavía sin hora de red) |
    | – | 16:46:21 | 1 | trama vacía con la respuesta MAC |
    | 2 | 16:47:00 | 2 | temp 23,2 °C, nivel 59,2 %, TS 1797266817 (hora sincronizada con DeviceTime) |
    | 3 | 16:47:39 | 3 | temp 22,8 °C, nivel 59,3 % |
    | 4 | 16:48:19 | 4 | temp 22,5 °C, nivel 60,7 % |

  - ChirpStack publica un evento `up` de la Heltec 2 cada ~39 s.

### F4 · Node-RED (misma sesión, 17:38–17:55 UTC)
- Node-RED del ot-lab (v5.0.7) arrancado. Los flujos desplegados coinciden con `nodered/flows.json` y el nodo MQTT está «connected» a `tab-broker`.
- `mosquitto_sub -t 'planta/#'` muestra `planta/lorawan/{temperatura,nivel,alarma,calidad}` de las dos Heltec, por ejemplo `luis-heltec1` fcnt 127, RSSI −45 dBm, SNR 10,8 dB, SF10.
- Tablero `/ui`: TR-01 «✓ actualizado», con antigüedad de 1 a 6 s justo después de cada ascendente. EB-01 aparece en «⛔ SIN DATOS» porque el Controllino y opcua-py no estaban.
- Con las Heltec apagadas, el TR-01 pasó a «⛔ SIN DATOS». La captura se tomó a los 5,3 min, así que **no se midió el instante exacto del umbral de 210 s**.
- Flujos exportados (`evidencias/F4_flujos_exportados.json`). Coinciden con el repositorio salvo lo que añade Node-RED al exportar: el nodo `global-config` con las versiones de las paletas y una salida vacía más en dos inject.
- Capturas en `evidencias/` (F4_01 a F4_05, F4_08 y F4_09).
  - Las dos Heltec estaban encendidas, así que «TR-01» mezcla los dos dispositivos. Hay que decirlo en el informe o repetir las capturas con un solo nodo.

### Cambio de alcance y nivel 0/1 en el ot-lab (22:00–22:15 UTC)
- El PF pasa a ser individual (Luis) y se hace sobre el ot-lab, con LoRaWAN real (ver `PLAN_PF.md`). Ya no se usan el Controllino ni el PLC 14.
- `otlab/server.json` está desplegado en `ot-lab/modbus/server.json`; el anterior quedó como `server.json.antes_pf`.
  - Se confirmó el desfase de la imagen: la clave «1» es la dirección 0 (presión inicial leída: 500).
- **OpenPLC** (ver `otlab/openplc_web.py`):
  - Slave Device `EB01_campo`, TCP, 172.28.0.30:5020: Coils start 0 size 2 → `%QX100.0–.1`; HR-Read start 0 size 4 → `%IW100–103`; DI, IR y HR-Write en 0.
  - `otlab/bombeo.st` compilado sin errores («Compilation finished successfully») y PLC en marcha.
- **Prueba de protección** (`otlab/prueba_proteccion.sh`, 22:08:42–22:08:57 UTC):
  | Paso | Resultado |
  |---|---|
  | Reposo | HR0-5 = [500, 0, 0, 0, 0, 0] |
  | Marcha | bomba = 1 |
  | Presión 900 | disparo: bomba = 0, alarma = 1, baliza = 1 |
  | Rearme a 900 y a 750 | sigue la alarma |
  | FC6 HR4 = 1 con la alarma | se acepta a nivel Modbus, pero la lógica la ignora |
  | Presión 600 + rearme | alarma = 0 |
  | FC6 HR4 = 1 | bomba = 1 |
  | Paro local | bomba = 0 |
- OPC UA: en `ot-lab/opcua/modelo.json` y `server.py` el host del Modbus pasó de 192.168.1.11 a **172.28.0.10**, y se reconstruyó opcua-py. **Falta comprobar** que `Bombeo.*` lee de OpenPLC.

---

## 2026-12-15 · OPC UA, Node-RED y Odoo con el PLC virtual

- Arrancados `modbus-sim`, `openplc`, `opcua-py`, `node-red`, `tab-broker` y la pila `l11` de Odoo (base `banco`; equipos B-101 = 1 y TR-01 = 2).
- **OpenPLC arranca detenido** después de reiniciar el contenedor; se puso en marcha con Start PLC.
  - Mientras estuvo detenido, `Bombeo.*` en OPC UA daba **0 con calidad Good** (14:26:09 UTC). Es el comportamiento conocido de opcua-py ante un PLC caído.
- **OPC UA** (`otlab/leer_opcua.py`):
  - 14:30:35 UTC: Presion 640, BombaMarcha 1, Bomba 1, Alarma 0.
  - Con presión 900, a las 14:30:40: Presion 900, Bomba 0, Alarma 1.
  - Todo UInt16 y Good. Escribir en `Bombeo.Bomba` da `BadNotWritable`.
- **Node-RED:** `planta/bombeo/presion` publica `{"cuentas":600,"bar":5.9}`, 650/6.4 y 700/6.8; `planta/bombeo/alarma` pasa de 0 a 1 en cada disparo.
- **Odoo:** había tres solicitudes del 2026-12-09 (banco virtual). La #2 (B-101) y la #3 (TR-01) seguían abiertas y bloqueaban R1/R2 por la antirrepetición. Luis las pasó a Repaired (capturas F5_01 y F5_001).
- **R1:**
  - Disparo con presión 880 a las 14:46:07 UTC.
  - Solicitud **#4** creada a las **14:46:18 UTC** (≈ 11 s): B-101, prioridad 3, «R1 sobrepresión 8.6 bar (880 cuentas)».
  - `planta/erp/solicitud`: `{"id":4,"equipo":"B-101","prioridad":"3","ts":"2026-12-15T14:46:18.512Z"}`.
- **Antirrepetición:** con la #4 abierta, los disparos de las 14:47:16 (900) y las 15:00:13 UTC (870) **no crearon otra**.
- **Después de cerrar la #4:** Luis la pasó a Reparado; disparo (870) a las 15:04:21 UTC → solicitud **#5** a las **15:04:32 UTC** (≈ 11 s): B-101, prioridad 3, «R1 sobrepresión 8.5 bar».

### Tráfico (fase G), capturas en `evidencias/pcap/`
Resumen con `otlab/resumen_pcap.sh`.

| Archivo | Frontera | Lo medido |
|---|---|---|
| `G1_modbus5020_openplc_campo.pcap` | N1 → N0 | 15:14:31–15:14:55 UTC. OpenPLC (.10) → modbus-sim (.30:5020): 237 FC3 + 237 FC15 en 24 s, ≈ 10 por segundo cada uno (ciclo de 100 ms). |
| `G2_modbus502_plc_scada.pcap` | N2 → N1 | opcua-py (.21) → OpenPLC (.10:502): 96 FC3 en 23 s (4/s, una lectura por variable y segundo). FC6 HR4 = 1 desde 172.28.0.2 a las 15:14:39.728, eco a las 15:14:39.796. |
| `G3_opcua_None_opcuapy.pcap` | N2 | Node-RED (.52) ↔ opcua-py: Read 631/634 y Publish 826/829. Sesión asyncua: HEL/OPN/Read/Write/CLO. Valores legibles (Presion = 650). |
| `G4_mqtt1883_nodered.pcap` | N2 → broker | 4 PUBLISH (tipo 3) de 192.168.1.203 a 192.168.1.50, `planta/bombeo/presion`, en claro. |
| `G5_opcua_Basic256Sha256_oplc.pcap` | N2 cifrado | asyncua → opc-plc (.20:50000): primero un canal **None** (GetEndpoints 428/431); luego un canal **Basic256Sha256 SignAndEncrypt** con 23 MSG por sentido, sin servicio decodificable. Solo queda en claro la URI de la política. |

### Seguridad (fase H): Conpot 172.28.0.90
- La plantilla `default` escucha Modbus en el **5020** y S7 en el **10201**; se publican en el host como 10502 y 10102.
- **nmap** (`evidencias/H1_nmap_reconocimiento.txt`): 8 hosts activos en 172.28.0.0/24. Conpot aparece como un equipo más, con 5020 y 10201 abiertos.
  - `modbus-discover` y `s7-info` no corren en puertos no estándar. A través de socat (502 → 5020 y 102 → 10201) dan «Script execution failed» (`H1_nmap_scripts_conpot.txt`). Queda sin la huella S7.
- **Ataque** (`otlab/attack_modbus.py`; salida en `H2_ataque_terminal2.txt`) a las 15:23:39 UTC:
  - FC06 HR0 = 1234 → excepción **134** (0x86), código 2.
  - FC03 → excepción **131** (0x83), código 2.
  - FC03 con unidad 255 → código 4.
- **Log de Conpot** (`H2_conpot_log_terminal1.txt`): `Modbus traffic from 172.28.0.2: {'request': b'0001000000060106000004d2', 'slave_id': 1, 'function_code': 6, 'response': b'8602'}`. Es la misma transacción vista desde los dos lados (correlación IDS), además de las conexiones S7 y Modbus del escaneo nmap.
- Repetido para la captura `H2_01_ataque_y_log_conpot.png`: ataque a las 16:35:53.790 UTC; el log registra FC6 `…0106000004d2` → `8602` a las 16:35:53,883 (93 ms después) y FC3 → `8302`.
  - Respuesta al reto: Conpot trata **igual** la lectura y la escritura. Las dos reciben la excepción de dirección ilegal (código 2), porque la plantilla `default` no define HR para la unidad 1. Las dos quedan registradas con IP, función y bytes.

### LoRaWAN
- La IP del PC cambió a **10.24.162.102**; se configuró `lns 10.24.162.102` (COM17).
- El LoPy reporta **«sin red WiFi»**: recibe tramas (ok = 12) pero no puede reenviarlas. Activar RTS no lo reinicia.
- Tras pulsar reset (16:38:58 UTC): el gateway (COM17) entra en «Red abierta UCUENCA» con IP 10.26.22.243 y reenvía a 10.24.162.102:1700; el sniffer (COM18) toma 10.26.22.242. Llegan a ChirpStack `luis-heltec1` y `luis-heltec2`, cada ~39 s.
- **G6** (`G6_udp1700_lopy_bridge.pcap`, 16:42:31–16:43:56 UTC): 6 PUSH_DATA / 6 PUSH_ACK y 15 PULL_DATA / 15 PULL_ACK. El origen aparece como 192.168.1.1 por el NAT de Docker Desktop.

### R2 (tanque) con la Heltec 1 (16:55–17:35 UTC)
- Firmware de las dos Heltec (`Practica LoraWAN/NodoHeltecL10*`): nuevos comandos de consola `nivel <0-100>`, `temp <°C>` y `libre` para forzar la alarma. Compilan las dos; se grabó solo la Heltec 1 (MAC 3c:0f:02:e7:47:a8, COM6). La Heltec 2 estaba apagada.
- Odoo ya tenía la **#6** (15:58:25 UTC, «TR-01 · R2 temperatura · 30.2 °C», prioridad 2). La creó sola la Heltec 1, cuyo paseo aleatorio pasó de 30 °C: es un disparo real de R2.
- **Unión:** tras grabar, los intentos 1–6 dieron `-1116`. Solo el 1.º (17:02:44) llegó a ChirpStack: el gateway oye un único canal y la Heltec reparte los JoinRequest entre los 8 de la sub-banda 2. Se unió hacia las 17:08 UTC.
- **F3:** ChirpStack y el monitor serie dan los mismos valores.

  | FCnt | Monitor serie (hex) | ChirpStack `data` | `object` |
  |---|---|---|---|
  | 2 | `1400F503B66B217449` | `FAD1A7ZrIXRJ` | 24.5 °C, 95.0 %, alarma_nivel true |
  | 3 | `1400F203B66B217470` | `FADyA7ZrIXRw` | 24.2 °C, 95.0 %, true |
  | 4 | `1400F403B66B217497` | `FAD0A7ZrIXSX` | 24.4 °C, 95.0 %, true |

  RSSI de −38 a −47 dBm, SNR de 9,5 a 14 dB, SF10 a 903,9 MHz y un uplink cada ~39 s.
- **`nivel 95`** enviado a las 17:08:11 UTC.
  - Del FCnt 2 al 22, con la #6 abierta, Node-RED publica `planta/lorawan/alarma {"nivel":true}` y **no** crea solicitud: el tablero dice «TR-01: ya hay 1 solicitud(es) abierta(s) -> no se duplica».
- **Luis pasa la #6 a Reparado:** en el siguiente uplink, a las **17:23:16 UTC**, se crea la **#7** («TR-01 · R2 nivel · 95 %», prioridad 2). `planta/erp/solicitud`: `{"id":7,"equipo":"TR-01","motivo":"R2 nivel 95 % fuera de [20, 90]","prioridad":"2","ts":"2026-12-15T17:23:16.878Z"}`.
- `libre` enviado a las 17:35:11 UTC: el nodo vuelve al paseo aleatorio. La **#7 sigue abierta**.

### F6: corte del enlace PLC → SCADA (`otlab/prueba_f6.ps1`; registro en `evidencias/F6_prueba_corte_scada.txt`)
- Se saca de la red a opcua-py (pasarela N1 → N2). El PLC sigue leyendo y escribiendo su campo en modbus-sim. «Desconectar el Ethernet del PLC» entero no sirve en el ot-lab, porque el OpenPLC también perdería su campo simulado.
- 1.er intento (17:25:55 UTC) inválido: el script pasaba mal las órdenes de una sola palabra y la bomba no arrancó. Se corrigió; solo se registró que la baliza se encendió a 900 con el enlace cortado.
- **2.º intento:**

  | Hora UTC | Paso | PLC HR0–5 y campo |
  |---|---|---|
  | 17:31:32 | Presión 600 y marcha | `[600,1,0,0,1,0]`, bomba (R0) = 1 |
  | 17:31:37 | opcua-py fuera de la red | tablero: «SIN DATOS» en EB-01 (captura F6_01, antigüedad 20 s) |
  | 17:31:57 | Presión de campo a 900 durante el corte | `[900,0,0,0,0,1]`, bomba (R0) = 0, baliza (R1) = 1 |
  | 17:33:07 | opcua-py reconectado (172.28.0.21) | el PLC sigue en `[900,0,0,0,0,1]` |
  | 17:33:23–30 | Presión 600 y rearme | `[600,0,0,0,0,0]` |

- La protección actuó en el PLC sin red: la bomba paró ~20 s después del corte.
- Con la #5 (B-101) abierta, R1 no creó un duplicado.
- **Observación:** Node-RED reintenta la sesión OPC UA cada ~15 s (registros de 17:33:06 y 17:33:21). El tablero volvió justo cuando el script rearmaba, por eso **F6_02 muestra el estado ya rearmado** (bomba parada, alarma normal) y no el disparo. El script ya espera 45 s antes del rearme; conviene repetirlo para la captura del disparo.
- **3.er intento** (`evidencias/F6_prueba_corte_scada_2.txt`):
  - 17:45:22 marcha (`[600,1,0,0,1,0]`, R0 = 1);
  - 17:45:27 corte;
  - 17:45:47 presión de campo a 900 → `[900,0,0,0,0,1]`, R0 = 0, R1 = 1;
  - 17:46:57 reconexión, Node-RED recupera la sesión hacia las 17:47:06;
  - 17:47:43 rearme → `[600,0,0,0,0,0]`.

  El tablero mostró el disparo durante ~37 s, entre las 17:47:06 y las 17:47:43.
- 4.º intento (17:53, `…_3.txt`): mismo resultado; la captura no se guardó.
- **5.º intento** (`evidencias/F6_prueba_corte_scada_4.txt`, con `mosquitto_sub planta/bombeo/#`):

  | Hora UTC | Evento |
  |---|---|
  | 17:59:25 | `bomba 1` |
  | 17:59:28 | corte |
  | 17:59:48 | presión de campo 900: PLC `[900,0,0,0,0,1]` |
  | 18:00:58 | reconexión |
  | **18:01:07** | Node-RED publica `presion {"cuentas":900,"bar":8.8}`, `bomba 0` y `alarma 1` |
  | 18:01:43 | rearme |
  | 18:01:45 / 18:01:48 | `presion 600` y `alarma 0` |

  - Durante el corte Node-RED no publicó nada de la bomba: no hay datos falsos, solo el aviso «SIN DATOS».
  - **F6_02** (`F6_02_reconexion_bomba_protegida.png`, 18:01:20 UTC): 8,8 bar, bomba parada, «⚠ ALARMA (protección del PLC)», 1 s · Good y «B-101: ya hay 1 solicitud(es) abierta(s) -> no se duplica».
- Renombradas:
  - `F6_02 .png` → `F5_08_tablero_tanque_no_duplica.png` (17:25 UTC, «TR-01 … no se duplica»);
  - `F6_02..png` → `F6_02b_tras_rearme.png`.

### F2 en UaExpert (18:04–18:10 UTC)
- UaExpert conectado a `opc.tcp://localhost:4840/lab/` con seguridad None y usuario anónimo; suscripción con un muestreo revisado de 500 ms.
- **Latencia:** `campo.py presion 700` escrito en modbus-sim a las **18:06:12.356 UTC**; en UaExpert, `Bombeo.Presion` = 700, Good, SourceTimestamp **18:06:12.522**. Diferencia: **0,166 s**, menos de 2 s.
  - En el peor caso, el ciclo de OpenPLC (100 ms) más la lectura de opcua-py (1 s) dan unos 1,1 s.
- **Escritura** de `Bombeo.Bomba` desde UaExpert a las 18:10:19.183: `BadNotWritable`.
- Capturas: `F2_01.png` (árbol y DAV), `F2_02.png` (árbol), `F2_03.png` (atributos de Presion) y `F2_04.png` (700, Good, BadNotWritable).
- `campo.py presion` ahora imprime la hora UTC de la escritura con milisegundos.

### F3: capturas (20:20–20:30 UTC)
- Abrir o cerrar el Arduino IDE reinicia la Heltec (DTR/RTS), y cada reinicio obliga a unirse de nuevo. Para leer la consola sin reiniciarla se usa `heltec_consola.py` (DTR y RTS inactivos).
- Unión: JoinRequest a las 20:20:11 y 20:20:36 → JoinAccept; nuevo reinicio por el IDE a las ~20:22; luego `-1116` en los intentos 2–5 y **JoinAccept OK a las 20:26:50 UTC** (intento 6, DevAddr 0077295E).
- **FCnt 3, el mismo uplink en los tres eslabones:**
  - monitor serie a las 20:28:53: `TX,3,…,24.0,57.8,0,0,1797366531,1000F002426B21A303`;
  - ChirpStack: `Data 1000f002426b21a303` y `object` {temperatura 24, nivel 57.8, alarmas false, ts_iso 20:28:51Z}, RSSI −46, SNR 13.8, 903,9 MHz, SF10;
  - `mosquitto_sub`: el mismo `data` (`EADwAkJrIaMD`) y el mismo `object`.
- **Observación:** ChirpStack registra `log UPLINK_CODEC ERROR` en los FCnt 1 sin datos (20:21:27 y 20:27:32). Son las tramas vacías con respuestas MAC (avería 8); el decodificador espera 9 B.
- `F3_02.png` resultó ser la vista de Odoo con la #6 y la #5 abiertas: renombrada a `F5_08b_odoo_6_y_5_abiertas.png`.

### F0, F1 y Node-RED (20:35–21:03 UTC)
- F3_01 recapturada: gateway *Online*, *Last seen* 15:45:51 local (`F3_01_gateway_online.png`).
- F0_02 (MQTT «connected») y F0_03 (Odoo y ChirpStack) bien.
  - F0_01 sin `opcua-explorer`, que estaba parado desde hacía 6 días. Se arrancó con `docker start opcua-explorer` (:8600) y opcua-py siguió funcionando. Falta repetir la captura.
- El contenedor auxiliar `campo-pf` se paró solo (`sleep 7200`). Se recreó con `sleep infinity`.
- **F1_01:** lectura FC3 de HR 0–5 = `[700,0,0,0,0,0]`; presión 750 escrita a las 20:48:28.900 UTC; nueva lectura `[750,0,0,0,0,0]`.
- Las capturas fallidas se movieron a `evidencias/descartadas/`.
- **Node-RED:** los comentarios de la pestaña «Supervisión» aún describían el diseño anterior («Controllino…» y «RN2903 → HT-M7603»).
  - Se cambiaron en `generar_flows.py` (modbus-sim → OpenPLC → opcua-py; Heltec V3 → LoPy4), junto con el comentario del límite de 210 s, que ahora usa el periodo real de ~39 s.
  - Se regeneró `flows.json` (66 nodos; solo cambian esos textos) y se desplegó por la API de administración (v2, tipo «nodes») a las 21:00:03 UTC.
  - Comprobado: `presion 760` → `planta/bombeo/presion {"cuentas":760,"bar":7.4}`.

### F4_08 y F5_11 (21:19–21:24 UTC)
- **F4_08:** último uplink de la Heltec 1 a las 21:19:26 UTC; Luis la desconecta a las 21:20:05. El tablero muestra TR-01 «SIN DATOS» con la antigüedad en 3,6 min (~216 s, límite de 210 s). La bomba sigue «actualizado».
- **F5_11, primer intento:** por error se cerró la #7 (TR-01) en vez de la #5. El disparo (880 a las 21:21:07) publicó `alarma 1` y **no** creó solicitud, porque la #5 seguía abierta: antirrepetición correcta. Rearme a las 21:21:55.
- **F5_11:** con la #5 en Reparado, presión 880 a las **21:23:21.928 UTC** → `planta/erp/solicitud {"id":8,"equipo":"B-101","motivo":"R1 sobrepresión 8.6 bar (880 cuentas)","prioridad":"3","ts":"2026-12-15T21:23:32.643Z"}`, es decir **10,7 s** después. Rearme a las 21:24:11.
- Estado de Odoo: #8 (B-101) abierta; #5, #6 y #7 en Reparado.

- Capturas revisadas:
  - `F0_01_docker_ps.png` (16:08 local, con opcua-explorer);
  - `F4_01_supervision.png` (OPC UA y MQTT conectados, comentarios nuevos; sustituye a la del 12-14);
  - `F4_08_sin_datos_tanque.png`;
  - `F5_12_odoo_B101_una_abierta.png`;
  - `F5_13_tablero_creada_8.png` («creada la solicitud #8»).

### Tablas PF.7 y PF.8 (21:45–22:10 UTC; ver `TABLAS_PF.md`)
- **PF.7 bomba** (`otlab/pf7_bomba.ps1`, `evidencias/PF7_bomba_registro.txt`):

  | Presión | Escrita en campo | SourceTimestamp en UaExpert | MQTT |
  |---|---|---|---|
  | 400 | 21:52:41.442 | 21:52:42.261 (+0,82 s) | 21:52:42.431 |
  | 800 | 21:53:45.874 | 21:53:46.404 (+0,53 s) | 21:53:46.426 |

  - PLC 400 y 800; tablero 3,9 y 7,8 bar.
  - Una serie previa (21:47–21:48) dio lo mismo (`…_1.txt`).
  - Dos capturas tenían la aguja del tablero sin redibujar (ventana sin foco): están en `descartadas/`.
- **PF.7 tanque**, FCnt 35:
  - nodo `TX,35`: 24.4 °C, 55.0 %, `1000F402266B21B99F`, ts 22:05:19;
  - ChirpStack: nsTime 22:05:20.011, publicado a las 22:05:20.232, el mismo `data` y `object`, RSSI −27, SNR 9.8;
  - Node-RED `planta/lorawan/*` a las 22:05:20.233;
  - tablero FCnt 35, 55.0 %, 24.4 °C.
  - Capturas: `PF7_tanque_serie.png`, `PF7_tanque_chirpstack.png`, `PF7_tanque_tablero.jpeg`.
  - La Heltec 1 se volvió a unir (DevAddr 00efdcc9) y se conectó por USB sin reiniciarse.
- `TABLAS_PF.md`:
  - PF.7 (a) bomba, (b) tanque, (c) Odoo R1/R2 y (d) fallos;
  - PF.8, pirámide por niveles IEC 62264-1 con IP, puerto y protocolo.

### F5_11 y guía de Claudia (22:23–22:35 UTC)
- Guía de Claudia reescrita para el ot-lab con LoRaWAN real (commit `df65b51`).
- **F5_11:**
  - Primer intento: #8 en Reparado; disparo (880) a las 22:23:48.625 → **#9** a las 22:23:59. La terminal capturada era la del tópico `event/up`, no la de `planta/erp/solicitud` (`descartadas/F5_11_descartada_topico_up.png`). Los comandos de campo quedaron en `F5_11a_campo_disparo_sol9.png`.
  - Segundo intento: con la #9 aún abierta, el disparo de las 22:28:05.642 **no** creó solicitud (antirrepetición correcta).
  - Tercer intento: #9 en Reparado; presión 880 a las **22:29:06.794 UTC** → `planta/erp/solicitud {"id":10,"equipo":"B-101","motivo":"R1 sobrepresión 8.6 bar (880 cuentas)","prioridad":"3","ts":"2026-12-15T22:29:17.407Z"}` (**10,6 s**). Rearme a las 22:29:22.822. Captura `F5_11_mqtt_erp_solicitud.png`.
- Estado de Odoo al cerrar: **#10 (B-101) abierta**; #1–#9 en Reparado.
- Se detuvieron todas las pilas (`docker compose stop`).

## 2026-12-16 · Tablero dinámico (20:35–21:20 UTC)
- **Tablero nuevo** (`generar_flows.py`), en la misma página «Planta»:
  - grupo «Cadena de datos (en vivo)»: eslabones N0–N4 en verde, ámbar o rojo, enlaces animados, cuenta atrás de R1 y última solicitud;
  - tendencia de presión (10 min) con disparo y rearme; tendencia de nivel y temperatura (2 h), un punto por uplink;
  - temperatura como indicador de aguja; historial de los 8 últimos eventos de gestión.
  - Contrato sin cambios. Los estados OPC UA y MQTT salen de nodos `status`; lo compartido entre pestañas va en el contexto global (`pf_odoo_cfg`, `pf_ultima_sol`).
- **Arranque:** Docker Desktop estaba cerrado. `docker start` de las pilas; el programa de OpenPLC no arranca solo (502 rechazado) → `openplc_web.py start` (antes `pip install requests` en campo-pf).
- **Radio:** la Heltec 2 hizo 30 intentos de join con `-1116` porque el gateway seguía apuntando a la IP del día anterior. IP de hoy 10.24.161.213 → `lns 10.24.161.213` y unión a las 20:59:26. La primera trama llevó `ts_nodo` desde el arranque (armada antes de sincronizar la hora); desde FCnt 5, hora de red.
  - La segunda LoPy4 (COM18) estaba reenviando como gateway: `lns off`.
  - La Heltec 2 tiene el firmware anterior, sin `nivel`/`temp`/`libre`. Se apagó y se usó la Heltec 1 (`3C0F02FFFEE747A8`, join 21:10:28). Con las dos encendidas, TR-01 mezcla sus datos.
- **Pruebas en el tablero nuevo:**
  - R1: presión 880 a las 21:04:32.155 → alarma; a las 21:04:44 «B-101: ya hay 1 abierta -> no se duplica» (la #10). Rearme: `[600,0,0,0,0,0]`.
  - R2: `nivel 95` a las 21:18:20 → FCnt 12 (21:18:33) con ALM_N → **#11 (TR-01)** creada a las 21:18:32; FCnt 13 sin duplicado. `libre` a las 21:19:34.
- Estado de Odoo: **#10 (B-101) y #11 (TR-01) abiertas**.

## 2026-12-17 · Presentación 3D en vivo y scripts de prueba (14:28–15:21 UTC)
- IP del PC: 10.24.161.242 → `lns 10.24.161.242`. La Heltec 1 se unió a las 14:32:29 (DevAddr 01539922). La Heltec 2 (COM14) estaba enchufada sin unirse.
- Presentación 3D (`presentacion/`, gemelo digital) probada con datos reales vía `/pf/estado`.
- R1: #10 en Reparado; presión 880 a las 15:05:07.922 → **#12 (B-101)** a las 15:05:20.288 (12,4 s). Rearme a las 15:05:55.
- R2: `nivel 95` a las 15:09:30; FCnt 57 con ALM_N → **#13 (TR-01)** a las 15:10:07.841; FCnt 58 y 59 sin duplicar. `libre` a las 15:11:50.
- Scripts nuevos: `otlab/prueba_r1_bomba.ps1` y `otlab/prueba_r2_tanque.ps1`. Probados con la #12 y la #13 abiertas: los dos muestran «no se duplica» (R1 a las 15:18:39; R2 con FCnt 72 a las 15:20:37).
- Estado de Odoo: **#12 y #13 abiertas**.

### Pendiente
- Decodificador: devolver `{}` si la trama llega vacía (opcional) o explicarlo en el informe.
- F2_03 (opcional): atributos de Presion mostrando DataType y AccessLevel.
- Preparar la pregunta oral de F6 y ensayar el recorrido F0–F6 una vez.
- Cerrar la #12 y la #13 antes de la demostración, para que el docente vea la creación.
- En la demo: arrancar el programa de OpenPLC y dar `lns <IP>` al gateway; solo la Heltec 1 encendida.
- Ignition (opcional).
- La AppKey de la Heltec 1 se escribió en el chat el 2026-12-11. Generar una nueva antes de la entrega.
- Grabar el firmware nuevo en la Heltec 2 cuando se use (ya compila).
