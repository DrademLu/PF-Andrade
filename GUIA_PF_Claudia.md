# Proyecto final PF: guía de trabajo

**Del campo al ERP: Modbus TCP, OPC UA, LoRaWAN, Node-RED y Odoo** (variante presencial, `ii-pf-presencial-v1.pdf`)

Esta guía resume qué pide el enunciado, qué está hecho y probado, y qué falta hacer en el banco físico, fase por fase. Para cada fase indica qué evidencia guardar. La numeración de fases (F0–F6) y de pasos es la del enunciado.

---

## 0. Resumen en una página

El sistema tiene dos caminos que terminan en Odoo:

```
Camino de CONTROL (cable)   P1 ─A0─► Controllino Mega ─Modbus TCP 502─► opcua-py ─OPC UA 4840─► Node-RED ─JSON-RPC 8069─► Odoo
Camino de MONITOREO (radio) P2 ─I0.7─► ESP32 PLC 14 + RN2903 ─LoRaWAN─► HT-M7603 ─UDP 1700─► ChirpStack ─MQTT 1883─► Node-RED
```

| Fase | Qué es | Estado |
|---|---|---|
| F0 | Entorno: ot-lab, banco virtual 3D, ChirpStack del banco (pila `l10`) y Odoo | Arranca y probado en el PC de Luis. Hay dos averías conocidas, con su arreglo (§2) |
| F1 | Controllino: servidor Modbus TCP y protección local | Firmware **escrito y probado en el banco virtual**; falta cargarlo en el real |
| F2 | Pasarela Modbus → OPC UA (objeto `Bombeo`) y UaExpert | Probado en el virtual. Requiere un **parche** del ot-lab (§2.3) |
| F3 | Nodo del tanque LoRaWAN → ChirpStack → broker | Firmware **escrito y probado en el virtual** (unión y ascendente decodificado); falta el real |
| F4 | Node-RED: tablero único y pestañas «Supervisión» y «Gestión» | `flows.json` **hecho y probado** |
| F5 | Odoo: solicitud automática sin duplicados | **Probado**: crea una solicitud, no duplica y crea otra tras cerrarla |
| F6 | Prueba extremo a extremo, tablas, pirámide e informe | Pendiente (necesita el banco físico) |

> **Importante:** todo lo marcado como «probado» se probó en el **banco virtual 3D** (Controllino, ESP32 PLC y RN2903 emulados). El docente firma en el **banco físico**. Las capturas de `pruebas_banco_virtual/` **no** son evidencias del informe: el enunciado califica con cero los trabajos «sin verificación experimental». Todas las capturas del informe se toman en el banco real.

---

## 1. Qué hay en esta carpeta

```
Proyecto_Final_PF/
├── GUIA_PF_Claudia.md                 ← esta guía
├── firmware/
│   ├── Controllino_Bombeo/            ← F1: servidor Modbus TCP + lógica de bomba (Controllino Mega)
│   └── Nodo_Tanque_TR01/              ← F3: nodo LoRaWAN del tanque (ESP32 PLC 14 + RN2903)
│       ├── credenciales.example.h     ← plantilla (credenciales.h está en .gitignore, NUNCA se sube)
├── opcua/objeto_Bombeo.json           ← F2: objeto Bombeo (Tabla PF.2) con host 192.168.10.11
├── nodered/
│   ├── flows.json                     ← F4-F5: importar en el Node-RED del ot-lab
│   └── generar_flows.py               ← genera flows.json (para cambiar IP, ids de equipos o límites)
├── odoo/odoo_setup.py                 ← F5: crea la base «banco», instala Mantenimiento y crea B-101 y TR-01
├── chirpstack_decoder.js              ← decodificador de la L10 (ya devuelve los campos del contrato c.3)
├── parches/
│   ├── ot-lab_generator_modbus.patch  ← arreglo del Explorador OPC UA (§2.3)
│   └── l10_docker-compose.override.yml← publica el UDP 1700 del gateway bridge (§2.2)
└── pruebas_banco_virtual/             ← capturas de las pruebas previas (NO son evidencia del informe)
```

---

## 2. Averías encontradas y su arreglo

Aparecieron al montar el entorno. En el PC de Luis ya están corregidas. Si se trabaja en otro PC, hay que repetir el arreglo.

