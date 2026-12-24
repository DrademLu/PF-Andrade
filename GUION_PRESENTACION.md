# Guion de la presentación del PF (visor 3D)

Una presentación de unos 10 minutos que recorre la pirámide con el visor 3D en tiempo real. Cada paso trae tres cosas: **qué se ve**, **qué decir** (técnico, pero en pocas frases) y **qué mostrar en vivo**. Las cifras son las medidas en `TABLAS_PF.md` y `BITACORA.md`.

**La idea en una frase:** *un dato de campo sube por dos caminos distintos, cable y radio, hasta convertirse en una orden de mantenimiento en Odoo, y la protección de la bomba nunca depende de la red.*

---

## 0. Antes de empezar (15 min antes)

1. **Docker Desktop** en marcha; luego arrancar las pilas: ot-lab, banco (`tab-broker`), l10 y l11.
2. **OpenPLC en Running.** Arranca detenido tras cada reinicio: `docker exec campo-pf python /w/openplc_web.py start`.
3. **Radio:**
   - `ipconfig` → en la consola del LoPy4 gateway (COM17, 115200), `lns <IP del PC>` y luego `status`;
   - Heltec 1 conectada (COM6) y unida: en el monitor sale `JoinAccept OK`;
   - la Heltec 2, desconectada, para que no se mezclen los datos de TR-01.
4. **Odoo:** cerrar (Reparado) las solicitudes abiertas de B-101 y TR-01. Si no, R1 y R2 responderán «no se duplica».
5. **Visor:** `powershell -ExecutionPolicy Bypass -File presentacion\abrir.ps1`. Arranca el servidor en :8765 y el vigía de Conpot, y abre http://127.0.0.1:8765/presentacion/.
   - Arriba no debe aparecer «DEMOSTRACIÓN · valores simulados»: eso significa que no llega `/pf/estado` de Node-RED.
6. **Terminales preparadas** (PowerShell, en la carpeta del repositorio), con letra grande:
   - T1: `docker exec tab-broker mosquitto_sub -h localhost -t planta/erp/solicitud -v`
   - T2: lista para `otlab\prueba_r1_bomba.ps1`
   - T3: lista para `otlab\prueba_r2_tanque.ps1 -Puerto COM6`
7. **Pestañas abiertas:** Odoo → Mantenimiento → Solicitudes, ChirpStack → dispositivo → Events y Node-RED `/ui`.

**Controles del visor:**

| Acción | Cómo |
|---|---|
| Paso siguiente / anterior | → / ← (o los botones de abajo) |
| Ir a una fase | teclas 0–6 (F0–F6) |
| Recorrido automático | botón «▶ Auto» (12 s por paso) |
| Ficha de un equipo | clic sobre él |
| Ampliar una captura | clic en la captura; Esc para cerrar |
| Abrir un paso desde la URL | `#Vivo`, `#F3`, `#Seg`… |

---

## 1. «Proceso en tiempo real» (`#Vivo`) · 1 min

**Qué se ve:**
- la bomba EB-01 con su manómetro (0–10 bar, zonas de 7 y 8 bar) y el impulsor girando mientras está en marcha;
- el tanque TR-01, con el agua al nivel recibido y un termómetro;
- dos pantallas de tendencia y, a la izquierda, la lista de eventos.

**Qué decir:**
- «Esto no es una animación: es un gemelo digital alimentado cada segundo por Node-RED (`GET /pf/estado`). Lo que se mueve aquí se está midiendo ahora.»
- «A la izquierda, la bomba, que llega por cable. A la derecha, el tanque, que llega por radio LoRaWAN cada ~39 s. Cada vez que entra un uplink, el agua hace una onda.»

**En vivo:** esperar un uplink (onda en el tanque y paquete naranja por la radio).

---

## 2. «Vista general» · 1 min

**Qué se ve:** la pirámide IEC 62264-1 de cinco niveles, con cada equipo en su sitio y la caja «LoRaWAN no cierra lazos» vacía en N1 del lado de la radio.

**Qué decir:**
- «Son dos caminos que se juntan en Node-RED:»
  - **cable:** modbus-sim → OpenPLC → opcua-py → Node-RED (Modbus TCP y OPC UA);
  - **radio:** Heltec → LoPy4 → ChirpStack → broker → Node-RED (LoRaWAN, UDP 1700 y MQTT).
- «Arriba, Node-RED "Gestión" aplica las reglas y Odoo registra la orden de trabajo.»
- «La radio salta el nivel 1 a propósito: LoRaWAN no garantiza latencia ni entrega, así que solo supervisa. La protección vive en el PLC.»

---

## 3. F0 · Entorno · 30 s

**Qué decir:** «Todo corre en contenedores del ot-lab sobre un solo PC, más ChirpStack (pila l10) y Odoo 17 (pila l11). Node-RED está en dos redes: la del ot-lab y la del banco, donde está el broker 192.168.1.50.»

**Si lo piden:** `docker ps --format "table {{.Names}}\t{{.Status}}"`.

