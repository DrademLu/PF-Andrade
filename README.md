# PF — Del campo al ERP (Informática Industrial, Universidad de Cuenca)

Proyecto final individual de **Luis Antonio Andrade Matute** (MCIE). Un dato de campo sube por dos caminos hasta convertirse en una solicitud de mantenimiento en Odoo, sobre la pirámide IEC 62264-1:

```
CABLE   modbus-sim ─Modbus TCP─► OpenPLC ─Modbus TCP─► opcua-py ─OPC UA─► Node-RED ─JSON-RPC─► Odoo 17
RADIO   Heltec V3 ─LoRa 903,9 MHz─► LoPy4 ─UDP 1700─► ChirpStack ─MQTT─► tab-broker ─► Node-RED
```

Las reglas de diseño son tres:
- LoRaWAN no cierra lazos de control.
- La protección de la bomba vive en el PLC y funciona sin red.
- Node-RED y Odoo solo informan y proponen.

**Documentos:**
- El informe está en [`ReporteLatex/main.pdf`](ReporteLatex/main.pdf).
- Las tablas medidas están en [TABLAS_PF.md](TABLAS_PF.md) y la pirámide en [PIRAMIDE_PF.md](PIRAMIDE_PF.md).
- La bitácora de sesiones está en [BITACORA.md](BITACORA.md) y el índice de evidencias en [EVIDENCIAS_PF.md](EVIDENCIAS_PF.md).

---

## 1. Componentes y direcciones

| Contenedor / equipo | Pila (proyecto Docker) | Nivel | Función | Dirección |
|---|---|---|---|---|
| `modbus-sim` | ot-lab | N0 | campo simulado: presión P1 (HR0), pulsadores (HR1–3), bomba y baliza (bobinas 0–1) | 172.28.0.30:5020 |
| Heltec WiFi LoRa 32 V3 | — (físico) | N0 | nodo LoRaWAN del tanque TR-01 (nivel y temperatura) | radio 903,9 MHz, SF10 |
| `openplc` | ot-lab | N1 | lógica y protección de la bomba (`otlab/bombeo.st`, ciclo de 100 ms) | 172.28.0.10:502, web :8080 |
| `opcua-py` | ot-lab | N2 | pasarela Modbus → OPC UA, objeto `Bombeo` | `opc.tcp://172.28.0.21:4840/lab/` |
| `opcua-explorer` | ot-lab | — | genera `opcua-py` a partir del modelo | http://localhost:8600 |
| LoPy4 (EUI `30AEA4FFFE50578C`) | — (físico) | N2 | gateway de un canal; sale por la Wi-Fi del campus | consola serie COM17, 115200 baudios |
| `l10-chirpstack`, `l10-gateway-bridge`, `l10-postgres`, `l10-redis` | l10 (banco) | N2 | servidor de red LoRaWAN | http://localhost:8089 · UDP 1700 |
| `tab-broker` | tablero (banco) | N2 | broker MQTT | 192.168.1.50:1883 (red `tab_lan`) |
| `node-red` | ot-lab | N2/N3 | pestañas «Supervisión» (SCADA) y «Gestión» (reglas R1 y R2) | http://localhost:1880, tablero `/ui` · 172.28.0.52 y 192.168.1.203 |
| `l11-odoo`, `l11-odoo-db` | l11 (banco) | N4 | Odoo 17, Mantenimiento, base `banco` | http://localhost:8069 |
| `conpot` | ot-lab | — | honeypot (seguridad) | 172.28.0.90 (Modbus :5020, S7 :10201) |
| `opc-plc` | ot-lab | — | servidor OPC UA con Basic256Sha256 (prueba G5) | 172.28.0.20:50000 |
| `campo-pf` | — (auxiliar) | — | `python:3.12-slim` en la red del ot-lab con `otlab/` montado en `/w`; desde aquí se lanzan los scripts | 172.28.0.2 |

Redes Docker:
- `ot-lab_ot-lab` (172.28.0.0/24), la del ot-lab.
- `tab_lan` (192.168.1.0/24), la del banco virtual.

Node-RED está en las dos redes y llega a Odoo por `http://host.docker.internal:8069`.

Repositorios externos:
- ot-lab: `github.com/Pbarbecho/ot-lab`.
- Banco virtual: `github.com/jeanaucapina/Practicas-Banco-Deet`. Aporta `tab-broker` y las pilas l10 y l11 en `tablero/run/pc/`.

---