### 2.1 La pila `l10` (ChirpStack del banco) arranca pero no crea las tablas
- **Síntoma:** `docker logs l10-postgres` muestra `operator class "gin_trgm_ops" does not exist`, y ChirpStack escribe errores `relation ... does not exist` en bucle.
- **Causa:** el script `configuration/postgresql/initdb/001-chirpstack_extensions.sh` llega de git con saltos de línea de Windows (CRLF), así que no crea las extensiones de PostgreSQL. Es la avería de la lámina 29 del Material extra.
- **Arreglo** (una sola vez, con la pila arriba):
  ```
  docker exec l10-postgres psql -U chirpstack -d chirpstack -c "create extension if not exists pg_trgm; create extension if not exists hstore;"
  docker restart l10-chirpstack
  ```

### 2.2 La pila `l10` no recibe la pasarela FÍSICA
- La pila del banco espera a la pasarela **emulada** (192.168.1.70 → 192.168.1.80) y no publica el UDP 1700 en el PC.
- **Arreglo** (lámina 51): copiar `parches/l10_docker-compose.override.yml` junto al `docker-compose.yml` de la pila l10 (`Practicas-Banco-Deet/tablero/run/pc/L10/`) y volver a ejecutar `docker compose -p l10 up -d`. Además, en el cortafuegos de Windows, permitir el **UDP 1700 entrante**.

### 2.3 El Explorador OPC UA genera un servidor que se cae (error del ot-lab, no nuestro)
Con origen «pasarela Modbus» aparecen dos fallos:
1. Con tipo **UInt16**, que es justo el que exige la Tabla PF.2, opcua-py se cae al arrancar (`TypeError: type Variant doesn't define __round__`). Solo funcionan Double y Boolean.
2. Si el PLC no responde, por ejemplo con el cable desconectado en el Paso 15, opcua-py se cae (`ConnectionException`) y se reinicia en bucle, en vez de mantener el último valor.

- **Arreglo:** en la carpeta del ot-lab, `git apply <ruta>/parches/ot-lab_generator_modbus.patch` y luego `docker compose up -d --build opcua-explorer`. Después, en el Editor, pulsar «Guardar y reiniciar opcua-py».
- **En el informe:** declararlo (Observaciones) y, si se quiere, avisar al docente. Es un hallazgo legítimo de la verificación.

### 2.4 Puertos ocupados por la pila de la L10
`chirpstack-docker` (la L10) usa 1700/udp, 1880, 1883, 8080 y 8090, y choca con el ot-lab y con el banco. **Antes del PF hay que apagarla:** `cd "Practica LoraWAN/chirpstack-docker"; docker compose stop`.

---

## 3. Fase por fase

### F0 · Entorno (Pasos 1-4)

**Red del banco físico** (Taller 3b): adaptador USB-Ethernet del PC en **192.168.10.1/24**, conectado al switch del tablero; el Wi-Fi se queda para Internet.
**Pasarela HT-M7603**: por **cable** al switch (ya no por su Wi-Fi, como en la L10), en 192.168.10.70.

Arranque, en este orden:
1. `docker compose stop` en `chirpstack-docker` (§2.4).
2. **Banco virtual 3D:** `.\lab.ps1 navegador` en `Practicas-Banco-Deet`. **No pulsar «Preparar el tablero» en el portal**: borra las pilas.
3. **ot-lab:** `docker compose up -d node-red opcua-py opcua-explorer` (si hace falta, también `modbus-sim` para el plan B del Paso 12). **No** arrancar Ignition, FUXA, OpenPLC ni Conpot.
   - El banco enchufa solo el Node-RED del ot-lab a su red (192.168.1.203). Si no lo hace, ejecutar `.\lab.ps1 otlab`.
   - Antes, el ot-lab estaba desactualizado. Ya se actualizó con `git` (la versión anterior quedó en la rama `respaldo-antes-pf`) y ahora trae el Explorador OPC UA en http://localhost:8600.
4. **ChirpStack del banco (pila l10):** desde `tablero/run/pc/L10`, ejecutar `docker compose -p l10 up -d` y abrir http://localhost:8089 (usuario y contraseña por defecto de la guía del banco). Aplicar los arreglos de §2.1 y §2.2.
5. **Odoo:** desde `tablero/run/pc/L11`, ejecutar `docker compose -p l11 up -d odoo` y abrir http://localhost:8069.
   - ⚠ El enunciado habla del «entorno de Odoo revisado con el Ing. Galo». Aquí se usó el Odoo 17 de la L11 del banco, porque en el PC no había otro.
   - Si el de la sesión con el Ing. Galo es distinto, usar ese y cambiar base, usuario, contraseña e ids de equipos (§F5).

