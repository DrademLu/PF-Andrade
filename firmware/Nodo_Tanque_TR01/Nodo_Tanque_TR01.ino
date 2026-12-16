/*
 * ############################################################
 * ##  NODO DEL TANQUE TR-01 · ESP32 PLC 14 (v4) + RN2903     ##
 * ##  Nodo LoRaWAN clase A, US915 sub-banda 2, OTAA          ##
 * ############################################################
 *
 * Proyecto final PF (variante presencial) — Informática Industrial, Universidad de Cuenca
 * Autores: Luis Antonio Andrade Matute, Claudia Estefanía Padilla Guamán
 *
 * Fase 3, Paso 19: los programas de la práctica L10 (Partes I a III) con UN solo cambio:
 * en vez de consultar al Controllino por RS-485, el PLC 14 lee su propia entrada (nivel P2
 * en I0.7) y calcula él los dos bits de alarma con los umbrales de la sección c.3:
 *   temperatura fuera de [5, 30] °C  ->  ALM_T      nivel fuera de [20, 90] %  ->  ALM_N
 * La trama (9 B, FPort 1), el decodificador y el puerto se reutilizan de la L10:
 *   [0] VER(4b)=1 | ALM_T(b3) | ALM_N(b2)   [1-2] TEMP décimas BE   [3-4] NIV décimas BE   [5-8] TS Unix BE
 *
 * Temperatura: el banco sólo tiene dos potenciómetros, así que TEMP es un valor FIJO
 * (TEMP_FIJA_DEC, declarado en el informe). Con un tercer sensor en I0.8: USAR_I0_8 1.
 * TS: hora Unix del DS3231 (I2C). Si el DS3231 no responde, poner la hora con «hora <unix>».
 * Sin hora válida, ts_nodo sería «segundos desde el arranque» y la ANTIGÜEDAD del tablero saldría absurda.
 *
 * Arduino IDE -> Tools: Board "14 IOS PLC Family" (industrialshields-esp32), Model ESP32 PLC 14,
 *   Version v4, Extension module 1 = "LoRa (America)". ANTENA de 915 MHz ANTES de energizar.
 * ChirpStack (pila l10 del banco, :8089): aplicación banco-l10, perfil us915-fsb2-banco
 *   (LoRaWAN 1.0.2, Regional Parameters B, us915_1, OTAA). Claves en credenciales.h (.gitignore).
 *
 * Comandos por monitor serie (115200, "Nueva línea"):
 *   ?              estado                     tx             envía ahora
 *   periodo <s>    periodo (>= 10 s)          modo per|exc   periódico / por excepción + latido
 *   dr <0-3>       ADR off y DR fijo          adr            vuelve a ADR
 *   hora <unix>    pone la hora (PowerShell: [DateTimeOffset]::UtcNow.ToUnixTimeSeconds())
 *   temp <°C>      cambia la temperatura fija (p. ej. «temp 35» para probar ALM_T)
 *   raw <cmd>      comando directo al RN2903
 */

// #define BANCO_VIRTUAL          // descomentar para el banco virtual 3D (lab.ps1 subir t1.esp32plc)

#include <Arduino.h>
#include <Wire.h>
#include <RTClib.h>                 // DS3231 (I2C). No usar <RTC.h>: choca con el rtc.h del SDK en Windows
#include "credenciales.h"

#ifdef BANCO_VIRTUAL
  #define RN loraSerial             // el slot LORA emulado del banco
#else
  #include <HardwareSerialPIC.h>
  #define RN SerialPIC              // RN2903 detrás del PIC puente por I2C
  #if !defined(HAVE_RN2903)
  #error "Tools > Extension module 1 > LoRa (America): el PLC debe usar el RN2903 de 915 MHz"
  #endif
#endif

