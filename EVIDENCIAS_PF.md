# Evidencias del PF: qué capturar en cada fase

Este documento dice qué evidencias sacar, cómo nombrarlas y qué tiene que verse en cada una. Sigue la hoja **«Verificación del Proyecto»** (filas F0–F6) y alimenta las Tablas **PF.7** y **PF.8**, la pirámide CIM y el informe.

Alcance vigente (desde el 2026-12-14, ver `PLAN_PF.md`): los niveles 0 a 3 corren en los contenedores del **ot-lab**. El campo es modbus-sim y lo mueve `otlab/campo.py`; el PLC es OpenPLC; OPC UA lo da opcua-py; el SCADA es Node-RED; la gestión, Odoo. El tanque usa **LoRaWAN real**: Heltec V3 y gateway LoPy4 de un canal.

## Reglas
- **Solo mediciones propias:** los contenedores del ot-lab ejecutados por Luis y el enlace LoRaWAN real. Nada de `pruebas_banco_virtual/` ni capturas de otra persona.
- **Hora visible o anotada** en cada captura (reloj, `date`, marca del registro). Las horas de la bitácora están en **UTC**; la hora local es UTC − 5.
- **Sin secretos en pantalla:** AppKey (ChirpStack → *OTAA keys*, `credenciales.h`), contraseñas de Odoo, `odoo_credenciales.json` y la Wi-Fi del AP de los LoPy4.
- **Nombre:** `F<fase>_<n>_<qué>.png` en `evidencias/`; tráfico en `evidencias/pcap/` (`G<n>_…`); seguridad `H<n>_…`.
- **Desviaciones que hay que declarar en el informe:**
  - gateway LoPy4 de un canal en lugar del HT-M7603;
  - nodo Heltec en lugar del PLC 14 + RN2903, con nivel y temperatura simulados (paseo aleatorio, o valores forzados con `nivel`/`temp`);
  - «P1» es el registro de presión de modbus-sim (`campo.py presion N`);
  - el corte de F6 es del enlace PLC → SCADA (opcua-py fuera de la red).

Estado: ✔ hecho · ◐ en parte · ☐ pendiente.

---

## F0 · Entorno
*Rúbrica: contenedores del ot-lab y pila l10 en marcha; ChirpStack en :8089 y Odoo en :8069 con Mantenimiento; Node-RED conectado a 192.168.1.50:1883.*

| # | Captura | Qué debe verse | Estado |
|---|---|---|---|
| F0_01 | `docker ps --format "table {{.Names}}\t{{.Status}}"` | modbus-sim, openplc, opcua-py, opcua-explorer, node-red, tab-broker, `l10-*` y `l11-odoo` en *Up* | ✔ `F0_01_docker_ps.png` (16:08 local, con opcua-explorer) |
| F0_02 | Node-RED, nodo MQTT | «connected» contra 192.168.1.50 | ✔ `F0_02_nodered_mqtt_connected.png` (los comentarios de la pestaña aún eran los del diseño anterior; corregidos a las 21:00 UTC) |
| F0_03 | ChirpStack :8089 y Odoo :8069 (Mantenimiento) | Las dos interfaces abiertas | ✔ `F0_03_odoo_chirpstack.png` |

## F1 · PLC Modbus TCP
*Rúbrica: lee los registros 0–5.*

| # | Captura | Qué debe verse | Estado |
|---|---|---|---|
| F1_01 | `campo.py plc` (o mbpoll con opcua-py detenido) | HR 0–5 = [presión, marcha, –, –, orden, alarma] | ✔ `F1_01_lectura_HR0-5.png`: `[700,0,0,0,0,0]` → presión 750 escrita a las 20:48:28.900 UTC → `[750,0,0,0,0,0]` |
| F1_02 | Wireshark `G2_modbus502_*.png` | FC3 a OpenPLC y escritura FC6 en HR4 | ✔ 2026-12-15 |
| F1_03 | Prueba de protección (`prueba_proteccion.sh`) | Disparo > 818, rearme < 716, orden ignorada con alarma | ✔ registrada en la bitácora del 12-14; captura opcional |

## F2 · OPC UA
*Rúbrica: UaExpert en `opc.tcp://localhost:4840/lab/` → Objects → Bombeo, `ns=2;s=Bombeo.Presion`, Good y cambiando con P1 en menos de 2 s; la escritura de `Bombeo.Bomba` es rechazada.*