**Verificación de F0** (probada): desde el Node-RED del ot-lab llegan el broker (`192.168.1.50:1883`, nodo MQTT «conectado»), Odoo (`http://host.docker.internal:8069`) y opcua-py (`172.28.0.21:4840`).

**Evidencias de F0:**
- captura de `docker ps` con los contenedores;
- ChirpStack y Odoo abiertos;
- Node-RED con el broker «conectado»;
- el borrador de la pirámide subido al repositorio.

---

### F1 · Controllino: Modbus TCP y protección (Pasos 5-10)

**Firmware:** `firmware/Controllino_Bombeo/Controllino_Bombeo.ino`. Placa «CONTROLLINO MEGA» (paquete CONTROLLINO_Boards, ya instalado en el PC de Luis). Compila con 18 KB.

| Reg. | Contenido | Acceso |
|---|---|---|
| 0 | Presión: A0 crudo 0–1023 (P1, 0–10 bar) | lectura |
| 1 | Bomba realmente en marcha (lectura de R0) | lectura |
| 2 / 3 | Tramas recibidas / respondidas | lectura |
| 4 | Orden de la bomba (relé R0) | **FC6** |
| 5 | Baliza de alarma (relé R1) | lectura |

**Lógica:**
- I16 pone la bomba en marcha, I17 la para e I18 rearma la alarma.
- Si P1 supera **818** cuentas, el PLC para la bomba y enclava la alarma.
- La alarma solo se libera con I18 **y** con P1 por debajo de **716**.
- La protección manda sobre cualquier orden: una escritura FC6 `reg4=1` se ignora mientras haya alarma.

**La «trampa del esqueleto» ya está resuelta:** la lógica corre en cada `loop()` haya o no cliente. El servidor Modbus está escrito a mano y no bloquea. Además, cuando se desconecta el cable, la sesión vieja se sustituye por la nueva; sin eso, el PLC no volvía a aceptar conexiones. Ese fallo apareció en la prueba y ya está corregido.

**Probado en el banco virtual:**
- FC3 devuelve el mapa;
- FC6 `reg4=1` pone la bomba en marcha y el registro 1 lo confirma;
- escribir el registro 0 devuelve la excepción 02;
- el disparo con 850 enclava la alarma;
- I16 no arranca la bomba mientras hay alarma;
- I18 con 750 no rearma (histéresis) y con 700 sí;
- **sin cable, el disparo sigue funcionando**.

**En el banco real:**
1. Con la fuente **apagada**, conectar P1 al cursor de A0 (extremos como en la práctica de Modbus RTU; **el cursor nunca a 24 V**), I16, I17 e I18 a los pulsadores, y el Ethernet al switch.
2. Cargar el firmware (USB) y abrir el monitor serie a 9600 baudios. El comando `?` muestra la IP, la presión, la orden, R0 y la alarma.
3. `ping 192.168.10.11` y `mbpoll -m tcp -a 1 -r 1 -c 6 -t 4 192.168.10.11`, para leer los registros 0 a 5. mbpoll empieza en 1: `-r 1` es el registro 0. Mover P1 y ver cómo cambia.
4. `mbpoll -m tcp -a 1 -r 5 -t 4 192.168.10.11 1` escribe el registro 4 = 1 y **se oye el relé R0**. Antes, comprobar qué carga hay en R0. Según la versión, mbpoll escribe con FC6 o con FC16; el firmware acepta las dos. La función usada se ve en Wireshark.
5. **Autonomía (Paso 9):** desconectar el Ethernet y repetir marcha, paro y disparo con P1.
6. **Wireshark** en el adaptador del banco, con el filtro `mbtcp` (Paso 10).

> ⚠ Calibrar en el real: el enunciado supone que A0 da 0–1023 en todo el recorrido de P1. Comprobar con `?` que el máximo llega a más de 818; si no llega, no se puede provocar el disparo.

**Evidencias de F1:**
- mbpoll cambiando con P1;
- vídeo o nota del clic del relé con la FC6;
- disparo sin red;
- la captura de Wireshark.

---

### F2 · OPC UA y UaExpert (Pasos 11-15)