// ======================= CONFIGURACIÓN =======================
#define SUBBANDA           2          // canales 8-15 + 65 (la del gateway HT-M7603, 8 canales)
// Gateway LoPy4 de UN solo canal: escucha solo 903,9 MHz (canal 8) con SF10. Con CANAL_UNICO >= 0 el nodo
// usa solo ese canal, con DR0 (SF10) fijo y sin ADR; en ChirpStack, la región us915_1 debe tener
// enabled_uplink_channels=[8] y adr_disabled=true, o tras la unión vuelve a activar los 8 canales.
// Con -1 se usa la SUBBANDA completa y ADR (gateway de 8 canales).
#define CANAL_UNICO        8
#define DR_CANAL_UNICO     0          // DR0 = SF10/125 kHz, el SF que escucha el LoPy4
#define FPORT              1
#define PERIODO_S          60         // Paso 22: demostrable en clase (ver informe)
#define JITTER_S           10
#define LECTURA_MS         1000
#define DELTA_N_DEC        20         // excepción: ±2,0 % de nivel
#define LATIDO_S           600        // excepción: latido de 10 min
#define SEPARACION_MIN_S   20         // separación mínima entre envíos (tiempo de permanencia)

#define PIN_NIVEL          I0_7       // P2: nivel del tanque
#define USAR_I0_8          0          // 1 = temperatura de un sensor en I0.8 (0-10 V -> 0-100 °C)
#define ADC_MAX            4095.0
#define TEMP_FIJA_DEC_INI  220        // 22,0 °C, dentro de [5, 30] (declararlo en el informe)

// Umbrales de la sección c.3 (décimas)
#define T_MIN_DEC 50
#define T_MAX_DEC 300
#define N_MIN_DEC 200
#define N_MAX_DEC 900

// ======================= ESTADO ==============================
String   devEui;
bool     unido = false, modoExc = false;
uint32_t periodoS = PERIODO_S, tProximoTx = 0, tUltimoTx = 0, tUltimoIntento = 0, tLectura = 0, nTx = 0;
uint16_t tempFijaDec = TEMP_FIJA_DEC_INI;
String   ultimoEstado = "-";

struct Muestra { uint16_t temp, niv; uint8_t almT, almN; uint32_t ts; };
Muestra actual = {0, 0, 0, 0, 0}, enviada = {0, 0, 0, 0, 0};
bool hayEnviada = false;
uint8_t trama[9];

// ======================= HORA ================================
RTC_DS3231 ds3231;
bool hayDs3231 = false, horaValida = false;
int64_t baseSw = -1;
const char* fuenteHora = "arranque";

uint32_t horaUnix() {
  if (hayDs3231) {
    DateTime t = ds3231.now();
    if (t.year() >= 2025 && t.year() < 2100) { horaValida = true; fuenteHora = "rtc"; return t.unixtime(); }
  }
  if (baseSw >= 0) { horaValida = true; fuenteHora = "sw"; return (uint32_t)(baseSw + millis() / 1000); }
  horaValida = false; fuenteHora = "arranque";
  return millis() / 1000;
}

void ponerHora(uint32_t t) {
  baseSw = (int64_t)t - millis() / 1000;
  if (hayDs3231) { ds3231.adjust(DateTime(t)); Serial.println("DS3231 ajustado"); }
  else Serial.println("Sin DS3231: hora por software (se pierde al reiniciar)");
}

// ======================= DATOS (el único cambio frente a la L10) ======
void leerMuestra() {
  actual.niv = (uint16_t)(analogRead(PIN_NIVEL) * 1000.0 / ADC_MAX);       // 0-100,0 % en décimas
#if USAR_I0_8
  actual.temp = (uint16_t)(analogRead(I0_8) * 1000.0 / ADC_MAX);
#else
  actual.temp = tempFijaDec;
#endif
  actual.almT = (actual.temp < T_MIN_DEC || actual.temp > T_MAX_DEC);     // el nodo calcula sus alarmas
  actual.almN = (actual.niv  < N_MIN_DEC || actual.niv  > N_MAX_DEC);
  actual.ts = horaUnix();
}

void empaquetar(const Muestra& m) {
  trama[0] = (0x1 << 4) | (m.almT << 3) | (m.almN << 2);
  trama[1] = m.temp >> 8; trama[2] = m.temp & 0xFF;
  trama[3] = m.niv >> 8;  trama[4] = m.niv & 0xFF;
  trama[5] = m.ts >> 24;  trama[6] = (m.ts >> 16) & 0xFF; trama[7] = (m.ts >> 8) & 0xFF; trama[8] = m.ts & 0xFF;
}

