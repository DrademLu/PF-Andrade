/*
 * ############################################################
 * ##  PLC DE BOMBEO EB-01  ·  Controllino Mega               ##
 * ##  Servidor Modbus TCP (unidad 1, puerto 502)             ##
 * ##  + lógica local de bomba con protección por sobrepresión ##
 * ############################################################
 *
 * Proyecto final PF (variante presencial) — Informática Industrial, Universidad de Cuenca
 * Autores: Luis Antonio Andrade Matute, Claudia Estefanía Padilla Guamán
 *
 * Fase 1 de la guía (Pasos 5-10). Tabla PF.2 (holding registers, base 0):
 *   [0] Presión de impulsión: A0 crudo 0-1023 (P1, 0-10 bar)          lectura
 *   [1] Bomba realmente en marcha: lectura del relé R0 (realimentación) lectura
 *   [2] mensajes Modbus recibidos   [3] mensajes Modbus respondidos   (mapa canónico, no se usan)
 *   [4] Orden de la bomba B-101 (relé R0)                             lectura/escritura FC6
 *   [5] Baliza de alarma (relé R1)                                    lectura
 *   [6..9] reservados (0)
 *
 * Lógica (patrón de la práctica Modbus RTU, Parte IV):
 *   I16 marcha, I17 paro, I18 rearme de alarma.
 *   Presión > 818 cuentas (8,0 bar) -> para la bomba y ENCLAVA la alarma (reg 5 y R1).
 *   La alarma sólo se libera con I18 Y presión < 716 cuentas (7,0 bar).
 *   La protección prevalece sobre cualquier orden, local o de red.
 *
 * LA TRAMPA DEL ESQUELETO (lámina 17): aquí la lógica NO vive dentro del bucle del cliente.
 * loop() lee entradas, aplica la lógica y actualiza salidas en CADA ciclo, y sólo después
 * atiende la red de forma no bloqueante. Con el cable desconectado todo sigue funcionando.
 *
 * El servidor Modbus TCP está escrito a mano (FC3, FC6 y FC16) sobre EthernetServer, sin
 * librerías Modbus: compila igual en el Controllino real y en el banco virtual 3D.
 *
 * Comandos por monitor serie (9600, "Nueva línea"):  ?  estado   |   reg  registros
 */
#include <Controllino.h>
#include <SPI.h>
#include <Ethernet.h>

// ---------- Red ----------
// Banco físico (Taller 3b): 192.168.10.11. Banco virtual 3D: 192.168.1.11 (descomentar la línea).
// #define BANCO_VIRTUAL
#ifdef BANCO_VIRTUAL
IPAddress ipPlc(192, 168, 1, 11);
#else
IPAddress ipPlc(192, 168, 10, 11);
#endif
byte mac[] = { 0xDE, 0xAD, 0xBE, 0xEF, 0x10, 0x11 };
const uint8_t UNIDAD = 1;
EthernetServer servidor(502);

// ---------- E/S ----------
#define PIN_P1      CONTROLLINO_A0
#define PIN_MARCHA  CONTROLLINO_I16
#define PIN_PARO    CONTROLLINO_I17
#define PIN_REARME  CONTROLLINO_I18
#define PIN_BOMBA   CONTROLLINO_R0
#define PIN_BALIZA  CONTROLLINO_R1

// ---------- Protección ----------
const uint16_t P_DISPARO = 818;   // 8,0 bar
const uint16_t P_REARME  = 716;   // 7,0 bar

// ---------- Registros ----------
const uint8_t NREG = 10;
uint16_t reg[NREG];
enum { R_PRESION = 0, R_MARCHA = 1, R_RX = 2, R_TX = 3, R_ORDEN = 4, R_ALARMA = 5 };

bool orden = false, alarma = false;
bool antMarcha = false, antParo = false;