1. Aplicar el parche de §2.3.
2. En http://localhost:8600, pestaña **Editor**, crear el objeto `Bombeo` con 4 variables **UInt16, solo lectura**, con origen «pasarela Modbus», equipo **192.168.10.11**, puerto 502, unidad 1, tabla holding:
   - `Presion` en el registro 0;
   - `BombaMarcha` en el registro 1;
   - `Bomba` en el registro 4;
   - `Alarma` en el registro 5.

   Es lo mismo que `opcua/objeto_Bombeo.json`. Pulsar «Guardar y reiniciar opcua-py».
3. En la pestaña Cliente, leer `Bombeo.Presion` mientras se mueve P1 (Paso 12).
4. **UaExpert:** `opc.tcp://localhost:4840/lab/` (con la barra final), política None y usuario anónimo. Recorrer Root → Objects → Bombeo y comprobar:
   - en Attributes, el NodeId `ns=2;s=Bombeo.Presion`, el tipo UInt16 y el AccessLevel CurrentRead;
   - en el Data Access View, el valor cambiando en Good.

**Lo que salió en el virtual:**
- **Paso 14**, escribir `Bombeo.Bomba` desde el cliente: devuelve **`BadNotWritable`** y el relé no se mueve. La pasarela solo sube datos; una orden necesitaría otro camino.
- **Paso 15**, cable desconectado:
  - el valor **se congela** y el estado **sigue en Good**;
  - la **SourceTimestamp deja de avanzar**, y es lo único que delata el fallo;
  - mientras dura el corte, alguna sesión OPC UA puede expirar, porque opcua-py se bloquea hasta 1 s por variable intentando conectar;
  - al reconectar, se recupera en menos de 15 s.

  Este comportamiento es la base de las preguntas i.2 y j.2.

**Evidencias de F2** (las cuatro capturas pedidas):
- el árbol Objects → Bombeo;
- los atributos de `ns=2;s=Bombeo.Presion`;
- el Data Access View en Good cambiando con P1;
- el resultado del intento de escritura;

y además, anotar qué pasa en el fallo provocado (valor, estado, marca de tiempo y tiempo de recuperación).

---

### F3 · Tanque LoRaWAN → ChirpStack → broker (Pasos 16-22)

**ChirpStack del banco (:8089).** Ya está dado de alta en el PC de Luis:

| Elemento | Nombre o id |
|---|---|
| Aplicación | `banco-l10` |
| Perfil | `us915-fsb2-banco`: US915, **us915_1** (sub-banda 2), **LoRaWAN 1.0.2, Regional Parameters B** (lo que soporta el RN2903), OTAA, decodificador de la L10 |
| Pasarela real | `40d63cfffe8113ad` (`ht-m7603-banco`) |
| Pasarela emulada | `a84041fffe1f7603` |
| Dispositivo real | `0004a30b0114531a`, nombre **`luis-andrade`** (formato nombre-apellido), con la **misma AppKey** que el PLC ya tiene en su `credenciales.h` |
| Dispositivo emulado | `banco-virtual-t1` (solo pruebas) |

Si se monta en otro PC, crear lo mismo a mano en la interfaz web (Paso 4 de la L10 y láminas 30–34). El DevEUI del RN2903 se lee con `sys get hweui`; el firmware lo imprime al arrancar.

**Firmware:** `firmware/Nodo_Tanque_TR01/Nodo_Tanque_TR01.ino`, compilado con 298 KB. Placa:

```
14 IOS PLC Family · ESP32 PLC 14 · v4 · Extension module 1 = LoRa (America)
```

- Es el programa de la L10 con **un solo cambio** (Paso 19): lee el nivel en **I0.7** y calcula **él mismo** las alarmas (temperatura fuera de [5, 30] °C y nivel fuera de [20, 90] %).
- La trama de 9 B, el FPort 1 y el decodificador no cambian.
- **Temperatura fija de 22,0 °C** (`TEMP_FIJA_DEC_INI`), porque solo hay dos potenciómetros. **Declararlo en el informe.** Con `temp 35` en el monitor serie se fuerza la alarma de temperatura.
- **Periodo de 60 s + 0–10 s aleatorios**, para poder demostrar sin esperas largas. Hay que declararlo y justificar en el informe por qué un nodo así no transmite continuamente (Paso 22): ciclo de trabajo del 1 %, uso justo y batería.
- Comandos serie (115200 baudios): `?`, `tx`, `periodo <s>`, `modo exc`, `dr <0-3>`, `hora <unix>`, `temp <°C>`, `raw <cmd>`.
- `credenciales.h` ya está copiado del PLC de la L10 y **no se sube** al repositorio.