| # | Captura | Qué debe verse | Estado |
|---|---|---|---|
| F2_01 | UaExpert, árbol y *Data Access View* | Objects → Bombeo con las 4 variables, UInt16, Good | ✔ `F2_01.png` (13:04 local); `F2_02.png` es el recorte del árbol |
| F2_03 | UaExpert, *Attributes* de `Presion` | `Bombeo.Presion`, Variable, Source/ServerTimestamp | ◐ `F2_03.png`; no se ven DataType ni AccessLevel (opcional: bajar en el panel y repetir) |
| F2_04 | *Data Access View* tras `campo.py presion 700` y escritura en `Bombeo.Bomba` | 700, Good, SourceTimestamp 13:06:12.522 (escrito en campo a las 13:06:12.356 → **0,166 s**); LOG: `Write … Bombeo.Bomba failed [ret = BadNotWritable]` | ✔ `F2_04.png` |
| — | Tráfico `G3_opcua_None.png` y `G5_opcua_Basic256.png` | Valores legibles con None y cifrados con Basic256Sha256 | ✔ |

## F3 · LoRaWAN
*Rúbrica: pasarela en línea; evento join y uplinks con contador creciente; objeto decodificado igual al del monitor serie; `mosquitto_sub` recibe `application/+/device/+/event/up`.*

| # | Captura | Qué debe verse | Estado |
|---|---|---|---|
| F3_01 | ChirpStack → *Gateways* | `30AEA4FFFE50578C` en línea (*last seen* reciente) | ✔ `F3_01_gateway_online.png` (la de *last seen* antiguo es `F3_01b_lastseen_antiguo.png`) |
| F3_02 | ChirpStack → `luis-heltec1` → *Events* | `join` y `up` con FCnt creciente y el `object` desplegado | ✔ `F3_02_chirpstack_events_fcnt3.png`: join 15:26:45 local (DevAddr 0077295e), up FCnt 0–3, FCnt 3 desplegado |
| F3_03 | Monitor serie de la Heltec | Línea `TX,…` con el mismo hex/valores que el `object` | ✔ `F3_03_monitor_serie_fcnt3.png`: `TX,3,…` 24.0 °C, 57.8 %, `1000F002426B21A303` |
| F3_04 | `docker exec tab-broker mosquitto_sub -h localhost -t 'application/+/device/+/event/up' -v` | El mismo uplink en el broker | ✔ `F3_04_mosquitto_sub_fcnt3.png`: FCnt 3, `EADwAkJrIaMD`, mismo `object` |
| F3_05 | Consola del LoPy4 | `GW-RX … JoinReq` y `GW-TX … sent (error 0 us)` | ◐ en la bitácora |
| — | `G6_udp1700_lopy_bridge.pcap` (filtro `frame contains "rxpk"`) | PUSH_DATA/PULL_DATA del Semtech UDP | ◐ pcap ✔; falta la captura `G6_01_udp1700_push_data.png` |

## F4 · Node-RED
*Rúbrica: un solo tablero «Planta» con EB-01 y TR-01; antigüedad del dato (la del tanque, con `ts_nodo`); aviso «sin datos»; pestañas «Supervisión» y «Gestión».*

| # | Captura | Qué debe verse | Estado |
|---|---|---|---|
| F4_01 | Pestaña «Supervisión» | OPC UA → `planta/bombeo/*` y ChirpStack → `planta/lorawan/*` | ✔ `F4_01_supervision.png` (12-15: OPC UA «keepalive» y «active reading», MQTT «connected», comentarios nuevos); sustituye a la del 12-14 |
| F4_02 | Pestaña «Gestión» | R1, R2 y la llamada a Odoo | ✔ 12-14 |
| F4_03 | `mosquitto_sub -t 'planta/#' -v` | `planta/lorawan/*` y `planta/bombeo/*` | ◐ radio ✔; falta con `planta/bombeo/*` |
| F4_04/05 | Tablero TR-01 | Antigüedad por `ts_nodo` que vuelve a ~0 en cada uplink | ✔ 12-14 |
| F4_06 | Tablero EB-01 | Presión, bomba y antigüedad ~2 s · Good | ✔ `F6_00.png` (12-15, 5,9 bar, EN MARCHA) |
| F4_07 | Tablero EB-01 sin enlace | «SIN DATOS» | ✔ `F6_01.png` (12-15, 17:31 UTC) |
| F4_08 | Tablero TR-01 con la Heltec apagada | «SIN DATOS» a los ~210 s (cronometrar) | ✔ 12-15: último uplink 21:19:26 UTC, apagado 21:20:05; «SIN DATOS» con antigüedad 3,6 min (~216 s) |
| F4_09 | Exportar flujos | `F4_flujos_exportados.json` | ✔ 12-14 |