---

## 4. F1 · PLC y Modbus TCP (tecla 1) · 1,5 min

**Qué se ve:** el foco en OpenPLC; los paquetes azules (Modbus) entre el campo y el PLC, y entre el PLC y opcua-py.

**Qué decir:**
- «OpenPLC hace dos papeles en Modbus:»
  - **maestro hacia el campo:** cada 100 ms lee la presión y los pulsadores con FC3 y escribe la bomba y la baliza con FC15 en modbus-sim :5020;
  - **esclavo hacia arriba:** en el :502 expone el contrato: HR0 presión, HR1 marcha, HR4 orden y HR5 alarma.
- «La protección está en `bombeo.st`: por encima de 818 cuentas (8 bar) para la bomba y enclava la alarma. Solo se rearma con el pulsador **y** con presión por debajo de 716 (7 bar). Una orden por red (FC6 en HR4) con alarma se ignora.»

**En vivo** (el manómetro sube y la bomba se para sola):
```powershell
docker exec campo-pf python /w/campo.py presion 600
docker exec campo-pf python /w/campo.py marcha
docker exec campo-pf python /w/campo.py presion 900
docker exec campo-pf python /w/campo.py plc
```
La última orden muestra `marcha=0` y `alarma=1`.

---

## 5. F2 · OPC UA (tecla 2) · 1 min

**Qué decir:**
- «opcua-py lee el PLC por Modbus y publica el objeto `Bombeo` con cuatro variables UInt16 de solo lectura.»
- «Medido: un cambio en el campo aparece en el SourceTimestamp de OPC UA entre 0,5 y 0,8 s después (PF.7).»
- «Si un cliente intenta escribir `Bombeo.Bomba`, el servidor lo rechaza: desde el SCADA no se manda la bomba.»

**En vivo (opcional):** `docker exec campo-pf python /w/leer_opcua.py`. Muestra las 4 variables en Good y la escritura rechazada.

---

## 6. F3 · LoRaWAN (tecla 3) · 1,5 min

**Qué se ve:** el foco en ChirpStack; paquetes naranjas Heltec → LoPy4 → ChirpStack y luego MQTT hacia Node-RED.

**Qué decir:**
- «La Heltec V3 envía 9 bytes en FPort 1: versión y bits de alarma, temperatura y nivel en décimas, y la hora Unix.»
- «La pasarela es un LoPy4 de **un canal** (903,9 MHz, SF10). Por eso el nodo usa un solo canal y el periodo efectivo es de ~39 s: la trama dura 370 ms en el aire.»
- «ChirpStack decodifica con nuestro decodificador y publica en `application/…/event/up`. Node-RED lo traduce a `planta/lorawan/*`.»
- «Medido (FCnt 35): ~1 s del nodo a ChirpStack, incluidos los 370 ms en el aire, y unos 2 ms de ChirpStack a Node-RED.»

**En vivo:** la pestaña ChirpStack → Events con el último `up` desplegado. El FCnt coincide con el que muestra el gemelo.

---

## 7. F4 · Node-RED, el SCADA (tecla 4) · 1 min

**Qué decir:**
- «Node-RED tiene dos pestañas: "Supervisión", que es el nivel 2, y "Gestión", que es el nivel 3. El tablero `/ui` muestra la cadena en vivo y la antigüedad de cada dato.»
- «Cada dato tiene su límite de "sin datos": la bomba, 5 s (se lee cada 1 s); el tanque, 210 s, unas 5 tramas perdidas. Con la Heltec apagada, TR-01 pasó a SIN DATOS a los 3,6 min.»

**En vivo:** mostrar `/ui`. La cadena del tablero y la del visor dicen lo mismo.

---

## 8. F5 · Odoo y reglas (tecla 5) · 2 min, la demostración central

**Qué decir:**
- «**R1:** si la alarma de la bomba dura más de 10 s, se crea una solicitud sobre B-101 con prioridad 3. Los 10 s evitan órdenes por picos transitorios.»
- «**R2:** un uplink con alarma (nivel fuera de 20–90 % o temperatura fuera de 5–30 °C) crea una solicitud sobre TR-01 con prioridad 2.»
- «**Antirrepetición:** antes de crear, Node-RED hace `search_count` de las solicitudes abiertas de ese equipo. Si hay una, no se duplica.»

**En vivo, R1** (en T2):
```powershell
powershell -ExecutionPolicy Bypass -File otlab\prueba_r1_bomba.ps1
```
- **Visor:** el manómetro entra en rojo, la bomba se para, corre la cuenta atrás de R1 y sube una **tarjeta de Odoo** con el número de solicitud.
- **T1:** aparece el mensaje `{"id":…,"equipo":"B-101",…}`.
- **Medido:** de 10,7 a 12,4 s entre el disparo y la solicitud.
- **Si se repite con la solicitud abierta:** sale la tarjeta ámbar **«No se duplica»** y el evento correspondiente.