**Probado en el virtual:**
- JoinRequest en SF10 a 903,9 MHz (sub-banda 2), con JoinAccept a los 5,6 s;
- ascendente decodificado en `tab-broker` con `temperatura`, `nivel`, `alarma_temp`, `alarma_nivel`, `ts_nodo` y `ts_iso`;
- el ADR bajó el nodo a SF7.

**En el banco real:**
1. **Antena atornillada ANTES de energizar** (si no, se destruye el RN2903). Con la fuente apagada, conectar P2 a I0.7 (como en la práctica de Modbus TCP) y el DS3231 por I2C.
2. **Pasarela** (en su web):
   - IP 192.168.10.70, US915, **sub-banda 2 (canales 8–15 y 65)**;
   - servidor **192.168.10.1**, puertos 1700/1700, y *Set Gateway*;
   - en ChirpStack, la pasarela debe aparecer «en línea» en menos de 1 minuto. Si no, revisar `docker logs l10-gateway-bridge`: si no llegan tramas, el problema es de red o de cortafuegos; si llegan, es de región.
3. Cargar el firmware y abrir el monitor serie. Comprobar que la placa responde al comando `?`.
4. ⚠ **Hora:** en la L10, el DS3231 del PLC **no respondió**. Sin hora válida, `ts_nodo` son segundos desde el arranque y la **antigüedad del tablero saldría absurda**, porque se calcula con `ts_nodo` (Paso 26). Si `?` dice `arranque`, hay dos opciones:
   - revisar el cableado I2C del DS3231;
   - ejecutar `hora <unix>` con el valor de PowerShell `[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()`. Esta hora se pierde al reiniciar.
5. ⚠ **Escala de I0.7:** el firmware supone 0–4095. Con P2 al máximo, `?` debe mostrar un valor crudo cercano a 4095. Si el máximo ronda 2047, cambiar `ADC_MAX` a 2047.0.
6. Unión y diagnóstico (Paso 20). Si no aparece ninguna trama en ChirpStack, el fallo es de sub-banda o de pasarela; si aparece y la rechaza, es de claves.
7. **Paso 21:** seguir el dato en dos sitios:
   - el objeto decodificado en ChirpStack;
   - el broker: `docker exec tab-broker mosquitto_sub -h localhost -t 'application/+/device/+/event/up' -v`.
8. **Plan B** si el RN2903 no se une (avisar al docente y declararlo): una Heltec V3, con el firmware de la L10, que reutiliza la trama.

**Evidencias de F3:**
- la pasarela en línea;
- los eventos join y up;
- un ascendente con su objeto decodificado;
- `mosquitto_sub` recibiendo el mismo mensaje;
- el monitor serie del nodo, con el mismo valor.

---

### F4 · Node-RED: tablero único (Pasos 23-28)

1. Paletas: **node-red-contrib-opcua** y **node-red-dashboard**. Ya están instaladas en el Node-RED del ot-lab del PC de Luis; en otro PC, se instalan desde el gestor de paletas.
2. Crear el archivo de credenciales de Odoo **fuera del repositorio**: `ot-lab/nodered-data/odoo_credenciales.json` con este contenido:
   ```json
   {"db": "banco", "user": "<usuario de Odoo>", "password": "<contraseña de Odoo>"}
   ```
3. Importar `nodered/flows.json` (menú → Importar) y desplegar. El flujo trae:
   - **Pestaña «Supervisión» (Nivel 2):**
     - suscripción OPC UA a `ns=2;s=Bombeo.*` en `opc.tcp://172.28.0.21:4840/lab/` (desde el contenedor se usa la IP del contenedor, no `localhost`), publicada en `planta/bombeo/presion|bomba|alarma`;
     - el trío de la L10 (entrada `application/+/device/+/event/up` → traducción → `planta/lorawan/temperatura|nivel|alarma|calidad`, sin renombrar);
     - la lectura periódica de `Bombeo.Presion` para la vigilancia (Paso 27);
     - las antigüedades y el aviso «sin datos».
   - **Pestaña «Gestión» (Nivel 3):** reglas R1 y R2 y la llamada a Odoo (§F5).
   - **Tablero `/ui`, página «Planta»:** grupos «EB-01 Bombeo» y «TR-01 Tanque», cada uno con su antigüedad y su aviso «sin datos», y un grupo «Odoo · solicitudes».
