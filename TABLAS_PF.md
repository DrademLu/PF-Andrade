# Tablas PF.7 y PF.8 · borrador para el informe

Todos los valores están medidos por Luis en su PC el 2026-12-15, con los contenedores del ot-lab y el enlace LoRaWAN real (Heltec V3 + gateway LoPy4). Horas en UTC; la hora local es UTC − 5. Cada fila remite a su evidencia en `evidencias/` y al registro en `BITACORA.md`.

---

## Tabla PF.7 · Trazabilidad extremo a extremo

### a) Bomba EB-01: un mismo valor de presión en cada eslabón
Conversión: bar = cuentas × 10 / 1023 (redondeado a 0,1).

| Posición | Campo (modbus-sim, escritura) | PLC (OpenPLC HR0, FC3) | OPC UA (UaExpert `Bombeo.Presion`) | MQTT `planta/bombeo/presion` | Tablero `/ui` | Evidencia |
|---|---|---|---|---|---|---|
| 1 | 400, a las 21:52:41.442 | 400 (`[400,0,0,0,0,0]`) | 400, UInt16, SourceTimestamp 21:52:42.261 (**+0,82 s**) | `{"cuentas":400,"bar":3.9}` a las 21:52:42.431 (+0,99 s) | 3,9 bar, «1 s · Good» | `PF7_bomba_400.png`, `PF7_bomba_registro.txt` |
| 2 | 800, a las 21:53:45.874 | 800 (`[800,0,0,0,0,0]`) | 800, UInt16, SourceTimestamp 21:53:46.404 (**+0,53 s**) | `{"cuentas":800,"bar":7.8}` a las 21:53:46.426 (+0,55 s) | 7,8 bar, «1 s · Good» | `PF7_bomba_800.png` |

Notas:
- Primera serie, a las 21:47:58 y 21:48:48: mismos valores, con MQTT a +1,8 s y +1,3 s (`PF7_bomba_registro_1.txt`).
- La hora del PLC es la de su lectura, 2,5 s después de escribir (el script espera 2 s).
- La hora de MQTT es la de recepción en `mosquitto_sub`.
- En dos capturas la aguja del tablero no se había redibujado, aunque el texto ya mostraba el dato nuevo. El navegador no anima el indicador si la ventana no tiene el foco. Están en `descartadas/`.

### b) Tanque TR-01: un mismo uplink en cada eslabón
| FCnt | Nodo (monitor serie) | ChirpStack (`data` y `object`) | MQTT `application/…/event/up` | Node-RED `planta/lorawan/*` | Tablero `/ui` | Evidencia |
|---|---|---|---|---|---|---|
| 3 (20:28:5x) | `TX,3`: 24.0 °C, 57.8 %, hex `1000F002426B21A303` | `1000f002426b21a303` → 24 °C, 57.8 %, alarmas false; RSSI −46 dBm, SNR 13.8 dB | el mismo `data` (`EADwAkJrIaMD`) y el mismo `object` | — | — (no capturado) | F3_02, F3_03, F3_04 |
| **35** (22:05:19) | `TX,35,…,903900000,370,24.4,55.0,0,0,1797372319,1000F402266B21B99F`: 24.4 °C, 55.0 %, sin alarmas, ts = 22:05:19 (la línea se imprime a las 22:05:22, al cerrar las ventanas RX) | nsTime 22:05:20.011, publicado a las 22:05:20.232: `data` `EAD0AiZrIbmf` (= `1000F402266B21B99F`) → {temperatura 24.4, nivel 55, alarma_temp false, alarma_nivel false, ts_iso 22:05:19Z}; RSSI −27 dBm, SNR 9.8 dB, 903,9 MHz, SF10, DevAddr 00efdcc9 | el mismo mensaje en `application/…/3c0f02fffee747a8/event/up` | 22:05:20.233–.234: `temperatura 24.4`, `nivel 55`, `alarma {"temperatura":false,"nivel":false}`, `calidad {"rssi":-27,"snr":9.8,"sf":10,"fcnt":35,…}` | nivel 55.0 %, 24.4 °C, «normal», «RSSI −27 dBm · SNR 9.8 dB · SF10 · FCnt 35», antigüedad 8 s, «actualizado» | `PF7_tanque_tablero.jpeg`, `PF7_tanque_serie.png`, `PF7_tanque_chirpstack.png`, `PF7_tanque_registro.txt`, `PF7_tanque_serie.txt` |

Notas:
- Del `ts_nodo` (22:05:19) a la recepción en ChirpStack (nsTime 22:05:20.011) pasa ~1 s, que incluye los 370 ms de tiempo en el aire con SF10. Node-RED reenvía en ~2 ms.
- `ts_nodo` tiene resolución de 1 s.
- Medido también el FCnt 30 (22:02:02), con la misma cadena (en los `.txt`).

