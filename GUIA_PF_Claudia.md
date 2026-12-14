# Proyecto final PF: guía desde cero

**Del campo al ERP: Modbus TCP, OPC UA, LoRaWAN, Node-RED y Odoo** (variante presencial, `ii-pf-presencial-v1.pdf`)

Esta guía parte de un PC con Windows en el que todavía no hay nada instalado y termina en la defensa. Los pasos (F0–F6, Paso N) siguen la numeración del enunciado. El código está en este repositorio y ya se probó en el banco virtual 3D; lo que queda es reproducirlo en tu PC y en el banco físico.

> **Modalidad.** El enunciado dice «en parejas» (pág. 1) y la rúbrica pide un repositorio «de ambos integrantes». Si el docente lo confirma como **individual**, mira el recuadro ⚑ de cada fase: cambian el nombre del dispositivo, la AppKey, los autores y el repositorio.

---

## 0. El sistema en una figura

```
CONTROL (cable)   P1 ─A0─► Controllino Mega ─Modbus TCP 502─► opcua-py ─OPC UA 4840─► Node-RED ─JSON-RPC 8069─► Odoo
MONITOREO (radio) P2 ─I0.7─► ESP32 PLC 14 + RN2903 ─LoRaWAN─► HT-M7603 ─UDP 1700─► ChirpStack ─MQTT 1883─► Node-RED
                                                        └─ o bien: gateway LoPy4 de un canal, por Wi-Fi del campus (§5.4)
```

| Fase | Qué se hace | Horas (enunciado) |
|---|---|---|
| F0 | Instalar y arrancar el entorno | 3 |
| F1 | Controllino: servidor Modbus TCP y protección local | 4 |
| F2 | Pasarela Modbus → OPC UA y validación con UaExpert | 3 |
| F3 | Nodo del tanque por LoRaWAN hasta el broker | 5 |
| F4 | Node-RED: tablero único con dos pestañas | 3 |
| F5 | Odoo: solicitud automática sin duplicados | 4 |
| F6 | Prueba extremo a extremo, tablas, pirámide e informe | 5 |

**Hitos:**
- Hito 1: F0–F2.
- Hito 2: F3–F4.
- Hito 3: F5–F6 y la validación final.

El docente firma cada fase en la hoja PF.9. **Sin esas firmas, el proyecto no se considera entregado.**

---

## 1. Instalación desde cero (una sola vez)

### 1.1 Programas
| Programa | Para qué | Notas |
|---|---|---|
| **Docker Desktop** (con WSL 2) | Todos los servidores | 16 GB de RAM recomendados y unos **30 GB libres** |
| **Git** | Clonar los entornos y el repositorio | |
| **Python 3** | Script de Odoo (`odoo/odoo_setup.py`) | No necesita librerías extra |
| **Arduino IDE 2** | Cargar el Controllino y el PLC 14 | Ver 1.2 |
| **UaExpert** | Cliente OPC UA (F2) | Cuenta gratuita de Unified Automation; alternativa: Prosys OPC UA Browser |
| **mbpoll** | Leer y escribir Modbus TCP (F1) | |
| **Wireshark** | Captura Modbus TCP (F1, Paso 10) | |

### 1.2 Arduino IDE: placas y librerías
1. *Preferences → Additional boards manager URLs*: añadir estas dos direcciones.
   - `https://apps.industrialshields.com/main/arduino/boards/package_industrialshields_index.json`
   - `https://raw.githubusercontent.com/CONTROLLINO-PLC/CONTROLLINO_Library/master/Boards/package_ControllinoHardware_index.json`
2. *Boards Manager*: instalar **industrialshields-esp32** (probado con la 2.7.1) y **CONTROLLINO_Boards**.
3. *Library Manager*: instalar **CONTROLLINO**, **Ethernet** y **RTClib** (Adafruit, con sus dependencias).
   - En el PLC 14 se usa **RTClib**, no `<RTC.h>`. En Windows, `RTC.h` choca con el `rtc.h` del SDK.