4. **Límites de «sin datos» (justificarlos en el informe):**
   - **Bomba, 5 s:** se lee cada 1 s, así que son 5 lecturas perdidas.
   - **Tanque, 210 s:** el periodo es de 60 s más 10 s de jitter; es el tiempo de perder 2 tramas seguidas.
   - Para cambiarlos: editar `generar_flows.py`, ejecutar `python generar_flows.py` y volver a importar.

**Probado:**
- mover P1 cambia la presión en el tablero;
- cada ascendente cambia el nivel;
- las antigüedades se reinician con cada dato;
- al desconectar el Controllino aparece **«⛔ SIN DATOS» a los ~5 s, aunque el estado OPC UA siga en Good**. Por eso la vigilancia se hace con la marca de tiempo de origen.

**Evidencias de F4:**
- el tablero con los dos caminos y las dos antigüedades;
- el aviso «sin datos»;
- las dos pestañas;
- `docker exec tab-broker mosquitto_sub -h localhost -t 'planta/#' -v`;
- el `flows.json` exportado.

---

### F5 · Odoo: de la alarma a la solicitud (Pasos 29-37)

1. Ejecutar `python odoo/odoo_setup.py`. Pide usuario y contraseña (no están en el repositorio), crea la base `banco`, instala Mantenimiento y crea **B-101 Bomba de impulsión** y **TR-01 Tanque de reserva**; al final imprime sus ids.
   - En el PC de Luis los ids son **B-101 = 1** y **TR-01 = 2**.
   - Si en otro PC salen distintos, cambiar `EQUIPO_B101` y `EQUIPO_TR01` en `generar_flows.py` y regenerar.
2. El flujo de «Gestión» usa solo nodos de serie (`function` → `http request` → `function`), contra `http://host.docker.internal:8069/jsonrpc`:
   - `common.login` una sola vez (el `uid` se guarda en el contexto del flujo);
   - **antirrepetición:** `search_count` sobre `maintenance.request` con el dominio `[['equipment_id','=',id], ['stage_id.done','=',False]]`;
   - solo si la cuenta da 0: `create` con `name`, `equipment_id`, `maintenance_type='corrective'`, `priority` y `description` (Tabla PF.6);
   - eco en `planta/erp/solicitud` y en el tablero.
3. **Reglas:**
   - **R1:** `Bombeo.Alarma = 1` sostenida **más de 10 s** (nodo trigger, que se cancela si la alarma vuelve a 0) crea una solicitud sobre B-101 con **prioridad '3'** y la presión.
   - **R2:** un ascendente con `alarma_temp` o `alarma_nivel` crea una solicitud sobre TR-01 con **prioridad '2'**.
4. **Paso 33:** inyección manual «Paso 33: prueba».

**Probado (ciclo del Paso 36):**

| Ensayo | Resultado |
|---|---|
| Alarma del tanque | Se crea la #1 (TR-01, prioridad 2) |
| Varios ascendentes en alarma | No se crea otra («ya hay 1 abierta → no se duplica») |
| Sobrepresión sostenida | Se crea la #2 (B-101, prioridad 3) a los ~10 s |
| Se mueve la #1 a «Repaired» y vuelve la alarma | Se crea la #3 |

**Evidencias de F5:**
- el tablero de Mantenimiento antes y después de cada ensayo;
- una solicitud abierta con todos sus campos;
- los mensajes de `planta/erp/solicitud`;
- opcional: la petición JSON-RPC en Wireshark (Paso 37).

---

### F6 · Prueba extremo a extremo y cierre (Pasos 38-42)

- **Tabla PF.7:**
  - **bomba:** fijar P1 en dos posiciones y anotar el valor en mbpoll → UaExpert → tablero;
  - **tanque:** mover P2, esperar un ascendente y anotar el valor en ChirpStack → `mosquitto_sub` → tablero;
  - **Odoo:** completar con los ensayos de F5.
- **Fallo provocado:**
  1. Desconectar el Ethernet del Controllino y anotar qué muestra cada nivel: UaExpert (valor congelado, Good, marca de tiempo detenida), tablero («sin datos») y Odoo (nada nuevo). Verificar que la bomba **sigue protegida**.
  2. Repetir apagando el nodo del tanque: «sin datos» aparece a los 210 s.
