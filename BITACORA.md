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

### Pendiente
- Probar el **nodo TR-01 (PLC 14 + RN2903)** con `CANAL_UNICO 8`. Vigilar si el RN2903 tiene el mismo límite de 11 B con respuestas MAC.
- Tablero de Node-RED (F4) con los datos de la radio.
- La unión de las Heltec todavía falla en algunos intentos aunque el JoinAccept sale bien. Probar `scanGuardA = 100` si molesta.
- La AppKey de la Heltec 1 se escribió en el chat el 2026-12-11. Generar una nueva antes de la entrega.
