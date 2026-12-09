# Proyecto final PF — Informática Industrial (Universidad de Cuenca)

Responder siempre en **español**. La usuaria es Claudia Estefanía Padilla Guamán, estudiante de la maestría (MCIE). El enunciado es `ii-pf-presencial-v1.pdf` («Del campo al ERP»), en su variante presencial. El docente es Pablo Barbecho.

## Qué es el proyecto

El sistema tiene dos caminos de datos que terminan en Odoo:

```
CONTROL   P1 ─A0─► Controllino Mega 192.168.10.11:502 ─Modbus TCP─► opcua-py :4840 ─OPC UA─► Node-RED :1880 ─JSON-RPC─► Odoo :8069
MONITOREO P2 ─I0.7─► ESP32 PLC 14 + RN2903 ─LoRaWAN US915 sub-banda 2─► HT-M7603 192.168.10.70 ─UDP 1700─► ChirpStack :8089 ─MQTT─► tab-broker 192.168.1.50:1883 ─► Node-RED
```

Reglas de diseño del enunciado:
- LoRaWAN **no** cierra lazos de control ni de protección.
- La protección de la bomba vive en el PLC y funciona sin red.
- Node-RED y Odoo solo informan y proponen.

## Archivos
- `GUIA_PF_Claudia.md` explica la instalación desde cero y los pasos de cada fase (F0–F6). **Léela antes de proponer cambios.**
- `PRUEBAS_BANCO_FISICO.md` es la lista de pruebas del banco, con el resultado esperado y el obtenido en el banco virtual.
- Firmware:
  - `firmware/Controllino_Bombeo/` es el servidor Modbus TCP con la lógica de la bomba. Placa *CONTROLLINO MEGA*.
  - `firmware/Nodo_Tanque_TR01/` es el nodo LoRaWAN. Placa *14 IOS PLC Family · ESP32 PLC 14 · v4 · Extension module 1 = LoRa (America)*.
  - Los dos tienen `#define BANCO_VIRTUAL` para compilar en el banco virtual 3D.
- `opcua/objeto_Bombeo.json` es el objeto Bombeo de la Tabla PF.2.
- Node-RED:
  - `nodered/flows.json` contiene las pestañas «Supervisión» y «Gestión» y el tablero `/ui`.
  - `flows.json` se **genera** con `nodered/generar_flows.py`. Para cambiar IP, ids de equipos de Odoo o límites de «sin datos», editar el `.py` y regenerar; no tocar el JSON a mano.
- `odoo/odoo_setup.py` crea la base, instala Mantenimiento y crea los equipos B-101 y TR-01. Pide las credenciales al ejecutarse.
- `parches/` contiene los arreglos del entorno: el parche del Explorador OPC UA del ot-lab y el override del UDP 1700 de la pila l10.
- `pruebas_banco_virtual/` son capturas de referencia. **No son evidencia del informe.**

## Contrato de datos (no cambiarlo: el docente comprueba estos nombres)
- **Holding registers (base 0):** 0 = presión (0–1023), 1 = bomba en marcha (R0), 4 = orden de la bomba (FC6), 5 = alarma (R1). En OPC UA son `ns=2;s=Bombeo.Presion|BombaMarcha|Bomba|Alarma`, de tipo UInt16 y solo lectura.
- **Protección:** disparo por encima de 818 cuentas; rearme con I18 y presión por debajo de 716.
- **Trama LoRaWAN:** 9 B en FPort 1.
  - Byte 0: VER = 1, más los bits ALM_T y ALM_N.
  - Después: TEMP en décimas, NIV en décimas y TS Unix, todo en big-endian.
  - El decodificador devuelve `temperatura`, `nivel`, `alarma_temp`, `alarma_nivel`, `ts_nodo` y `ts_iso`.
  - Umbrales de alarma: temperatura fuera de [5, 30] °C; nivel fuera de [20, 90] %.
- **Tópicos MQTT:** `application/+/device/+/event/up`, `planta/lorawan/{temperatura,nivel,alarma,calidad}`, `planta/bombeo/{presion,bomba,alarma}` y `planta/erp/solicitud`.
- **Odoo:** modelo `maintenance.request`. Antes de crear una solicitud hay que hacer un `search_count` con `[['equipment_id','=',id],['stage_id.done','=',False]]`.
  - R1: bomba, prioridad '3', alarma sostenida más de 10 s.
  - R2: tanque, prioridad '2'.