- **Pirámide CIM definitiva (Tabla PF.8 y Fig. PF.3):** cada elemento en su nivel, con su IP y su puerto. Los valores de este montaje:
  - **N0:** P1 (A0), P2 (I0.7), relés R0 y R1, pulsadores I16–I18.
  - **N1:** Controllino 192.168.10.11:502 y ESP32 PLC 14 + RN2903 (sin IP).
  - **N2:**
    - opcua-py 172.28.0.21:4840;
    - UaExpert;
    - tablero de Node-RED en :1880/ui;
    - tab-broker 192.168.1.50:1883;
    - ChirpStack :8089;
    - pasarela 192.168.10.70 (UDP 1700).
  - **N3:** Node-RED, pestaña «Gestión».
  - **N4:** Odoo :8069.

  Citar **IEC 62264-1** al justificar la pirámide.
- **Hoja PF.9:** imprimirla y llevarla a cada sesión. **Sin la firma del docente en F0–F6, el proyecto no se considera entregado.**

---

## 4. Informe (sección k)

IEEE a dos columnas, en un único PDF `PF_Apellido1_Apellido2.pdf`. Entregarlo **24 h antes** de la sesión de cierre.

| Sección | Qué lleva |
|---|---|
| Resumen | Máximo 150 palabras |
| Introducción | El caso de proceso y por qué exige dos caminos |
| Marco teórico | ≥ 4 referencias, ≥ 2 de 2020 en adelante; IEC 62264-1 es obligatoria |
| Metodología | Arquitectura, contrato de datos y pirámide propia |
| Resultados | Tablas de h) y capturas de cada fase |
| Análisis | Preguntas i.1–i.4 y j.1–j.3 |
| Conclusiones | ≥ 3, cada una con una observación propia |
| Anexos | Hoja PF.9 firmada, trazabilidad y enlace al repositorio |

Ideas que ya salen de las pruebas, para verificarlas en el real:
- **i.1:**
  - el camino cableado refresca en ~1 s, porque lo limita el ciclo de 1000 ms de opcua-py;
  - el de radio tarda hasta 70 s, porque lo limita el periodo del nodo (no la radio, que son 57–371 ms en el aire).
- **i.2:** con el PLC desconectado, OPC UA congela el valor en **Good** y solo la SourceTimestamp delata el fallo; el tablero avisa por antigüedad y la bomba sigue protegida por la lógica local.
- **i.3:** el `search_count` con `stage_id.done = False`. Sin él, una alarma de 30 min con un ascendente por minuto crearía unas 30 solicitudes.
- **i.4:** cada decisión la toma un nivel distinto.
  - parar la bomba: el Controllino (N1);
  - «sin datos»: el tablero de Node-RED (N2);
  - crear la solicitud: la pestaña «Gestión» (N3);
  - dar por reparado: una persona en Odoo (N4).
- **Observaciones:** los dos errores del Explorador OPC UA y la avería CRLF de la pila l10 (§2).

---

## 5. Repositorio (entregable 12)

- **Contenido:** esta carpeta más los archivos de composición usados y un README de réplica.
- **Sin AppKey ni contraseñas:** el `.gitignore` ya excluye `**/credenciales.h`, y las credenciales de Odoo viven en `nodered-data`, fuera del repositorio.
- **Autores:** los dos firmwares llevan en el encabezado a Luis Antonio Andrade Matute y Claudia Estefanía Padilla Guamán (entregable 4).
- **Pendiente:** crear el repositorio privado en GitHub y que los dos tengan acceso. La rúbrica pide un repositorio «de ambos integrantes».

## 6. Lista de comprobación para la sesión en el banco

- [ ] `chirpstack-docker` (la L10) apagado
- [ ] Banco virtual, ot-lab (node-red, opcua-py y opcua-explorer), pila l10 y Odoo arriba
- [ ] PC en 192.168.10.1, Controllino en .11 y pasarela en .70, todos en el switch; cortafuegos con UDP 1700 abierto
- [ ] Antena del RN2903 puesta **antes** de energizar
- [ ] Cableado de P1 a A0 y de P2 a I0.7 hecho con la **fuente apagada**; cursores nunca a 24 V
- [ ] Hora del nodo válida (`?` no debe decir `arranque`)
- [ ] Hoja PF.9 impresa
- [ ] Cada uno sabe ejecutar la demostración completa sin ayuda (Tabla PF.11)