String aHex(const uint8_t* b, size_t n) {
  String s; char x[3];
  for (size_t i = 0; i < n; i++) { snprintf(x, sizeof x, "%02X", b[i]); s += x; }
  return s;
}

// ======================= RN2903 (igual que en la L10) ========
String rnLeerLinea(uint32_t timeoutMs) {
  String s; uint32_t t0 = millis();
  while (millis() - t0 < timeoutMs) {
    while (RN.available()) {
      char c = RN.read();
      if (c == '\n') { s.trim(); if (s.length()) return s; }
      else if (c != '\r') s += c;
    }
    delay(2);
  }
  s.trim();
  return s;
}

String rnCmdX(const String& cmd, uint32_t timeoutMs, bool secreto, bool log) {
  delay(60);                                            // margen para el puente PIC
  while (RN.available()) RN.read();
  RN.print(cmd); RN.print("\r\n");
  String r = rnLeerLinea(timeoutMs);
  if (log) {
    Serial.print(">> "); Serial.println(secreto ? cmd.substring(0, cmd.lastIndexOf(' ')) + " ****" : cmd);
    Serial.print("<< "); Serial.println(r.length() ? r : "(sin respuesta)");
  }
  return r;
}

// Sin argumentos por defecto: el compilador del banco virtual los copia a sus prototipos y falla.
String rnCmd(const String& cmd) { return rnCmdX(cmd, 2000, false, true); }
String rnCmd(const String& cmd, uint32_t timeoutMs) { return rnCmdX(cmd, timeoutMs, false, true); }
String rnCmdMudo(const String& cmd, uint32_t timeoutMs) { return rnCmdX(cmd, timeoutMs, false, false); }
bool rnOk(const String& cmd) { return rnCmd(cmd) == "ok"; }
bool rnOkSecreto(const String& cmd) { return rnCmdX(cmd, 2000, true, true) == "ok"; }

bool rnArrancar() {
#ifndef BANCO_VIRTUAL
  pinMode(LORA_RST, OUTPUT);                            // reset por hardware del módulo
  digitalWrite(LORA_RST, HIGH); delay(10);
  digitalWrite(LORA_RST, LOW);  delay(10);
  digitalWrite(LORA_RST, HIGH); delay(10);
#endif
  RN.begin(57600);
  delay(1000);
  for (int i = 1; i <= 10; i++) {                       // autobaud 0x00 0x55
    delay(1000);
    RN.write((uint8_t)0x00); RN.write((uint8_t)0x55); RN.print("\r\n");
    String v = rnCmdMudo("sys get ver", 2000);
    if (v.startsWith("RN2903")) { Serial.print("RN2903: "); Serial.println(v); return true; }
    Serial.printf("Sincronizando con el RN2903 (%d/10)...\n", i);
  }
  return false;
}

bool configurarMac() {
  if (!rnOk("mac reset")) return false;
  if (!rnOk("mac set deveui " + devEui)) return false;
  if (!rnOk(String("mac set appeui ") + JOIN_EUI_HEX)) return false;
  if (!rnOkSecreto(String("mac set appkey ") + APP_KEY_HEX)) return false;
#if CANAL_UNICO >= 0
  rnOk("mac set adr off");
  rnOk("mac set dr " + String(DR_CANAL_UNICO));
  for (uint8_t ch = 0; ch < 72; ch++)
    rnCmdMudo("mac set ch status " + String(ch) + (ch == CANAL_UNICO ? " on" : " off"), 1000);
  Serial.printf("Canal activo: solo %u (%.1f MHz), DR%u fijo, ADR off (gateway de un canal)\n",
                CANAL_UNICO, 902.3 + 0.2 * CANAL_UNICO, DR_CANAL_UNICO);
#else
  rnOk("mac set adr on");
  uint8_t ini = 8 * (SUBBANDA - 1), fin = ini + 7, ch500 = 64 + (SUBBANDA - 1);
  for (uint8_t ch = 0; ch < 72; ch++) {
    bool on = (ch >= ini && ch <= fin) || ch == ch500;
    rnCmdMudo("mac set ch status " + String(ch) + (on ? " on" : " off"), 1000);
  }
  Serial.printf("Canales activos: %u-%u y %u (sub-banda %u)\n", ini, fin, ch500, SUBBANDA);
#endif
  return true;
}