## Entorno (Docker)
- **ot-lab** (`github.com/Pbarbecho/ot-lab`): `docker compose up -d --build node-red opcua-py opcua-explorer`. Explorador OPC UA en :8600.
- **Banco virtual 3D** (`github.com/jeanaucapina/Practicas-Banco-Deet`): `.\lab.ps1 navegador`. Aporta `tab-broker` y la red `tab_lan`. **Nunca** usar «Preparar el tablero» del portal: borra las pilas.
- **ChirpStack (pila l10):** se arranca desde `tablero/run/pc/L10` con `docker compose -p l10 up -d`.
  - La aplicación es `banco-l10`.
  - El perfil es `us915-fsb2-banco`: región `us915_1`, **LoRaWAN 1.0.2, Regional Parameters B** (el RN2903 no soporta la 1.0.4) y OTAA.
- **Odoo 17:** el del Ing. Galo o la pila `l11` del banco.
- Desde el contenedor de Node-RED, los servicios se llaman por estas direcciones (nunca `localhost`):
  - OPC UA: `opc.tcp://172.28.0.21:4840/lab/`;
  - Odoo: `http://host.docker.internal:8069`;
  - broker: `192.168.1.50`.
- Apagar todo al terminar: `docker compose stop` en cada pila. Con `stop` (o `down` sin `-v`) los datos se conservan.

## Averías conocidas (ya diagnosticadas)
1. **El Explorador OPC UA genera un opcua-py que se cae** con UInt16 desde Modbus, o cuando el PLC deja de responder. Se arregla con `git apply parches/ot-lab_generator_modbus.patch` en el ot-lab y luego `docker compose up -d --build opcua-explorer`.
2. **La pila l10 no crea sus tablas:** el script initdb tiene saltos de línea CRLF. Se arregla así:
   ```
   docker exec l10-postgres psql -U chirpstack -d chirpstack -c "create extension if not exists pg_trgm; create extension if not exists hstore;"
   docker restart l10-chirpstack
   ```
3. **La pila l10 no publica el UDP 1700.** Hay que copiar `parches/l10_docker-compose.override.yml` como `docker-compose.override.yml` en la carpeta de la pila y abrir el UDP 1700 en el cortafuegos de Windows.
4. **Otro ChirpStack u otro Node-RED encendido** choca en los puertos 1700, 1880 y 1883: hay que apagarlo.
5. **Hora del nodo:** si el DS3231 no responde, `ts_nodo` son segundos desde el arranque y la antigüedad del tablero sale absurda. Se arregla con `hora <unix>` en el monitor serie del nodo.
6. **Mientras opcua-py esté conectado, el Controllino atiende a un solo cliente.** Para usar mbpoll, detener antes opcua-py.

## Depuración LoRaWAN
1. ¿Llega algo de la pasarela? Revisar `docker logs l10-gateway-bridge`.
2. ¿Llega el JoinRequest? Revisar `docker logs l10-chirpstack`, buscando el DevEUI.
3. Interpretar lo que se ve:
   - Ninguna trama: el problema es de sub-banda o de pasarela.
   - Trama rechazada: AppKey o perfil.
   - «DevNonce already used»: usar *Flush OTAA device-nonces*.
   - «region config ID does not match»: el perfil no está en `us915_1`.

## Reglas
- **Claves y contraseñas:** `credenciales.h` (AppKey) y `odoo_credenciales.json` **nunca** van a git ni a capturas. El `.gitignore` ya los excluye. No copiar claves en este archivo, en commits ni en mensajes.
- **Evidencias:** el informe y la hoja PF.9 se basan **solo en mediciones del banco físico**. No inventar valores, no rellenar tablas con datos del banco virtual y no presentar como medido algo que no se midió. El enunciado pone cero a los trabajos «sin verificación experimental».
- **Autoría:** el código de este repositorio se escribió y probó antes, en el banco virtual. Si el trabajo resulta individual, hay que declarar en el informe el origen del código y poner los autores correctos en los encabezados. No atribuir trabajo a quien no lo hizo.
- **Seguridad eléctrica:**
  - Antena de 915 MHz puesta **antes** de energizar el RN2903.
  - Cablear solo con la fuente del tablero apagada.
  - El cursor de un potenciómetro nunca va a +24 V.
  - Antes de escribir por red el registro 4, comprobar qué carga hay en R0.
- **No tocar** la pasarela «TTS» del laboratorio (`40D63CFFFE8411DB`), que usa el docente, ni dispositivos o PLC de otros bancos.