**En vivo, R2** (en T3; tarda uno o dos uplinks, ~40–80 s):
```powershell
powershell -ExecutionPolicy Bypass -File otlab\prueba_r2_tanque.ps1 -Puerto COM6
```
El agua sube por encima del anillo del 90 %, sale la tarjeta de Odoo de TR-01 y luego el script devuelve el nodo a `libre`.

---

## 9. F6 · Cierre: la protección no depende de la red (tecla 6) · 1 min

**Qué decir:**
- «Se cortó el enlace PLC → SCADA (opcua-py fuera de la red) y se subió la presión a 900 durante el corte. El tablero mostró EB-01 SIN DATOS, pero el PLC disparó igual: `[900,0,0,0,0,1]`, bomba parada.»
- «Al reconectar, el SCADA mostró la alarma y la bomba ya parada. El lazo de protección nunca salió del nivel 1.»
- «Con esto quedan las tablas PF.7 (un mismo valor en cada eslabón, con su hora) y PF.8 (IP, puerto y protocolo de cada frontera).»

**En vivo, si sobra tiempo** (unos 2 min):
```powershell
powershell -ExecutionPolicy Bypass -File otlab\prueba_f6.ps1
```
En el visor, opcua-py se pone en rojo durante el corte y el manómetro se congela.

---

## 10. «Tráfico y seguridad» (`#Seg`) · 1 min

**Qué se ve:** Conpot a un lado, fuera de la pirámide, y el «Atacante» (172.28.0.2). Los paquetes rojos son peticiones reales que registra el honeypot.

**Qué decir:**
- «Modbus, OPC UA con seguridad None y MQTT viajan en claro y sin autenticación (capturas G1–G4): quien esté en la red lee y escribe. Con Basic256Sha256, OPC UA va firmado y cifrado (G5).»
- «Conpot imita un PLC. Lo reconocemos con nmap y lo atacamos con una FC6. Su registro coincide con lo que enviamos: transacción, función, registro, valor e IP.»

**En vivo:**
```powershell
docker exec campo-pf python /w/attack_modbus.py 172.28.0.90 5020
```
En el visor salen paquetes rojos del Atacante a Conpot, Conpot se pone en rojo y aparece el evento con la IP y la función.

---

## 11. Cierre · 20 s

«Dos caminos (cable y radio), cinco niveles y una regla de diseño que se cumplió y se midió: **la radio supervisa, el PLC protege y Odoo solo registra**. Todo lo que se vio está medido con hora en las tablas PF.7 y PF.8.»

---

## Si algo falla durante la presentación

| Síntoma | Qué hacer |
|---|---|
| Arriba sale «DEMOSTRACIÓN · valores simulados» | Node-RED no responde: `docker start node-red`, esperar ~60 s y recargar. Mientras tanto, explicar con el modo demostración y las capturas de cada paso. |
| La bomba en 0 con calidad Good | OpenPLC detenido: `docker exec campo-pf python /w/openplc_web.py start` |
| No llegan uplinks | La IP del PC cambió: `ipconfig` y `lns <IP>` en el LoPy4. Seguir con las capturas de F3 y PF.7. |
| R1 o R2 no crean nada | Hay una solicitud abierta: es la antirrepetición. Enseñarlo como tal y cerrarla en Odoo. |
| No hay paquetes rojos en «Seguridad» | El vigía no está en marcha: volver a lanzar `presentacion\abrir.ps1`. |

---

## Preguntas probables

- **¿Por qué el tanque no pasa por N1?** LoRaWAN tiene ciclo de trabajo, pérdidas y ~39 s entre tramas; el enunciado prohíbe cerrar lazos por radio. Solo supervisa.
- **¿Por qué una pasarela de un canal?** Fue la alternativa disponible, sugerida por el docente. Obliga a fijar el canal del nodo (903,9 MHz, SF10), a limitar la región `us915_1` de ChirpStack a un canal sin ADR y a ampliar la ventana RX del nodo (`scanGuardA`). Con una pasarela de 8 canales nada de eso hace falta.
- **¿Node-RED en dos niveles?** Es la misma herramienta con dos funciones: «Supervisión» (SCADA, N2) y «Gestión» (MOM, N3).
- **¿Qué pasa si Odoo se cae?** El proceso no se entera: R1 y R2 fallan y queda el error en el historial de Gestión, sin tocar la bomba.
- **¿Cuál es la frontera más débil?** Modbus :502/:5020 y MQTT :1883: sin autenticación ni cifrado. Las mejoras serían segmentar zonas (IEC 62443), OPC UA con Basic256Sha256 y MQTT con TLS y usuarios.
- **¿Cómo se evita duplicar órdenes?** Con `search_count` sobre `[['equipment_id','=',id],['stage_id.done','=',False]]` antes de cada `create`.
- **¿El visor es evidencia?** No. Es una vista en vivo del estado de Node-RED. Las evidencias son las capturas y registros con hora de `evidencias/` y las tablas PF.7 y PF.8.