// ======================= LÓGICA LOCAL (cada ciclo) =======================
void cicloPlc() {
  uint16_t p = analogRead(PIN_P1);
  bool marcha = digitalRead(PIN_MARCHA), paro = digitalRead(PIN_PARO), rearme = digitalRead(PIN_REARME);

  if (marcha && !antMarcha) orden = true;          // flanco de subida
  if (paro && !antParo)     orden = false;
  antMarcha = marcha; antParo = paro;

  if (p > P_DISPARO && !alarma) {                   // disparo: enclava y para
    alarma = true;
    orden = false;
    Serial.print(F("DISPARO por sobrepresion: ")); Serial.println(p);
  }
  if (alarma && rearme && p < P_REARME) {           // rearme sólo con I18 y presión baja
    alarma = false;
    Serial.println(F("Alarma rearmada"));
  }
  if (alarma) orden = false;                        // la protección prevalece

  digitalWrite(PIN_BOMBA, orden ? HIGH : LOW);
  digitalWrite(PIN_BALIZA, alarma ? HIGH : LOW);

  reg[R_PRESION] = p;
  reg[R_MARCHA]  = digitalRead(PIN_BOMBA) ? 1 : 0;  // realimentación: estado real de R0
  reg[R_ORDEN]   = orden ? 1 : 0;
  reg[R_ALARMA]  = alarma ? 1 : 0;
}

// Escritura por red de un registro (FC6/FC16). Sólo el 4 es escribible.
// Devuelve 0 si OK o el código de excepción Modbus.
uint8_t escribir(uint16_t dir, uint16_t v) {
  if (dir != R_ORDEN) return 0x02;                  // ILLEGAL DATA ADDRESS (sólo lectura)
  if (v > 1) return 0x03;                           // ILLEGAL DATA VALUE
  if (v == 1 && alarma) {                           // la protección manda: la orden se ignora
    Serial.println(F("Orden de marcha por red rechazada: alarma enclavada"));
    return 0;
  }
  orden = (v == 1);
  cicloPlc();                                       // se aplica en el acto
  return 0;
}

// ======================= SERVIDOR MODBUS TCP (no bloqueante) =======================
EthernetClient cliente;
uint8_t buf[260];
uint16_t nbuf = 0;

void responder(const uint8_t* mbap, const uint8_t* pdu, uint16_t npdu) {
  uint8_t out[260];
  memcpy(out, mbap, 4);                             // id de transacción + protocolo
  out[4] = (npdu + 1) >> 8; out[5] = (npdu + 1) & 0xFF;
  out[6] = mbap[6];
  memcpy(out + 7, pdu, npdu);
  cliente.write(out, 7 + npdu);
  reg[R_TX]++;
}

void excepcion(const uint8_t* mbap, uint8_t fc, uint8_t cod) {
  uint8_t pdu[2] = { (uint8_t)(fc | 0x80), cod };
  responder(mbap, pdu, 2);
}

void procesarTrama(const uint8_t* t) {
  reg[R_RX]++;
  const uint8_t* pdu = t + 7;
  uint8_t fc = pdu[0];
  uint16_t a = (pdu[1] << 8) | pdu[2], n = (pdu[3] << 8) | pdu[4];
  if (t[6] != UNIDAD && t[6] != 0xFF) return;       // otra unidad: no responde

  if (fc == 0x03) {                                 // Read Holding Registers
    if (n < 1 || n > 125) return excepcion(t, fc, 0x03);
    if (a + n > NREG)     return excepcion(t, fc, 0x02);
    uint8_t r[2 + 2 * NREG];
    r[0] = fc; r[1] = 2 * n;
    for (uint16_t i = 0; i < n; i++) { r[2 + 2 * i] = reg[a + i] >> 8; r[3 + 2 * i] = reg[a + i] & 0xFF; }
    responder(t, r, 2 + 2 * n);
  } else if (fc == 0x06) {                          // Write Single Register
    if (a >= NREG) return excepcion(t, fc, 0x02);
    uint8_t e = escribir(a, n);
    if (e) return excepcion(t, fc, e);
    responder(t, pdu, 5);                           // eco de la petición
  } else if (fc == 0x10) {                          // Write Multiple Registers
    if (a + n > NREG || n < 1) return excepcion(t, fc, 0x02);
    for (uint16_t i = 0; i < n; i++) {
      uint8_t e = escribir(a + i, (pdu[6 + 2 * i] << 8) | pdu[7 + 2 * i]);
      if (e) return excepcion(t, fc, e);
    }
    responder(t, pdu, 5);
  } else {
    excepcion(t, fc, 0x01);                         // ILLEGAL FUNCTION
  }
}