### 1.3 Entornos de Docker
En una carpeta de trabajo, abrir PowerShell:
```powershell
git clone https://github.com/Pbarbecho/ot-lab
git clone https://github.com/jeanaucapina/Practicas-Banco-Deet
git clone <URL de este repositorio> PF        # o descargarlo en ZIP
```
Si ya tienes el ot-lab o el banco de los talleres, actualízalos con `git pull`. El Explorador OPC UA (puerto 8600) solo viene en las versiones nuevas del ot-lab.

### 1.4 Arreglos obligatorios del entorno
Al montar el entorno aparecieron tres averías que **no son nuestras**. Sin estos arreglos, las fases F2 y F3 fallan.

**(a) Explorador OPC UA del ot-lab.** Con origen «pasarela Modbus» tiene dos errores:
- con tipo **UInt16**, que es el que exige la Tabla PF.2, opcua-py se cae al arrancar (`TypeError: ... __round__`);
- si el PLC deja de responder, por ejemplo en el fallo provocado, opcua-py se reinicia en bucle.

Para arreglarlo:
```powershell
cd ot-lab
git apply ..\PF\parches\ot-lab_generator_modbus.patch
```
Decláralo en el informe, en Observaciones.

**(b) ChirpStack del banco (pila l10): la base de datos no se crea.** El script `initdb` llega de git con saltos de línea de Windows. El arreglo se hace después de arrancar la pila (ver 2.4).

**(c) La pila l10 no recibe la pasarela física.** Hay que publicar el UDP 1700 en el PC (ver 2.4) y abrirlo en el cortafuegos de Windows. En PowerShell como administrador:
```powershell
New-NetFirewallRule -DisplayName "LoRaWAN UDP 1700" -Direction Inbound -Protocol UDP -LocalPort 1700 -Action Allow
```

---

## 2. F0 · Arranque del entorno (Pasos 1-4)

### 2.1 Red del banco físico
- Adaptador **USB-Ethernet del PC: 192.168.10.1/24**, conectado al switch del tablero. Internet sigue por Wi-Fi.
- Controllino en **192.168.10.11**. Pasarela HT-M7603 en **192.168.10.70**, **por cable** al switch; ya no por su propia Wi-Fi, como en la L10.
- Si tienes arrancados el `nodered` y el `mosquitto_broker` de la práctica de MQTT (red `planta_net`), elimínalos: ocupan la subred del ot-lab.
- Si tienes arrancado otro ChirpStack u otro Node-RED (por ejemplo, el de la L10), **apágalo**: chocan en los puertos 1700, 1880 y 1883.

### 2.2 Banco virtual 3D (aporta el broker `tab-broker` y su red interna)
```powershell
cd Practicas-Banco-Deet
.\lab.ps1 navegador
```
- **Nunca pulses «Preparar el tablero» en el portal**: borra las pilas de las prácticas.
- Si la construcción de la imagen web (3D) falla, el resto sirve igual. Lo único imprescindible es que `tab-broker` esté arriba (`docker ps`).

### 2.3 ot-lab (solo tres servicios)
```powershell
cd ot-lab
docker compose up -d --build node-red opcua-py opcua-explorer
```
No arranques Ignition, FUXA, OpenPLC ni Conpot. El banco conecta solo el Node-RED del ot-lab a su red, con la IP 192.168.1.203. Si no lo hace, ejecuta `.\lab.ps1 otlab` en la carpeta del banco.

### 2.4 ChirpStack propio (pila l10 del banco)
```powershell
cd Practicas-Banco-Deet\tablero
mkdir run\pc -Force
Copy-Item -Recurse practicas\L10\pc run\pc\L10
Copy-Item ..\..\PF\parches\l10_docker-compose.override.yml run\pc\L10\docker-compose.override.yml
cd run\pc\L10
docker compose -p l10 up -d
# arreglo (b): crear las extensiones que no creó el initdb y reiniciar
docker exec l10-postgres psql -U chirpstack -d chirpstack -c "create extension if not exists pg_trgm; create extension if not exists hstore;"
docker restart l10-chirpstack
```
ChirpStack queda en http://localhost:8089, con el usuario y la contraseña por defecto de la guía del banco. Cámbialos si el PC sale de la red del laboratorio.

