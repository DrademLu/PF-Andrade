# Pruebas en el banco físico: lista de comprobación

Esta lista sirve para el día del banco. Cada prueba indica qué hacer, qué resultado esperar y qué anotar o capturar. El orden es el de las fases. La columna **Virtual** dice si la prueba ya salió bien en el banco virtual 3D: así, si algo falla en el banco real, se sabe si el problema está en el hardware o en el código.

Anota cada resultado (✔ / ✘, valor leído y hora) en la columna **Real**. Esas notas alimentan las Tablas PF.7 y PF.8 del informe.

> Antes de empezar: haz el **arranque de la guía** (§2 de `GUIA_PF_Claudia.md`) y revisa la lista del §10. Ten Wireshark capturando en el adaptador del banco desde el principio: así no hace falta repetir nada.

---

## P0 · Entorno y red (≈ 15 min)

| # | Qué hacer | Esperado | Virtual | Real |
|---|---|---|---|---|
| 0.1 | `docker ps` | `tab-broker`, `node-red`, `opcua-py`, `opcua-explorer`, `l10-chirpstack`, `l10-gateway-bridge`, `l10-postgres`, `l10-redis` y `l11-odoo` (o el Odoo del Ing. Galo) en *Up* | ✔ | |
| 0.2 | `ipconfig` | El adaptador USB-Ethernet tiene **192.168.10.1** | — | |
| 0.3 | `ping 192.168.10.11` y `ping 192.168.10.70` | Responden el Controllino y la pasarela | — | |
| 0.4 | En Node-RED (http://localhost:1880), mirar el nodo MQTT | Muestra **connected** contra 192.168.1.50 | ✔ | |
| 0.5 | Abrir http://localhost:8089 y http://localhost:8069 | Se abren ChirpStack y Odoo | ✔ | |

**Captura:** `docker ps`, y Node-RED mostrando «connected». (Fila F0 de la hoja PF.9.)

---

## P1 · Controllino (≈ 30 min)

Preparación: carga el firmware `Controllino_Bombeo` y abre el monitor serie a 9600 baudios.

| # | Qué hacer | Esperado | Virtual | Real |
|---|---|---|---|---|
| 1.1 | Escribir `?` en el monitor serie | `IP 192.168.10.11`, presión, `orden 0`, `alarma 0` | ✔ | |
| 1.2 | Llevar P1 de un extremo al otro y repetir `?` | La presión recorre 0 → **más de 818** (si no supera 818, no se puede demostrar el disparo) | ✔ | mín: ___ máx: ___ |
| 1.3 | `mbpoll -m tcp -a 1 -r 1 -c 6 -t 4 192.168.10.11` | 6 valores; el primero sigue a P1 | ✔ | |
| 1.4 | Pulsar I16 | R0 se cierra; registros 1 = 1 y 4 = 1 | ✔ | |
| 1.5 | Pulsar I17 | R0 se abre; registros 1 = 0 y 4 = 0 | ✔ | |
| 1.6 | `mbpoll -m tcp -a 1 -r 5 -t 4 192.168.10.11 1` | **Se oye el relé R0**; registro 1 = 1 | ✔ | |
| 1.7 | Escribir el registro 0: `mbpoll ... -r 1 -t 4 192.168.10.11 5` | Excepción 02 (registro de solo lectura) | ✔ | |
| 1.8 | Con la bomba en marcha, subir P1 por encima de 818 | R0 se abre, **R1 (baliza) se cierra**, registro 5 = 1; en el monitor serie aparece «DISPARO» | ✔ | |
| 1.9 | Con la alarma activa, pulsar I16 | **No** arranca | ✔ | |
| 1.10 | Bajar P1 a ~750 y pulsar I18 | **No** rearma (histéresis) | ✔ | |
| 1.11 | Bajar P1 por debajo de 716 y pulsar I18 | Rearma: R1 se abre, registro 5 = 0 | ✔ | |
| 1.12 | **Desconectar el Ethernet** y repetir 1.4, 1.5 y 1.8 | Todo sigue funcionando (autonomía) | ✔ | |
| 1.13 | Reconectar el Ethernet y repetir 1.3 | Vuelve a responder | ✔ (tras corregir el firmware) | |

**Capturas:**
- mbpoll con dos valores distintos de P1;
- vídeo corto del relé con la escritura;
- disparo sin red (monitor serie);
- Wireshark con el filtro `mbtcp` (Paso 10).

(Fila F1 de la hoja PF.9.)

---

## P2 · OPC UA (≈ 30 min)

| # | Qué hacer | Esperado | Virtual | Real |
|---|---|---|---|---|
| 2.1 | En el Explorador (:8600), pestaña Editor, crear `Bombeo` con host 192.168.10.11 y pulsar «Guardar y reiniciar» | opcua-py arranca. Si **no** arranca, falta el parche del ot-lab | ✔ | |
| 2.2 | Pestaña Cliente: leer `Bombeo.Presion` y mover P1 | Cambia en menos de 2 s | ✔ | |
| 2.3 | UaExpert → `opc.tcp://localhost:4840/lab/` → Objects → Bombeo | Árbol con las 4 variables | ✔ (cliente Python) | |
| 2.4 | En Attributes de `Presion` | NodeId `ns=2;s=Bombeo.Presion`, UInt16, CurrentRead | ✔ | |
| 2.5 | Data Access View; mover P1 | Estado **Good** y valor cambiando | ✔ | |
| 2.6 | Escribir 1 en `Bombeo.Bomba` | **BadNotWritable**; el relé no se mueve | ✔ | |
| 2.7 | Desconectar el Ethernet del Controllino y esperar 30 s | El valor se queda **congelado**, el estado **sigue en Good** y la SourceTimestamp se detiene. Anotar cuánto tarda en notarse | ✔ | t: ___ |
| 2.8 | Reconectar | Se recupera en menos de 15 s | ✔ | t: ___ |

**Capturas:** las **4 de UaExpert** (árbol, atributos, Data Access View en Good, escritura) y la de 2.7 con la marca de tiempo detenida. (Fila F2 de la hoja PF.9.)

> Mientras opcua-py esté conectado, el Controllino solo atiende a un cliente. Para volver a usar mbpoll, primero `docker stop opcua-py`.

---

## P3 · LoRaWAN (≈ 45 min)

Preparación: **antena puesta antes de energizar**; carga el firmware `Nodo_Tanque_TR01` con su `credenciales.h` y abre el monitor serie a 115200 baudios.

| # | Qué hacer | Esperado | Virtual | Real |
|---|---|---|---|---|
| 3.1 | Configurar la web de la pasarela (servidor 192.168.10.1, canales 8–15 y 65) | En ChirpStack, *Gateways* la muestra **en línea** en menos de 1 min | ✔ (pasarela emulada) | |
| 3.2 | `docker logs l10-gateway-bridge --tail 20` | Aparecen `stats` cada 30 s | ✔ | |
| 3.3 | Monitor serie del nodo: arranque | `RN2903 1.0.x`, el DevEUI y «Canales activos: 8-15 y 65» | ✔ | |
| 3.4 | `?` | Hora con fuente **rtc** o **sw**, nunca `arranque`. Si dice `arranque`, usar `hora <unix>` | ✔ (DS3231 emulado) | fuente: ___ |
| 3.5 | `?` con P2 al mínimo y al máximo | El nivel va de 0 a ~100 % y el valor crudo de I0.7 llega a ~4095. Si llega a ~2047, cambiar `ADC_MAX` | ✔ | crudo máx: ___ |
| 3.6 | Esperar la unión | `accepted` y una DevAddr; en ChirpStack, *Events* muestra un `join` | ✔ (5,6 s) | DevAddr: ___ |
| 3.7 | Esperar el primer ascendente (máx. 70 s) | Línea `TX,...,mac_tx_ok`; en ChirpStack, *Events* muestra `up` con su `object` | ✔ | |
| 3.8 | `docker exec tab-broker mosquitto_sub -h localhost -t 'application/+/device/+/event/up' -v` | El mismo mensaje, con `object.nivel` igual al del monitor serie | ✔ | nivel: ___ |
| 3.9 | Mover P2 por debajo del 20 % y esperar un ascendente | `alarma_nivel: true` | ✔ | |
| 3.10 | `temp 35` y esperar | `alarma_temp: true`; luego volver con `temp 22` | ✔ (código) | |

Si falla la unión:
- **No aparece ninguna trama** en ChirpStack: revisar la sub-banda de la pasarela, el cortafuegos y el UDP 1700.
- **Aparece y la rechaza:** revisar la AppKey y que el perfil tenga `us915_1`, 1.0.2 y B.
- **«DevNonce already used»:** usar *Flush OTAA device-nonces*.
- **Ninguna de las anteriores lo resuelve:** plan B, una Heltec (avisar al docente).

**Capturas:**
- la pasarela en línea;
- los eventos `join` y `up` (con el `object`);
- `mosquitto_sub`;
- el monitor serie.

(Fila F3 de la hoja PF.9.)

### P3-B · Si el gateway es el LoPy4 de un canal (guía §5.4)

En la columna **Virtual**, «Heltec» significa que la prueba ya salió bien en el banco físico con una Heltec, no con el TR-01. Ver `BITACORA.md`.

| # | Qué hacer | Esperado | Virtual | Real |
|---|---|---|---|---|
| 3B.1 | `ipconfig`, y en la consola del LoPy: `lns <IP del PC>` y `status` | `server <IP> -> <IP>:1700`; `rx 903.900 MHz SF10 BW125 iq=0` | Heltec ✔ | IP PC: ___ |
| 3B.2 | `docker logs l10-gateway-bridge --tail 20` | `stats` del EUI `30aea4fffe50578c` cada ~30 s | Heltec ✔ | |
| 3B.3 | Nodo TR-01 con `CANAL_UNICO 8`: arranque | `Canal activo: solo 8 (903.9 MHz), DR0 fijo, ADR off` | — | |
| 3B.4 | Esperar la unión (pueden ser varios minutos) | En la consola del LoPy: `GW-RX … JoinReq <DevEUI>` y `GW-TX 923.300 MHz SF10 BW500 … sent (error 0 us) \| JoinAccept`; el nodo dice `accepted` | Heltec ✔ | t unión: ___ |
| 3B.5 | Varios ascendentes seguidos | `GW-RX 903.900 MHz SF10` con fCnt consecutivos; anotar RSSI y SNR | Heltec ✔ (45 seguidas) | RSSI/SNR: ___ |
| 3B.6 | Respuestas MAC con SF10 | Ningún envío bloqueado por longitud (el límite con DR0 es de 11 B) | Heltec ✔ (tras el arreglo) | |

Si la unión falla con `-1116` aunque el LoPy diga `sent (error 0 us)`, el JoinAccept sale bien y el problema es la ventana de recepción del nodo (bitácora, 2026-12-11).

---

## P4 · Node-RED (≈ 20 min)

| # | Qué hacer | Esperado | Virtual | Real |
|---|---|---|---|---|
| 4.1 | Abrir http://localhost:1880/ui | La página «Planta» con los grupos EB-01, TR-01 y Odoo | ✔ | |
| 4.2 | Mover P1 | La presión del tablero cambia en ~1 s; la antigüedad de la bomba vuelve a ~1 s | ✔ | |
| 4.3 | Esperar un ascendente | El nivel cambia; la antigüedad del tanque vuelve a pocos segundos (se calcula con `ts_nodo`) | ✔ | |
| 4.4 | `docker exec tab-broker mosquitto_sub -h localhost -t 'planta/#' -v` | Llegan `planta/bombeo/...` y `planta/lorawan/...` | ✔ | |
| 4.5 | Desconectar el Controllino | «⛔ SIN DATOS» en EB-01 a los ~5 s, aunque el estado siga en Good | ✔ | t: ___ |
| 4.6 | Apagar el nodo del tanque | «⛔ SIN DATOS» en TR-01 a los ~210 s | (no probado) | t: ___ |

**Capturas:** el tablero con las dos antigüedades, el tablero con «sin datos», las dos pestañas del editor y `mosquitto_sub`. Exportar los flujos. (Fila F4 de la hoja PF.9.)

---

## P5 · Odoo (≈ 30 min)

Preparación: dejar Mantenimiento abierto en el navegador para hacer capturas antes y después de cada ensayo.

| # | Qué hacer | Esperado | Virtual | Real |
|---|---|---|---|---|
| 5.1 | En Node-RED, pestaña Gestión, pulsar el botón «Paso 33: prueba» | Aparece una solicitud para TR-01; el tablero muestra «#id». Después, **cerrarla** (moverla a Repaired) | ✔ | id: ___ |
| 5.2 | Llevar P2 por debajo del 20 % | Una solicitud **TR-01, prioridad 2** | ✔ | id: ___ |
| 5.3 | Mantener la alarma 3 ascendentes | **No** se crea otra; el tablero dice «no se duplica» | ✔ | |
| 5.4 | P1 por encima de 818 y esperar más de 10 s | Una solicitud **B-101, prioridad 3**, con la presión | ✔ | id: ___ |
| 5.5 | Mover la solicitud de TR-01 a Repaired, con la alarma todavía activa | Con el siguiente ascendente se crea **una nueva** | ✔ | id: ___ |
| 5.6 | `mosquitto_sub -t planta/erp/solicitud` | Un mensaje por cada solicitud creada | ✔ | |

Al terminar, volver P1 y P2 a valores normales y rearmar con I18.

**Capturas:** el tablero de Mantenimiento antes y después de cada ensayo, y una solicitud abierta mostrando sus campos. Opcional: la llamada JSON-RPC en Wireshark. (Fila F5 de la hoja PF.9.)

---

## P6 · Extremo a extremo (≈ 30 min)

1. **Tabla PF.7, bomba:** con P1 en dos posiciones, anotar el valor en **mbpoll**, **UaExpert** y el **tablero**.
2. **Tabla PF.7, tanque:** mover P2 y, tras un ascendente, anotar el valor en **ChirpStack**, **mosquitto_sub** y el **tablero**.
3. **Fallo provocado:**
   - Con todo en marcha, desconectar el Ethernet del Controllino. Anotar qué muestran UaExpert, el tablero y Odoo, y comprobar que la bomba sigue protegida (prueba 1.8 sin red).
   - Repetir apagando el nodo del tanque.
4. **Demostración de la Tabla PF.11:** ensayarla completa en este orden:
   1. dato de la bomba;
   2. solicitud sin duplicados;
   3. dato del tanque;
   4. UaExpert en Good;
   5. pirámide de memoria;
   6. fallo provocado.

(Fila F6 y última fila de la hoja PF.9.)

---

## Si algo falla

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| mbpoll no conecta | opcua-py está ocupando la conexión; o falla la IP o el cable | `docker stop opcua-py`; revisar `?` en el monitor serie del Controllino |
| opcua-py se reinicia en bucle | Falta el parche del ot-lab | `git apply` del parche, `docker compose up -d --build opcua-explorer` y volver a «Guardar y reiniciar» |
| La pasarela no aparece en línea | Cortafuegos, IP del servidor o falta el override de la pila l10 | `docker logs l10-gateway-bridge`; abrir el UDP 1700 |
| Join con `denied` o sin respuesta | Sub-banda, AppKey o perfil | Revisar la tabla de P3 |
| La antigüedad del tanque sale enorme o negativa | `ts_nodo` sin hora válida | `hora <unix>` en el nodo |
| No se crean solicitudes | Falta `odoo_credenciales.json`, los ids de equipo no coinciden o hay otra base | Mirar el estado del nodo «guardar credenciales» y el panel de depuración de Node-RED |