## 2. Requisitos del PC

- Windows con **Docker Desktop**, **Python 3.11 o superior** (`pip install pyserial`) y PowerShell 5.1.
- Arduino IDE para la Heltec: placa *Heltec WiFi LoRa 32 (V3)* y bibliotecas **RadioLib 8.0.0** y **U8g2**.
- Cortafuegos de Windows con el **UDP 1700 abierto** hacia el PC, que es por donde entra el gateway.

---

## 3. Instalación (una sola vez)

1. **ot-lab:**
   ```powershell
   git apply <repo>\parches\ot-lab_generator_modbus.patch       # en la carpeta del ot-lab
   copy <repo>\otlab\server.json modbus\server.json             # mapa de registros del campo
   docker compose up -d --build modbus-sim openplc opcua-explorer node-red conpot opc-plc
   ```
2. **OpenPLC** (http://localhost:8080, usuario `openplc`, contraseña `openplc`):
   - cargar `otlab/bombeo.st`;
   - dar de alta el esclavo `EB01_campo`: 172.28.0.30:5020, FC3 de HR0–3 hacia %IW100–103 y FC15 de las bobinas 0–1 desde %QX100.0/.1;
   - pulsar *Start PLC*. Todo esto también se puede hacer con `otlab/openplc_web.py` (`upload`, `add`, `start`).
3. **OPC UA:** en el Explorador (http://localhost:8600), importar `opcua/objeto_Bombeo.json` y generar `opcua-py`.
4. **Banco virtual:** `.\lab.ps1 navegador` levanta `tab-broker` y la red `tab_lan`. **Nunca** usar «Preparar el tablero» del portal, porque borra las pilas. Después, conectar Node-RED a la red del banco:
   ```powershell
   docker network connect --ip 192.168.1.203 tab_lan node-red
   ```
5. **ChirpStack (l10):**
   - en `tablero/run/pc/L10`, copiar `parches/l10_docker-compose.override.yml` como `docker-compose.override.yml` y ejecutar `docker compose -p l10 up -d`;
   - limitar la región `us915_1` a un canal (`parches/l10_region_us915_1_canal_unico.md`);
   - crear el perfil `us915-heltec-104` (LoRaWAN 1.0.4, RP002-1.0.3, OTAA, codec `chirpstack_decoder.js`);
   - registrar el gateway `30AEA4FFFE50578C` y el dispositivo de la Heltec.
6. **Odoo (l11):** en `tablero/run/pc/L11`, `docker compose -p l11 up -d`, y luego `python odoo/odoo_setup.py`. El script crea la base `banco`, instala Mantenimiento y crea los equipos B-101 (id 1) y TR-01 (id 2). Pide las credenciales al ejecutarse.
7. **Credenciales para Node-RED:** crear `ot-lab/nodered-data/odoo_credenciales.json` con `{"db": "banco", "user": "...", "password": "..."}`. Ese archivo está fuera de este repositorio.
8. **Flujos de Node-RED:** hacen falta las paletas `node-red-contrib-opcua` y `node-red-dashboard`. Para generar y desplegar los flujos:
   ```powershell
   python nodered\generar_flows.py nodered\flows.json
   python nodered\desplegar_flows.py nodered\flows.json
   ```
   `flows.json` se genera con ese script, así que no hay que editarlo a mano. Las IP y los ids de los equipos se cambian en `generar_flows.py`.
9. **Contenedor auxiliar** (desde la carpeta del repositorio):
   ```powershell
   docker run -d --name campo-pf --network ot-lab_ot-lab -v "${PWD}\otlab:/w" python:3.12-slim sleep infinity
   docker exec campo-pf pip -q install pymodbus requests asyncua cryptography
   ```
10. **Heltec:**
    - abrir `firmware/NodoHeltec_TR01/NodoHeltec_TR01.ino` con la placa *Heltec WiFi LoRa 32(V3)* (core esp32 3.x);
    - copiar `credenciales.example.h` como `credenciales.h` y poner la AppKey que muestra ChirpStack;
    - ajustar `DEVEUI_ESPERADO` al DevEUI de la placa, que el nodo imprime al arrancar;
    - grabar la placa con la antena conectada.

---

## 4. Arranque en cada sesión

```powershell
# 1. Contenedores (Docker Desktop abierto)
docker start modbus-sim openplc opcua-py opcua-explorer conpot opc-plc node-red campo-pf tab-broker `
             l10-postgres l10-redis l10-chirpstack l10-gateway-bridge l11-odoo-db l11-odoo

# 2. OpenPLC arranca detenido después de cada reinicio
docker exec campo-pf python /w/openplc_web.py start

# 3. Gateway LoPy4: la IP del PC en la Wi-Fi del campus cambia (DHCP)
ipconfig                                  # anotar la IPv4 de la Wi-Fi
# en la consola serie del LoPy4 (COM17, 115200 baudios, DTR activo y RTS inactivo): lns <IP del PC>  y luego  status

# 4. Visor 3D (servidor :8765 y vigía de Conpot)
powershell -ExecutionPolicy Bypass -File presentacion\abrir.ps1
```

Para comprobar que todo está bien:
- `docker exec campo-pf python /w/campo.py plc` devuelve los HR 0–5.
- En http://localhost:1880/ui la cadena aparece en verde.
- El visor dice **EN VIVO**. Si dice DEMOSTRACIÓN, Node-RED no responde y los valores que muestra son simulados.

| Interfaz | URL |
|---|---|
| Visor 3D (gemelo digital) | http://127.0.0.1:8765/presentacion/ |
| Tablero Node-RED | http://localhost:1880/ui (editor: http://localhost:1880) |
| ChirpStack | http://localhost:8089 |
| Odoo → Mantenimiento | http://localhost:8069 |
| OpenPLC | http://localhost:8080 |
| Explorador OPC UA | http://localhost:8600 |

---

## 5. Pruebas

Todas se lanzan desde PowerShell, en la carpeta del repositorio. Antes de probar R1 o R2, conviene cerrar (pasar a *Reparado*) las solicitudes abiertas de B-101 y TR-01 en Odoo. Si no, la antirrepetición responde «no se duplica».

En una terminal aparte, el eco de cada solicitud creada:
```powershell
docker exec tab-broker mosquitto_sub -h localhost -t planta/erp/solicitud -v
```

| Fase | Qué prueba | Comando |
|---|---|---|
| F1 | Lectura de HR0–5 del PLC | `docker exec campo-pf python /w/campo.py plc` |
| F1 | Marcha, disparo por encima de 818 y rearme por debajo de 716 | `campo.py presion 600` → `marcha` → `presion 900` → `plc` → `presion 600` → `rearme` (cada uno con `docker exec campo-pf python /w/...`) |
| F1 | Secuencia completa de protección | `docker exec campo-pf sh /w/prueba_proteccion.sh` |
| F2 | 4 variables OPC UA en Good y escritura rechazada | `docker exec campo-pf python /w/leer_opcua.py` |
| F3 | Consola de la Heltec sin reiniciarla | `python otlab\heltec_consola.py COM6 120` |
| F3 | Tópicos de la planta | `docker exec tab-broker mosquitto_sub -h localhost -t "planta/#" -v` |
| F5 · R1 | Alarma de la bomba de más de 10 s → solicitud en B-101 | `powershell -ExecutionPolicy Bypass -File otlab\prueba_r1_bomba.ps1` |
| F5 · R2 | Nivel 95 % en la Heltec → solicitud en TR-01 | `powershell -ExecutionPolicy Bypass -File otlab\prueba_r2_tanque.ps1 -Puerto COM6` |
| F5 | Solicitudes de Odoo (sin mostrar credenciales) | `docker run --rm -v "<ot-lab>\nodered-data:/data:ro" -v "${PWD}\otlab:/w" python:3.12-slim python /w/odoo_solicitudes.py` |
| F6 | Corte PLC → SCADA: «sin datos» y protección sin red | `powershell -ExecutionPolicy Bypass -File otlab\prueba_f6.ps1` |
| PF.7 | Tiempos del camino cableado | `powershell -ExecutionPolicy Bypass -File otlab\pf7_bomba.ps1 -Valores 400,800` |
| G5 | OPC UA cifrado (Basic256Sha256) | `docker exec campo-pf python /w/opcua_cifrado.py` |
| H1 | Reconocimiento de la red OT | `docker run --rm --network ot-lab_ot-lab alpine sh -c "apk add -q nmap && nmap -sT -Pn -p 502,4840,5020,8080,10201 --open 172.28.0.0/24"` |
| H2 | Ataque Modbus al honeypot (se ve en el visor) | `docker exec campo-pf python /w/attack_modbus.py 172.28.0.90 5020` |

> **Antes de escribir el HR4 por red, revisa qué carga hay conectada en R0.** En el ot-lab R0 está simulado, pero en un banco físico mueve una carga real.

---

## 6. Visor 3D

`presentacion/` es una página web hecha con Three.js:
- dibuja la pirámide IEC 62264-1 con cada equipo, su IP y sus enlaces animados por protocolo;
- incluye un gemelo digital: la bomba con manómetro, el tanque con nivel y termómetro, las tendencias y las tarjetas de Odoo, incluida «No se duplica».

**Datos:**
- Lee `GET http://localhost:1880/pf/estado` (Node-RED, pestaña «Supervisión») una vez por segundo.
- El tráfico que registra Conpot llega por `POST /pf/seguridad`, que alimenta `otlab/vigia_conpot.py`.
- Es de solo lectura: no escribe en el PLC ni en Odoo.

**Controles:**
- ← / → para recorrer los pasos, y las teclas 0–6 para ir a las fases F0–F6.
- «▶ Auto» para el recorrido automático.
- Clic en un equipo para ver su ficha y sus evidencias. Esc cierra la captura ampliada.
- Se puede entrar directamente en un paso con la URL, por ejemplo `#Vivo`, `#F3` o `#Seg`.

---

## 7. Apagado

```powershell
docker stop $(docker ps -q)
Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | ? { $_.CommandLine -match 'http.server 8765|vigia_conpot' } | % { Stop-Process -Id $_.ProcessId }
```

Con `stop` los datos de ChirpStack, Odoo y Node-RED se conservan. **No** usar `docker compose down -v`, que borra los volúmenes.

---

## 8. Averías conocidas

| Síntoma | Causa y solución |
|---|---|
| Bomba en 0 con calidad Good | OpenPLC detenido: `docker exec campo-pf python /w/openplc_web.py start` |
| No llegan uplinks; la Heltec da `-1116` en el join | Cambió la IP del PC: `lns <IP>` en el LoPy4. Abrir también el UDP 1700 en el cortafuegos. |
| La unión tarda varios intentos | Es normal con un gateway de un canal: solo llegan los JoinRequest emitidos en el canal 8. |
| La Heltec da `-1124` | Respuestas MAC pendientes con SF10: el firmware envía una trama vacía. |
| Las tablas de l10 no existen | El initdb tiene CRLF. Se arregla con `docker exec l10-postgres psql -U chirpstack -d chirpstack -c "create extension if not exists pg_trgm; create extension if not exists hstore;"` y luego `docker restart l10-chirpstack`. |
| `opcua-py` se cae con UInt16 o al caer el PLC | Falta `parches/ot-lab_generator_modbus.patch`. |
| Choque en los puertos 1700, 1880 o 1883 | Hay otro ChirpStack, Node-RED o Mosquitto encendido (por ejemplo `chirpstack-docker-*`): apagarlo. |
| Abrir el monitor serie reinicia la Heltec | Pasa por DTR y RTS: usar `otlab\heltec_consola.py`. |

---

## 9. Estructura del repositorio

| Carpeta / archivo | Contenido |
|---|---|
| `otlab/` | campo (`campo.py`, `server.json`), programa del PLC (`bombeo.st`), scripts de prueba y seguridad, consola de la Heltec y del LoPy4 |
| `nodered/` | `generar_flows.py` (fuente), `flows.json` (generado), `desplegar_flows.py` |
| `opcua/` | modelo del objeto `Bombeo` para el Explorador |
| `odoo/` | `odoo_setup.py` (base, Mantenimiento y equipos) |
| `chirpstack_decoder.js` | decodificador de la trama de 9 B (FPort 1) |
| `parches/` | arreglos del entorno: ot-lab, override de l10 y región de un canal |
| `presentacion/` | visor 3D y gemelo digital |
| `Evidencias/` | capturas, pcap y registros con hora (los usa el informe) |
| `ReporteLatex/` | informe en LaTeX y su PDF |
| `informe/figuras/` | fuente de la pirámide (draw.io y su generador) |
| `firmware/NodoHeltec_TR01/` | firmware de la Heltec V3 usado en el PF (nodo TR-01, RadioLib 8.0.0) y plantilla de credenciales |
| `firmware/Controllino_Bombeo/`, `firmware/Nodo_Tanque_TR01/` | firmware del diseño anterior (Controllino y RN2903), no usado en la variante final |

Este repositorio **no contiene AppKeys ni contraseñas**. `credenciales.h` y `odoo_credenciales.json` están excluidos por `.gitignore`.