> **Con el gateway LoPy4 (§5.4)** la región `us915_1` de esta pila tiene que estar limitada al canal 8 y sin ADR: ver `parches/l10_region_us915_1_canal_unico.md`. Para volver a la HT-M7603 se restaura el original (`region_us915_1.toml.orig_8canales`).

### 2.5 Odoo
- El enunciado pide el entorno revisado en clase con el **Ing. Galo**. Si lo tienes, arráncalo tal como quedó en esa sesión.
- Si no lo tienes, el banco trae un Odoo 17 (práctica L11):
  ```powershell
  cd Practicas-Banco-Deet\tablero
  Copy-Item -Recurse practicas\L11\pc run\pc\L11
  cd run\pc\L11
  docker compose -p l11 up -d odoo        # la primera vez descarga ~1,5 GB
  ```
- En los dos casos, Odoo queda en http://localhost:8069.

### 2.6 Verificación F0 (punto de verificación)
- En Node-RED (http://localhost:1880), un nodo MQTT apuntado a `192.168.1.50:1883` debe quedar **«connected»**.
- Una petición HTTP a `http://host.docker.internal:8069` debe devolver la página de Odoo.

**Qué mostrar:**
- `docker ps` con los contenedores;
- ChirpStack y Odoo abiertos;
- Node-RED conectado;
- el **borrador de la pirámide** subido al repositorio. Es a mano, con una IP y un puerto en cada elemento (Actividades previas, punto 4).

---

## 3. F1 · Controllino: Modbus TCP y protección (Pasos 5-10)

**Firmware:** `firmware/Controllino_Bombeo/Controllino_Bombeo.ino`. Placa **CONTROLLINO MEGA**.

| Reg. | Contenido | Acceso |
|---|---|---|
| 0 | Presión: A0 crudo 0–1023 (P1, 0–10 bar) | lectura |
| 1 | Bomba realmente en marcha (lectura de R0) | lectura |
| 2 / 3 | Tramas recibidas / respondidas | lectura |
| 4 | Orden de la bomba (relé R0) | **escritura FC6** |
| 5 | Baliza de alarma (relé R1) | lectura |

**Lógica de la bomba:**
- I16 la pone en marcha, I17 la para e I18 rearma la alarma.
- Si P1 supera **818** cuentas (8 bar), el PLC para la bomba y **enclava** la alarma (registro 5 y R1).
- La alarma solo se libera con **I18 y con P1 por debajo de 716** (7 bar).
- Mientras haya alarma, cualquier orden de marcha se ignora, venga de un pulsador o de la red.

**La «trampa del esqueleto» ya está resuelta.** La lógica corre en cada ciclo, haya o no cliente conectado. El servidor Modbus está escrito a mano y no bloquea. Si se arranca el cable, la sesión muerta se sustituye por la nueva; sin eso, el PLC no volvía a aceptar conexiones.

**Pasos:**
1. Con la **fuente apagada**, conectar:
   - P1 al cursor de A0, con los extremos como en la práctica de Modbus RTU; **el cursor nunca a +24 V**;
   - I16, I17 e I18 a los pulsadores;
   - el Ethernet al switch.
2. Cargar el firmware y abrir el monitor serie a **9600** baudios. El comando `?` muestra la IP, la presión, la orden, R0 y la alarma.
3. Comprobar con P1: el valor máximo tiene que **superar 818**. Si no llega, no se puede demostrar el disparo.
4. Leer los registros 0 a 5 y mover P1:
   ```
   ping 192.168.10.11
   mbpoll -m tcp -a 1 -r 1 -c 6 -t 4 192.168.10.11
   ```
   mbpoll cuenta desde 1: `-r 1` es el registro 0.
5. Escribir la orden de marcha y **escuchar el relé** (antes, revisar qué carga tiene R0). Según la versión, mbpoll escribe con FC6 o con FC16; el firmware acepta las dos.
   ```
   mbpoll -m tcp -a 1 -r 5 -t 4 192.168.10.11 1
   ```
6. **Autonomía:** desconectar el Ethernet y repetir marcha, paro y disparo con P1. Todo debe seguir funcionando.
7. **Wireshark** en el adaptador del banco, con el filtro `mbtcp`.

**Qué mostrar:**
- mbpoll cambiando con P1;
- el clic del relé con la escritura;
- el disparo sin red;
- la captura de Wireshark.

> ⚑ Si es individual: cambiar los autores en el encabezado del `.ino` (entregable 4).

---

## 4. F2 · OPC UA y UaExpert (Pasos 11-15)

1. Comprobar que el parche de 1.4 (a) está aplicado.
2. Abrir http://localhost:8600, pestaña **Editor**. Crear el objeto **`Bombeo`** con 4 variables **UInt16, solo lectura**. En todas, el origen es «pasarela Modbus» contra el equipo **192.168.10.11**, puerto 502, unidad 1, tabla holding registers.

   | Variable | Registro |
   |---|---|
   | `Presion` | 0 |
   | `BombaMarcha` | 1 |
   | `Bomba` | 4 |
   | `Alarma` | 5 |

   Es lo mismo que `opcua/objeto_Bombeo.json`. Pulsar **«Guardar y reiniciar opcua-py»**.
3. En la pestaña **Cliente**, leer `Bombeo.Presion` mientras se mueve P1. Debe cambiar en menos de 2 s.
   - Si no cambia, repetir mbpoll con opcua-py **detenido**: el Controllino atiende a un solo cliente a la vez.
4. Conectar **UaExpert** a `opc.tcp://localhost:4840/lab/` (con la barra final), política None y usuario anónimo.
   - Recorrer Root → Objects → Bombeo.
   - En *Attributes*: NodeId `ns=2;s=Bombeo.Presion`, tipo UInt16 y acceso CurrentRead.
   - Llevar las variables al *Data Access View*.
5. **Paso 14:** escribir `Bombeo.Bomba` desde UaExpert. Esperado: **`BadNotWritable`** y el relé no se mueve. Esta pasarela solo sube datos.
6. **Paso 15:** con la suscripción activa, desconectar el cable del Controllino. Esperado, según la prueba en el banco virtual:
   - el valor **se congela** y el estado **sigue en Good**;
   - la **SourceTimestamp deja de avanzar**, y es lo único que delata el fallo;
   - alguna sesión puede expirar mientras dura el corte;
   - al reconectar, se recupera en menos de 15 s.

**Qué mostrar:** las **4 capturas** de UaExpert (árbol, atributos, Data Access View en Good cambiando con P1, y resultado de la escritura) y lo observado en el fallo provocado.

---

## 5. F3 · Tanque por LoRaWAN (Pasos 16-22)

### 5.1 ChirpStack (http://localhost:8089)
1. **Applications → Add:** `banco-l10`.
2. **Device profiles → Add:** `us915-fsb2-banco`.

   | Campo | Valor |
   |---|---|
   | Region | US915 |
   | **Region configuration** | **`us915_1`** (sub-banda 2; es lo que más falla) |
   | **MAC version** | **LoRaWAN 1.0.2** (el RN2903 no soporta la 1.0.4 de las Heltec) |
   | **Regional parameters revision** | **B** |
   | Join | OTAA |
   | Codec | *JavaScript functions*: pegar `chirpstack_decoder.js` (o `tablero/practicas/L10/pc/decodificador.js` del banco, que es equivalente) |

3. **Gateways → Add:** el ID de la etiqueta de la HT-M7603 del banco. La del banco de Luis es `40D63CFFFE8113AD`; la otra HT-M7603 del laboratorio, la «TTS», es del docente y **no se toca**.
4. **Devices → Add**, en `banco-l10` con el perfil anterior.
   - *Name* en formato **nombre-apellido**.
   - *DevEUI* = el del RN2903. El firmware lo imprime al arrancar («DevEUI para ChirpStack»). El del PLC del banco de Luis es `0004A30B0114531A`.
   - En *OTAA keys*, **generar una AppKey** y copiarla.

> ⚑ Si es individual o si se usa otro PLC: tu propio nombre de dispositivo, tu AppKey y tu `credenciales.h`. Un mismo DevEUI no puede estar en dos ChirpStack a la vez si los dos reciben de la misma pasarela.

### 5.2 Firmware del nodo
- **Archivo:** `firmware/Nodo_Tanque_TR01/Nodo_Tanque_TR01.ino`.
- **Placa:** *14 IOS PLC Family*, *ESP32 PLC 14*, *v4*, **Extension module 1 = LoRa (America)**. Si falta esto último, el compilador da un `#error`.
- **Credenciales:** copiar `credenciales.example.h` como **`credenciales.h`** y rellenar `APP_KEY_HEX`. Si `DEV_EUI_HEX` se deja vacío, se usa el EUI de fábrica. `credenciales.h` está en `.gitignore`: **nunca se sube**.
- **Qué cambia respecto a la L10 (Paso 19):** el nodo **lee el nivel en I0.7** y **calcula él mismo** las alarmas (temperatura fuera de [5, 30] °C, nivel fuera de [20, 90] %). La trama de 9 B, el FPort 1 y el decodificador son los de la L10.
- **Temperatura fija:** 22,0 °C, porque el banco solo tiene dos potenciómetros. **Hay que declararlo en el informe.** Con `temp 35` se fuerza la alarma de temperatura.
- **Periodo:** 60 s más 0–10 s aleatorios. En el informe hay que declararlo y explicar por qué un nodo así no transmite continuamente: ciclo de trabajo del 1 %, uso justo y batería (Paso 22).
- **Comandos serie** (115200 baudios): `?`, `tx`, `periodo <s>`, `modo exc`, `dr <0-3>`, `hora <unix>`, `temp <°C>`, `raw <cmd>`.

### 5.3 En el banco
1. **Atornillar la antena ANTES de energizar.** Sin antena, el RN2903 se destruye.
2. Con la fuente apagada, conectar:
   - P2 al cursor de I0.7, como en la práctica de Modbus TCP;
   - el DS3231 al I2C.
3. **Pasarela** (en su web):
   - IP 192.168.10.70, US915, **canales 8–15 y 65**;
   - servidor **192.168.10.1**, puertos 1700/1700;
   - pulsar *Set Gateway*.

   La pasarela debe aparecer «en línea» en menos de 1 minuto. Si no aparece, revisar `docker logs l10-gateway-bridge`:
   - no llegan tramas: el problema es de red o de cortafuegos;
   - llegan tramas: el problema es de región.
4. Cargar el firmware y ejecutar `?` en el monitor serie. Revisar dos cosas:
   - **Hora:** si dice `arranque`, el DS3231 no responde; en la L10 tampoco respondió. Sin hora válida, la *antigüedad* del tablero sale absurda. Hay dos salidas:
     - revisar el cableado I2C;
     - escribir `hora <unix>`, con el valor que da PowerShell `[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()`. Esta hora se pierde al reiniciar.
   - **Escala de I0.7:** con P2 al máximo, el valor crudo debe ser cercano a 4095. Si ronda 2047, cambiar `ADC_MAX` a 2047.0.
5. **Unión (Paso 20):**
   - si no aparece ninguna trama en ChirpStack, el problema es de sub-banda o de pasarela;
   - si la trama aparece y se rechaza, son las claves o el perfil.
   - Si ChirpStack dice «DevNonce already used», pulsar *Flush OTAA device-nonces* en el dispositivo.
6. **Paso 21:** seguir el dato en dos sitios.
   - En ChirpStack: el objeto decodificado del ascendente.
   - En el broker:
     ```
     docker exec tab-broker mosquitto_sub -h localhost -t 'application/+/device/+/event/up' -v
     ```
7. **Plan B (Paso 22):** si el RN2903 no se une, avisar al docente y usar una **Heltec V3** con tu firmware de la L10. La trama es la misma; declararlo en el informe.

**Qué mostrar:**
- la pasarela en línea;
- los eventos join y up;
- un ascendente con su objeto decodificado, igual a lo que imprime el monitor serie;
- el mismo mensaje en `mosquitto_sub`.

### 5.4 Gateway alternativo: LoPy4 de un canal
Si no se usa la HT-M7603, el gateway puede ser un **Pycom LoPy4** con el firmware `lora_dashboard`. Lo que se sabe de él está en `BITACORA.md` (2026-12-11), y sus respaldos en `respaldos_lopy/`, que no van a git.

**Qué es:**
- Un gateway LoRaWAN de **un solo canal**: escucha **903,9 MHz (canal 8), SF10, 125 kHz** y transmite las bajadas por RX1 (923,3 MHz, SF10, 500 kHz).
- Se conecta por **Wi-Fi** («Red abierta UCUENCA»), no por el switch 192.168.10.x, y reenvía con el protocolo UDP de Semtech a `<IP del PC>:1700`.
- Gateway EUI **`30AEA4FFFE50578C`** (el de la MAC `30:ae:a4:50:57:8c`). Se registra en ChirpStack como cualquier gateway.

**Puesta en marcha:**
1. Ver la IP del PC en la Wi-Fi del campus (`ipconfig`). **Cambia con DHCP**: revisarla cada sesión.
2. Apuntar el gateway al PC, por la consola serie (115200 baudios) o por su web (`https://<IP del LoPy>/`, sección «Servidor LoRaWAN»):
   ```
   lns <IP del PC>        # p. ej. lns 10.26.21.10
   status                 # debe decir rx 903.900 MHz SF10 BW125 iq=0
   ```
   Si el modo de radio no es ese, se fija con `gw 903.9 10 125 0`.
3. Región `us915_1` limitada al canal 8 y sin ADR (`parches/l10_region_us915_1_canal_unico.md`).
4. En unos 30 s, `docker logs l10-gateway-bridge` debe mostrar `stats` del EUI `30aea4fffe50578c`.

**Lo que cambia en el nodo:**
- **Un solo canal y SF10.** El nodo TR-01 lo hace con `#define CANAL_UNICO 8`. Con las Heltec (RadioLib) no hace falta tocar canales: la máscara llega en el JoinAccept. La unión tarda unos minutos, porque solo ~1 de cada 9 intentos sale por el canal 8.
- **Con SF10 caben solo 11 B.** Con la trama de 9 B y respuestas MAC pendientes, RadioLib da `-1124`. Los firmwares Heltec de la L10 ya envían una trama vacía en ese caso.
- **Ventana RX:** con este gateway las Heltec necesitan `node->scanGuardA = 50;`; sin eso no oyen el JoinAccept (`-1116`).
- **Periodo efectivo de ~39 s:** la regla del 1 % con 370 ms de tiempo en el aire. Declararlo en el informe (Paso 22).

**Sin la red del campus (en casa):** cada LoPy4 levanta su propio punto de acceso `LoPy4-LoRa` en `https://192.168.4.1`; la contraseña se imprime por serie al arrancar. Desde ahí se cambia la Wi-Fi en «Configurar hotspot». Guarda **una sola** red: en la universidad hay que volver a poner «Red abierta UCUENCA», sin contraseña. Las dos placas usan el mismo nombre de red, así que mientras configuras una, deja la otra apagada.

**Para el informe:** declarar que el gateway es de un canal, con firmware de terceros (el autor es probablemente Jean; el código fuente no está disponible), y que eso obliga a usar SF10 y un solo canal.

---

## 6. F4 · Node-RED: tablero único (Pasos 23-28)

1. En el Node-RED del ot-lab (http://localhost:1880), menú → *Manage palette* → instalar **node-red-contrib-opcua** y **node-red-dashboard**.
2. Crear el archivo de credenciales de Odoo **fuera del repositorio**: `ot-lab\nodered-data\odoo_credenciales.json` con este contenido.
   ```json
   {"db": "banco", "user": "<usuario de Odoo>", "password": "<contraseña de Odoo>"}
   ```
3. Menú → *Import* → `nodered/flows.json` → *Deploy*. El flujo trae:
   - **Pestaña «Supervisión» (Nivel 2):**
     - suscripción OPC UA a `ns=2;s=Bombeo.*` en `opc.tcp://172.28.0.21:4840/lab/`. Desde el contenedor se usa la IP del contenedor opcua-py, **no `localhost`**.
     - publicación en `planta/bombeo/presion|bomba|alarma`;
     - el trío de la L10, Parte V: `application/+/device/+/event/up` → traducción → `planta/lorawan/temperatura|nivel|alarma|calidad`;
     - la lectura periódica de `Bombeo.Presion` para la vigilancia (Paso 27);
     - las antigüedades y el aviso «sin datos».
   - **Pestaña «Gestión» (Nivel 3):** las reglas y la llamada a Odoo (F5).
   - **Tablero en http://localhost:1880/ui, página «Planta»:** grupos «EB-01 Bombeo» y «TR-01 Tanque», cada uno con su antigüedad y su aviso «sin datos», más el grupo «Odoo · solicitudes».
4. **Límites de «sin datos»** (hay que justificarlos en el informe):
   - **Bomba, 5 s:** se lee cada 1 s, así que son 5 lecturas perdidas.
   - **Tanque, 210 s:** con un periodo de 60 s más 10 s de jitter, es el tiempo de perder 2 tramas seguidas.
   - Para cambiarlos, editar `nodered/generar_flows.py`, ejecutar `python generar_flows.py` y volver a importar.
5. **Verificación:**
   - mover P1 cambia la presión del tablero;
   - cada ascendente cambia el nivel;
   - las antigüedades vuelven a 0 con cada dato;
   - al desconectar el Controllino aparece «⛔ SIN DATOS» a los ~5 s, **aunque OPC UA siga en Good**.

**Qué mostrar:**
- el tablero con los dos caminos y sus antigüedades;
- las dos pestañas;
- los tópicos vistos con este comando:
  ```
  docker exec tab-broker mosquitto_sub -h localhost -t 'planta/#' -v
  ```

---

## 7. F5 · Odoo (Pasos 29-37)

1. Ejecutar `python odoo\odoo_setup.py`. El script:
   - pide el usuario y la contraseña de Odoo (y la contraseña maestra si tiene que crear la base);
   - crea la base `banco` si no existe;
   - instala **Mantenimiento**;
   - crea **B-101 Bomba de impulsión** y **TR-01 Tanque de reserva**, e imprime sus **ids**.
2. Si los ids no son **B-101 = 1 y TR-01 = 2**, cambiar `EQUIPO_B101` y `EQUIPO_TR01` en `generar_flows.py`, regenerar e importar de nuevo. Si usas el Odoo del Ing. Galo con otra base, cámbiala también en el JSON de credenciales.
3. **Funcionamiento del flujo «Gestión».** Usa solo nodos de serie: `function` → `http request` → `function`, contra `http://host.docker.internal:8069/jsonrpc`.
   - Hace `common.login` **una sola vez** y guarda el `uid` en el contexto del flujo.
   - **Antirrepetición:** llama a `search_count` sobre `maintenance.request` con el dominio `[['equipment_id','=',id], ['stage_id.done','=',False]]`.
   - Solo si la cuenta es 0, hace `create` con `name`, `equipment_id`, `maintenance_type='corrective'`, `priority` y `description` (Tabla PF.6).
   - Publica un eco en `planta/erp/solicitud` y lo muestra en el tablero.
4. **Reglas:**
   - **R1:** `Bombeo.Alarma = 1` durante **más de 10 s** → solicitud sobre B-101 con **prioridad '3'** y la presión que la disparó.
   - **R2:** un ascendente con alarma de temperatura o de nivel → solicitud sobre TR-01 con **prioridad '2'**.
   - **Paso 33:** el botón de inyección «Paso 33: prueba» crea una solicitud de prueba.
5. **Paso 36, ciclo completo.** Esto es lo que salió en el banco virtual:

   | Ensayo | Resultado |
   |---|---|
   | Forzar la alarma del tanque con P2 | Se crea una solicitud para TR-01 |
   | Mantener la alarma varios ascendentes | No se crea otra («ya hay 1 abierta → no se duplica») |
   | Disparar la protección con P1 | A los ~10 s se crea la de B-101 |
   | Pasar la del tanque a «Repaired» y forzar la alarma de nuevo | Se crea una nueva |

**Qué mostrar:**
- el tablero de Mantenimiento antes y después de cada ensayo;
- una solicitud abierta con sus campos;
- los mensajes de `planta/erp/solicitud`;
- opcional: la petición JSON-RPC en Wireshark (Paso 37).

---

## 8. F6 · Prueba extremo a extremo y cierre (Pasos 38-42)

- **Tabla PF.7:**
  - **Bomba:** P1 en dos posiciones; anotar el valor en mbpoll, UaExpert y el tablero.
  - **Tanque:** mover P2 y esperar un ascendente; anotar el valor en ChirpStack, `mosquitto_sub` y el tablero.
  - **Odoo:** los ensayos de F5.
- **Fallo provocado:**
  1. Desconectar el Ethernet del Controllino. Anotar qué muestran UaExpert, el tablero y Odoo, y comprobar que la bomba **sigue protegida**.
  2. Repetir apagando el nodo del tanque.
- **Pirámide CIM definitiva (Tabla PF.8 y Fig. PF.3).** Una página con IP, puerto y protocolo en cada frontera, y una frase por nivel. Hay que citar **IEC 62264-1**. Con los valores de esta guía:
  - **N0:** P1 (A0), P2 (I0.7), relés R0 y R1, pulsadores I16–I18.
  - **N1:** Controllino 192.168.10.11:502 y ESP32 PLC 14 + RN2903.
  - **N2:** opcua-py 172.28.0.21:4840, UaExpert, tablero en :1880/ui, tab-broker 192.168.1.50:1883, ChirpStack :8089 y la pasarela 192.168.10.70.
  - **N3:** Node-RED, pestaña «Gestión».
  - **N4:** Odoo :8069.
- **Demostración (Tabla PF.11):** ensayarla entera al menos una vez. El docente puede pedir cualquier punto.

---

## 9. Informe (sección k)

- **Formato:** IEEE a dos columnas, en un solo archivo `PF_Apellido1_Apellido2.pdf`, entregado **24 h antes** de la sesión de cierre.
- **Marco teórico:** al menos 4 referencias, 2 de ellas de 2020 o posteriores. **IEC 62264-1 es obligatoria.**
- **Análisis:** responder las preguntas i.1–i.4 y j.1–j.3.
- **Conclusiones:** al menos 3, cada una respaldada por una observación propia.
- **Anexos:** la hoja PF.9 firmada, la trazabilidad y el enlace al repositorio.

**Ideas para el análisis.** Hay que **verificarlas en el banco real** antes de escribirlas:
- **i.1 (camino más rápido):** el camino cableado refresca en ~1 s, limitado por el ciclo de opcua-py. El de radio tarda hasta 70 s, limitado por el **periodo** del nodo y no por el tiempo en el aire (57–371 ms).
- **i.2 (fallo del PLC):** OPC UA congela el valor en estado **Good**; solo la SourceTimestamp delata el fallo. El tablero avisa por la antigüedad del dato, y la bomba sigue protegida por la lógica local del PLC.
- **i.3 (sin duplicados):** lo evita el `search_count` con `stage_id.done = False`. Sin él, una alarma de 30 min con un ascendente por minuto crearía unas 30 solicitudes.
- **i.4 (quién decide qué):**
  - parar la bomba: el Controllino, N1;
  - marcar «sin datos»: el tablero, N2;
  - crear la solicitud: «Gestión», N3;
  - dar el equipo por reparado: una persona en Odoo, N4.
- **Observaciones:** los dos errores del Explorador OPC UA y la avería CRLF de la pila l10 (1.4).

**Contra el plagio:** las capturas, las tablas y los valores tienen que ser **de tu banco y de tu sesión**. Las de `pruebas_banco_virtual/` son solo de referencia y **no** van al informe.

---

## 10. Lista para el día del banco
- [ ] Otros ChirpStack o Node-RED apagados (puertos 1700, 1880 y 1883 libres)
- [ ] Banco virtual, ot-lab (3 servicios), pila l10 y Odoo arriba; parche de 1.4 (a) aplicado
- [ ] PC en 192.168.10.1, Controllino en .11 y pasarela en .70, todos en el switch; UDP 1700 abierto en el cortafuegos
- [ ] Si el gateway es el LoPy4: IP del PC en la Wi-Fi del campus revisada y `lns <IP>` hecho; región `us915_1` en canal 8; `CANAL_UNICO 8` en el TR-01
- [ ] **Antena puesta antes de energizar**; cableado hecho con la fuente apagada; cursores nunca a 24 V
- [ ] El comando `?` del nodo **no** dice `arranque` (hora válida)
- [ ] `credenciales.h` y `odoo_credenciales.json` creados y **fuera de git**
- [ ] Hoja PF.9 impresa