bool intentarUnion() {
  Serial.printf("[%lu ms] JoinRequest...\n", (unsigned long)millis());
  String r = rnCmd("mac join otaa", 3000);
  if (r != "ok") return false;
  String r2 = rnLeerLinea(20000);                       // accepted | denied
  Serial.printf("[%lu ms] << %s\n", (unsigned long)millis(), r2.length() ? r2.c_str() : "(sin respuesta)");
  if (r2 != "accepted") return false;
  Serial.println(F("JoinAccept OK. Unido a la red."));
  rnCmd("mac get devaddr");
  return true;
}

int drActual() { return rnCmdMudo("mac get dr", 1000).toInt(); }
const uint16_t TOA_MS[4] = { 371, 206, 103, 57 };       // 22 B, DR0..DR3 = SF10..SF7

// ======================= ENVÍO ===============================
void enviar(const char* motivo) {
  empaquetar(actual);
  String hex = aHex(trama, sizeof trama);
  int dr = drActual();
  tUltimoIntento = millis();
  String r = rnCmd("mac tx uncnf " + String(FPORT) + " " + hex, 3000);
  String r2 = r;
  if (r == "ok") r2 = rnLeerLinea(30000);               // mac_tx_ok | mac_rx ... | mac_err
  else if (r == "not_joined") unido = false;
  ultimoEstado = r2;
  if (r2.startsWith("mac_tx_ok") || r2.startsWith("mac_rx")) { nTx++; tUltimoTx = millis(); enviada = actual; hayEnviada = true; }
  // CSV para la Tabla PF.7: TX,n,motivo,dr,temp,nivel,almT,almN,ts,fuente,hex,resultado
  Serial.printf("TX,%lu,%s,%d,%.1f,%.1f,%u,%u,%lu,%s,%s,%s\n", (unsigned long)nTx, motivo, dr,
                actual.temp / 10.0, actual.niv / 10.0, actual.almT, actual.almN,
                (unsigned long)actual.ts, fuenteHora, hex.c_str(), r2.c_str());
}

void programarProximo() {
  int dr = drActual();
  uint32_t minDc = (dr >= 0 && dr <= 3) ? TOA_MS[dr] * 100UL : 0;   // regla del 1 %
  uint32_t espera = (periodoS + random(0, JITTER_S + 1)) * 1000UL;
  tProximoTx = millis() + (espera < minDc ? minDc : espera);
}

const char* motivoExcepcion() {
  if (!hayEnviada) return "inicio";
  if (abs((int)actual.niv - (int)enviada.niv) > DELTA_N_DEC) return "dN";
  if (actual.almT != enviada.almT || actual.almN != enviada.almN) return "alarma";
  if ((millis() - tUltimoTx) / 1000 >= LATIDO_S) return "latido";
  return nullptr;
}

// ======================= COMANDOS SERIE ======================
void estado() {
  leerMuestra();
  Serial.println(F("\n--- Nodo del tanque TR-01 (RN2903) ---"));
  Serial.print("DevEUI : "); Serial.println(devEui);
  Serial.printf("Hora   : %lu (%s)%s\n", (unsigned long)actual.ts, fuenteHora, horaValida ? "" : "  <-- usa 'hora <unix>'");
  Serial.printf("Nivel  : %.1f %% (I0.7 crudo %d)  Temp: %.1f C  ALM_T %u  ALM_N %u\n", actual.niv / 10.0,
                analogRead(PIN_NIVEL), actual.temp / 10.0, actual.almT, actual.almN);
  Serial.printf("Modo   : %s | periodo %lu s | %s | envios %lu | ultimo: %s\n",
                modoExc ? "EXCEPCION" : "periodico", (unsigned long)periodoS,
                unido ? "UNIDO" : "sin unir", (unsigned long)nTx, ultimoEstado.c_str());
  if (unido) { rnCmd("mac get devaddr"); rnCmd("mac get dr"); }
}