## F5 · Odoo
*Rúbrica: forzar la alarma: se crea UNA solicitud; sostenerla: no se crea otra; cerrarla (Reparado) y repetir: se crea una nueva; cada creación publica en `planta/erp/solicitud`.*

| # | Evidencia | Qué debe verse | Estado |
|---|---|---|---|
| F5_01/001 | Mantenimiento antes de los ensayos | Solicitudes viejas cerradas | ✔ 12-15 |
| F5_04/05 | R1 (bomba): una solicitud | #4 · B-101 · prioridad 3 (14:46:18 UTC) | ✔ |
| F5_06/07 | R1: sostener, cerrar y repetir | Sin duplicado con la #4 abierta; #5 tras cerrarla (15:04:32 UTC) | ✔ (renombrar `Captura de pantalla … 100545.png` → `F5_06b_cierre_4.png` y `TableroUltima.png` → `F5_07b_tablero_sol5.png`) |
| F5_08 | R2 (tanque): sostener | #6 abierta y 20 uplinks con alarma sin duplicado; el tablero dice «no se duplica» | ✔ `F5_08_tablero_tanque_no_duplica.png` (17:25 UTC) |
| F5_09 | R2: cerrar y repetir | #7 · TR-01 · prioridad 2 (17:23:16 UTC) | ✔ `F5_09_tanque_sol7.png` |
| F5_10 | Tablero con la alarma del tanque | Nivel 95 %, «⚠ nivel», #7 | ✔ `F5_10_tablero_tanque_alarma.png` |
| F5_11 | `mosquitto_sub -t planta/erp/solicitud` | Un mensaje por creación (#4, #5, #7, #8, #9 y #10 medidos) | ✔ `F5_11_mqtt_erp_solicitud.png`: `{"id":10,…,"ts":"2026-12-15T22:29:17.407Z"}`, 10,6 s tras el disparo (880 a las 22:29:06.794 UTC). Complementos: `F5_11a_campo_disparo_sol9.png`, `F5_12_odoo_B101_una_abierta.png` y `F5_13_tablero_creada_8.png` |

## F6 · Cierre
*Rúbrica: desconectar el Ethernet del PLC: aviso en el tablero y bomba protegida. Tablas PF.7 y PF.8 completas. Pirámide CIM definitiva. Pregunta oral sobre un elemento.*

| # | Evidencia | Qué debe verse | Estado |
|---|---|---|---|
| F6_00 | Tablero antes del corte | Bomba EN MARCHA, 5,9 bar, Good | ✔ |
| F6_01 | Tablero durante el corte | EB-01 «SIN DATOS» | ✔ |
| F6_02 | Tablero tras la reconexión, **antes del rearme** | Alarma de sobrepresión activa y bomba parada | ✔ `F6_02_reconexion_bomba_protegida.png` (18:01:20 UTC); `F6_02b_tras_rearme.png` muestra el estado posterior |
| F6_03 | `F6_prueba_corte_scada_4.txt` (y `_2`, `_3`) | Durante el corte, el PLC dispara y para la bomba; Node-RED publica el disparo al reconectar (18:01:07 UTC) | ✔ |
| F6_04 | Tabla PF.7 (bomba y tanque) | Un mismo valor seguido por todos los eslabones con la hora | ✔ `TABLAS_PF.md` (bomba 400/800, tanque FCnt 35, Odoo y fallos) |
| F6_05 | Tabla PF.8 y pirámide CIM | IP, puerto y protocolo de cada frontera; IEC 62264-1 | ✔ tabla en `TABLAS_PF.md`; pirámide en `ReporteLatex/Img/piramide_pf.png` (fuente `informe/figuras/piramide_pf.drawio`) |
| F6_06 | Ensayo de la demostración | Recorrido completo F0–F6 hecho una vez | ☐ |

## Tráfico (G) y seguridad (H)
| # | Archivo | Estado |
|---|---|---|
| G1–G5 | `pcap/G1…G5` + capturas `G1_*`, `G2_*`, `G3_opcua_None`, `G4_mqtt1883`, `G5_opcua_Basic256` | ✔ (opcional: desplegar Results en G3 y el OPN en G5) |
| G6 | `pcap/G6_udp1700_lopy_bridge.pcap` | ◐ falta la captura de pantalla |
| H1 | `H1_nmap_reconocimiento.txt`, `H1_nmap_scripts_conpot.txt` | ✔ |
| H2 | `H2_01_ataque_y_log_conpot.png` + los dos `.txt` | ✔ |