### c) Gestión (Odoo): reglas R1 y R2
| Ensayo | Disparo | Solicitud en Odoo | `planta/erp/solicitud` | Resultado | Evidencia |
|---|---|---|---|---|---|
| R1, una solicitud | presión 880, 14:46:07 | #4 · B-101 · prioridad 3, 14:46:18 (≈ 11 s) | `{"id":4,…}` | ✔ | F5_04, F5_05 |
| R1, sostener | disparos a las 14:47:16 y 15:00:13 con la #4 abierta | ninguna nueva | — | ✔ antirrepetición | bitácora |
| R1, cerrar y repetir | #4 → Reparado; presión 870, 15:04:21 | #5, 15:04:32 (≈ 11 s) | `{"id":5,…}` | ✔ | F5_06, F5_07 |
| R1, cerrar y repetir (2.ª) | #5 → Reparado; presión 880, 21:23:21.928 | #8, 21:23:32.643 (10,7 s) | `{"id":8,"equipo":"B-101","prioridad":"3",…}` | ✔ | F5_11, F5_12, F5_13 |
| R2, una solicitud | paseo aleatorio: temperatura 30.2 °C (> 30) | #6 · TR-01 · prioridad 2, 15:58:25 | — | ✔ (disparo real, no forzado) | F5_08b |
| R2, sostener | `nivel 95` desde 17:08:11; ~20 uplinks con alarma | ninguna nueva (la #6 abierta) | nada | ✔ antirrepetición | F5_08 |
| R2, cerrar y repetir | #6 → Reparado; siguiente uplink, 17:23:16 | #7 · TR-01 · prioridad 2, 17:23:16 | `{"id":7,"equipo":"TR-01","motivo":"R2 nivel 95 % fuera de [20, 90]","prioridad":"2",…}` | ✔ | F5_09, F5_10 |

### d) Fallos provocados
| Fallo | Qué se hizo | Tablero | PLC / campo | Odoo | Evidencia |
|---|---|---|---|---|---|
| Enlace PLC → SCADA cortado | opcua-py fuera de la red 17:59:28–18:00:58; presión 900 durante el corte | EB-01 «SIN DATOS»; al reconectar (18:01:07) 8,8 bar, «⚠ ALARMA (protección del PLC)», bomba parada | dispara sin red: `[900,0,0,0,0,1]`, R0 = 0, R1 = 1 | sin duplicado (#5 abierta) | F6_00, F6_01, F6_02, `F6_prueba_corte_scada_4.txt` |
| Nodo del tanque apagado | Heltec desconectada a las 21:20:05 (último uplink 21:19:26) | TR-01 «SIN DATOS» con 3,6 min (límite 210 s); EB-01 sigue «actualizado» | — | nada (no se crean solicitudes por falta de datos) | F4_08 |

---

## Tabla PF.8 · Pirámide CIM (IEC 62264-1): fronteras con IP, puerto y protocolo

| Nivel IEC 62264-1 | Elemento | Dirección | Frontera hacia el nivel superior | Protocolo / puerto |
|---|---|---|---|---|
| **N0 · Proceso** | Transmisor de presión y pulsadores marcha/paro/rearme (simulados) | modbus-sim 172.28.0.30 | N0 → N1 | Modbus TCP :5020 (OpenPLC es el maestro: FC3 de HR0–3 y FC15 de las coils 0–1, ciclo de 100 ms) |
| | Sensores del tanque: nivel y temperatura (simulados en el nodo) | Heltec V3, DevEUI 3C0F02FFFEE747A8 | N0 → N2 | LoRa 903,9 MHz, SF10, BW 125 kHz; LoRaWAN 1.0.4, OTAA, FPort 1, trama de 9 B |
| **N1 · Control** | PLC OpenPLC: lógica de la bomba y protección (disparo > 818, rearme < 716) | 172.28.0.10 | N1 → N2 | Modbus TCP :502 (esclavo; HR 0, 1, 4 y 5 del contrato) |
| **N2 · Supervisión** | Pasarela OPC UA opcua-py (objeto Bombeo) | 172.28.0.21 | N2 interna | OPC UA binario `opc.tcp://…:4840/lab/`, seguridad None (Basic256Sha256 demostrada con opc-plc :50000) |
| | Gateway LoRaWAN LoPy4 (un canal) | 10.26.22.243 (Wi-Fi del campus, DHCP) | → servidor de red | Semtech UDP :1700 hacia el PC 10.24.162.102 |
| | ChirpStack: gateway-bridge y servidor de red | 192.168.1.80 / 192.168.1.81 (web :8089) | → broker | MQTT `us915_1/gateway/…` y `application/+/device/+/event/up` |
| | Broker MQTT tab-broker | 192.168.1.50 | bus de N2 | MQTT 3.1.1 :1883, en claro |
| | Node-RED, pestaña «Supervisión», y tablero `/ui` | 172.28.0.52 / 192.168.1.203 (:1880) | N2 → N3 | OPC UA (cliente) y MQTT `planta/bombeo/*`, `planta/lorawan/*` |
| **N3 · Gestión de operaciones (MOM)** | Node-RED, pestaña «Gestión»: reglas R1, R2 y antirrepetición | 172.28.0.52 | N3 → N4 | HTTP JSON-RPC `POST /jsonrpc` hacia `host.docker.internal:8069`; publica `planta/erp/solicitud` |
| **N4 · Empresa** | Odoo 17, Mantenimiento (`maintenance.request`, equipos B-101 y TR-01) | l11-odoo 192.168.1.63 / 127.0.0.1:8069 | — | HTTP :8069; base PostgreSQL :5432 |
| *Transversal* | Conpot (honeypot) y capturas de tráfico | 172.28.0.90 | — | Modbus :5020 / S7 :10201 (host 10502 / 10102) |

**Una frase por nivel** (borrador):
- **N0:** el proceso solo mide y actúa; en el ot-lab el campo de la bomba lo simula modbus-sim, y el del tanque, el nodo LoRaWAN.
- **N1:** el PLC cierra el lazo de protección en local, cada 100 ms, y sigue protegiendo aunque se corte la red hacia arriba (F6).
- **N2:** OPC UA y MQTT normalizan los datos de los dos caminos (cableado y radio) en un solo tablero, con su antigüedad y el aviso «sin datos».
- **N3:** las reglas convierten alarmas en órdenes de trabajo sin duplicarlas; no mandan sobre el proceso.
- **N4:** Odoo registra las solicitudes de mantenimiento por equipo y prioridad.

> LoRaWAN no cierra lazos de control ni de protección: el camino de radio termina en supervisión y gestión.