void comandos() {
  if (!Serial.available()) return;
  String c = Serial.readStringUntil('\n'); c.trim();
  if (c == "?") estado();
  else if (c == "tx") { leerMuestra(); enviar("manual"); }
  else if (c == "modo exc") { modoExc = true; Serial.println("Modo por EXCEPCION + latido"); }
  else if (c == "modo per") { modoExc = false; programarProximo(); Serial.println("Modo PERIODICO"); }
  else if (c.startsWith("periodo ")) {
    uint32_t p = c.substring(8).toInt();
    if (p < 10) { Serial.println("Minimo 10 s"); return; }
    periodoS = p; programarProximo(); Serial.printf("Periodo %lu s\n", (unsigned long)periodoS);
  }
  else if (c.startsWith("dr ")) {
    int d = c.substring(3).toInt();
    if (d < 0 || d > 3) { Serial.println("dr 0..3"); return; }
    rnOk("mac set adr off"); rnOk("mac set dr " + String(d));
  }
  else if (c == "adr") rnOk("mac set adr on");
  else if (c.startsWith("hora ")) {
    uint32_t t = strtoul(c.substring(5).c_str(), nullptr, 10);
    if (t < 1700000000UL) { Serial.println("hora <unix> (10 digitos, UTC)"); return; }
    ponerHora(t);
  }
  else if (c.startsWith("temp ")) {
    tempFijaDec = (uint16_t)(c.substring(5).toFloat() * 10);
    Serial.printf("Temperatura fija: %.1f C\n", tempFijaDec / 10.0);
  }
  else if (c.startsWith("raw ")) rnCmd(c.substring(4), 5000);
  else Serial.println("Comandos: ?, tx, periodo <s>, modo per|exc, dr <0-3>, adr, hora <unix>, temp <C>, raw <cmd>");
}

// ======================= SETUP / LOOP ========================
void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println(F("\n=== Nodo del tanque TR-01: ESP32 PLC 14 + RN2903 ==="));
  randomSeed(analogRead(PIN_NIVEL) ^ micros());
  Wire.begin();
  hayDs3231 = ds3231.begin();
  uint32_t h0 = horaUnix();                              // primero: fija fuenteHora
  Serial.printf("DS3231: %s | hora %lu (%s)\n", hayDs3231 ? "detectado" : "NO responde (usa 'hora <unix>')",
                (unsigned long)h0, fuenteHora);

  if (!rnArrancar()) {
    Serial.println(F("!!! No responde el RN2903: Extension module 1 = LoRa (America) y la antena."));
    while (true) { comandos(); delay(100); }
  }
  devEui = String(DEV_EUI_HEX);
  if (devEui.length() != 16) devEui = rnCmd("sys get hweui");     // vacío -> EUI de fábrica del RN2903
  devEui.toUpperCase();
  Serial.print("DevEUI para ChirpStack: "); Serial.println(devEui);

  if (strlen(APP_KEY_HEX) != 32) {
    Serial.println(F(">>> AppKey sin configurar en credenciales.h: registra el DevEUI en ChirpStack y vuelve a cargar."));
    while (true) { comandos(); delay(100); }
  }
  configurarMac();
  tProximoTx = millis() + random(2000, 8000);
}

void loop() {
  comandos();
  if (!unido) {
    static uint32_t tReintento = 0;
    if ((int32_t)(millis() - tReintento) >= 0) {
      unido = intentarUnion();
      if (!unido) { uint32_t s = 30 + random(0, 31); Serial.printf("Join fallido. Reintento en %lu s\n", (unsigned long)s); tReintento = millis() + s * 1000UL; }
      else programarProximo();
    }
    delay(10);
    return;
  }
  if (!modoExc) {
    if ((int32_t)(millis() - tProximoTx) >= 0) { leerMuestra(); enviar("periodico"); programarProximo(); }
  } else if (millis() - tLectura >= LECTURA_MS) {
    tLectura = millis();
    leerMuestra();
    const char* motivo = motivoExcepcion();
    bool separacionOk = tUltimoIntento == 0 || (millis() - tUltimoIntento) >= SEPARACION_MIN_S * 1000UL;
    if (motivo && separacionOk) enviar(motivo);
  }
  delay(10);
}