const uint32_t INACTIVIDAD_MS = 15000;              // cierra sesiones muertas (cable arrancado a mitad)
uint32_t tActividad = 0;

void atenderRed() {
  // accept() en CADA ciclo: mantiene un socket a la escucha aunque haya una sesión abierta.
  // Si se arranca el cable, la sesión vieja queda medio abierta (nadie manda FIN); cuando el
  // cliente vuelve con una conexión nueva, ésta sustituye a la vieja. Un cliente a la vez.
  EthernetClient nuevo = servidor.accept();
  if (nuevo) {
    if (cliente) cliente.stop();
    cliente = nuevo; nbuf = 0; tActividad = millis();
  }
  if (!cliente) return;
  if (!cliente.connected() || millis() - tActividad > INACTIVIDAD_MS) {
    cliente.stop(); nbuf = 0;
    return;
  }
  if (cliente.available()) tActividad = millis();
  while (cliente.available() && nbuf < sizeof buf) buf[nbuf++] = cliente.read();
  while (nbuf >= 7) {                               // puede haber varias tramas seguidas
    uint16_t largo = 6 + ((buf[4] << 8) | buf[5]);
    if (largo > sizeof buf || largo < 8) { nbuf = 0; cliente.stop(); return; }
    if (nbuf < largo) return;                       // trama incompleta: se sigue en el próximo ciclo
    procesarTrama(buf);
    memmove(buf, buf + largo, nbuf - largo);
    nbuf -= largo;
  }
}

// ======================= SERIE =======================
void comandos() {
  if (!Serial.available()) return;
  String c = Serial.readStringUntil('\n'); c.trim();
  if (c == "?") {
    Serial.print(F("IP ")); Serial.print(Ethernet.localIP());
    Serial.print(F("  presion ")); Serial.print(reg[R_PRESION]);
    Serial.print(F(" (")); Serial.print(reg[R_PRESION] * 10.0 / 1023.0, 1); Serial.print(F(" bar)"));
    Serial.print(F("  orden ")); Serial.print(orden);
    Serial.print(F("  R0 ")); Serial.print(reg[R_MARCHA]);
    Serial.print(F("  alarma ")); Serial.println(alarma);
  } else if (c == "reg") {
    for (uint8_t i = 0; i < NREG; i++) { Serial.print(reg[i]); Serial.print(i < NREG - 1 ? " " : "\n"); }
  } else {
    Serial.println(F("Comandos: ? | reg"));
  }
}

void setup() {
  Serial.begin(9600);
  pinMode(PIN_BOMBA, OUTPUT);
  pinMode(PIN_BALIZA, OUTPUT);
  pinMode(PIN_MARCHA, INPUT);
  pinMode(PIN_PARO, INPUT);
  pinMode(PIN_REARME, INPUT);
  memset(reg, 0, sizeof reg);
  Ethernet.begin(mac, ipPlc);
  servidor.begin();
  Serial.print(F("PLC de bombeo EB-01. Modbus TCP en ")); Serial.print(Ethernet.localIP()); Serial.println(F(":502, unidad 1"));
}

void loop() {
  cicloPlc();        // 1) entradas, lógica y protección: SIEMPRE, haya o no red
  atenderRed();      // 2) red, sin bloquear
  comandos();
}
