/*
 * ############################################################
 * ##   HELTEC 1  ·  DevEUI 3C0F02FFFEE747A8  ·  "Heltec-1"  ##
 * ##   Placa física: la que NO tiene protector en pantalla  ##
 * ############################################################
 *
 * PF Informática Industrial – nodo del tanque TR-01: LoRaWAN clase A (OTAA) con Heltec WiFi LoRa 32 V3.
 * Partió del nodo de la Práctica L10; en el PF se usó tal cual en la Heltec 1 (COM6).
 * Autor: Luis Antonio Andrade Matute
 *
 * - LoRaWAN 1.0.4, US915 sub-banda 2 (canales 8-15 + 65), ChirpStack región us915_1.
 * - PF: el gateway LoPy4 escucha solo 903,9 MHz (canal 8), SF10; ChirpStack limita la región a ese canal
 *   y sin ADR (parches/l10_region_us915_1_canal_unico.md). Con SF10 (370 ms en el aire) la regla del 1 %
 *   da un periodo efectivo de ~39 s. scanGuardA = 50 y la trama vacía ante -1124 son arreglos para el LoPy4.
 * - Copiar credenciales.example.h como credenciales.h (excluido por .gitignore) y poner la AppKey.
 * - DevEUI derivado de la MAC de la placa (único): MAC[0..2] FF FE MAC[3..5].
 * - JoinEUI fijo del laboratorio y AppKey en credenciales.h (excluido por .gitignore).
 * - Trama binaria de 9 B (Fig. L10.4): VER|ALM_T|ALM_N, TEMP (décimas), NIV (décimas), TS (Unix).
 * - Marca de tiempo: hora de red con DeviceTimeReq (MAC LoRaWAN). Hasta sincronizar,
 *   se envían los segundos desde el arranque (ts_iso saldrá en 1970).
 * - Envío periódico cada 60 s + retardo aleatorio 0-20 s (norma del laboratorio compartido),
 *   o por excepción con latido de 30 min (Reto).
 *
 * Placa: "Heltec WiFi LoRa 32(V3)" del core esp32 de Espressif (3.x)
 * Librerías: RadioLib 8.x, U8g2
 *
 * Comandos por monitor serie (115200, fin de línea "Nueva línea"):
 *   ?            estado y ayuda
 *   dr <0..3>    desactiva ADR y fija el data rate (DR3=SF7, DR2=SF8, DR1=SF9, DR0=SF10)
 *   adr          reactiva el ADR
 *   periodo <s>  periodo base en modo periódico (mínimo 10 s)
 *   modo per     transmisión periódica
 *   modo exc     transmisión por excepción + latido de 30 min (Reto)
 *   sb <1..8>    cambia la sub-banda y reinicia (para el FALLO PROVOCADO; normal = 2)
 *
 * Botón PRG:
 *   pulsación corta (< 1 s)   enciende / apaga la pantalla
 *   mantener 1-3 s y soltar   cancela (no hace nada)
 *   mantener 3 s              apaga el nodo (deep sleep: radio, OLED y LED apagados).
 *                             Pulsar PRG otra vez lo enciende; arranca de cero y hace un join nuevo.
 */

#include <Arduino.h>
#include <SPI.h>
#include <Wire.h>
#include <RadioLib.h>
#include <U8g2lib.h>
#include <Preferences.h>
#include "esp_mac.h"
#include "esp_sleep.h"
#include "driver/gpio.h"
#include "credenciales.h"

// ======================= CONFIGURACIÓN =======================
#define NODO_ID           1        // HELTEC 1 -> se muestra como "H1" en la esquina de la pantalla
#define DEVEUI_ESPERADO   0x3C0F02FFFEE747A8ULL   // DevEUI registrado en ChirpStack como Heltec-1
#define SUBBANDA_LAB     2        // sub-banda del gateway del laboratorio
#define FPORT             1
#define PERIODO_S         10       // periodo base (modo periódico); 10-15 s para ver el tablero en vivo
#define JITTER_S          5        // retardo aleatorio añadido a cada envío
#define LATIDO_S          1800     // latido del modo por excepción (30 min)
#define REVISION_EXC_MS   10000    // cada cuánto se revisa el dato en modo excepción
#define SEPARACION_MIN_S  10       // nunca dos envíos más juntos que esto (canal compartido)
#define RESYNC_HORA_S     21600    // pedir hora de red cada 6 h
#define PULSACION_CORTA_MS 1000    // menos que esto = encender/apagar pantalla
#define PULSACION_LARGA_MS 3000    // mantener esto = apagar el nodo

// Umbrales de alarma (palabra de estado de la Práctica L10)
#define T_MIN_DEC   50    //  5,0 °C
#define T_MAX_DEC   300   // 30,0 °C
#define N_MIN_DEC   200   // 20,0 %
#define N_MAX_DEC   900   // 90,0 %

// Umbrales del Reto (transmisión por excepción)
#define DELTA_T_DEC 20    // ±2,0 °C
#define DELTA_N_DEC 20    // ±2,0 %

// Fuente de datos: 1 = potenciómetros (cursor a 0-3,3 V, NUNCA 5 V), 0 = simulado
#define USE_POTS      0
#define POT_TEMP_PIN  6   // ADC1 del ESP32-S3, header de la Heltec V3
#define POT_NIV_PIN   7

// ======================= PINES HELTEC V3 =====================
#define LORA_NSS   8
#define LORA_SCK   9
#define LORA_MOSI  10
#define LORA_MISO  11
#define LORA_RST   12
#define LORA_BUSY  13
#define LORA_DIO1  14
#define VEXT_CTRL  36   // LOW = alimenta el OLED
#define OLED_RST   21
#define OLED_SDA   17
#define OLED_SCL   18
#define LED_PIN    35
#define PRG_BTN    0

SX1262 radio = new Module(LORA_NSS, LORA_DIO1, LORA_RST, LORA_BUSY);
U8G2_SSD1306_128X64_NONAME_F_HW_I2C oled(U8G2_R0, OLED_RST);
LoRaWANNode* node = nullptr;
Preferences prefs;

// ======================= CREDENCIALES ========================
uint64_t joinEUI = JOIN_EUI;
uint64_t devEUI  = 0;                 // se calcula de la MAC
uint8_t  appKey[16] = { APP_KEY };

// ======================= ESTADO ==============================
uint8_t  subBanda   = SUBBANDA_LAB;
bool     unido      = false;
bool     modoExc    = false;
uint32_t periodoS   = PERIODO_S;
bool     adrOn      = true;
uint8_t  drFijo     = 3;

uint32_t tUltimoTx  = 0;              // millis del último envío
uint32_t tProximoTx = 0;              // millis del próximo envío (modo periódico)
uint32_t tRevision  = 0;
bool     horaSync   = false;
int64_t  offsetUnix = 0;              // unix = offsetUnix + millis()/1000
uint32_t tUltSync   = 0;

struct Muestra { uint16_t temp, niv; uint8_t almT, almN; uint32_t ts; };
Muestra  ultimaEnviada = {0, 0, 0, 0, 0};
bool     hayEnviada = false;

uint8_t  trama[9];
uint32_t nTx = 0;
uint8_t  ultDR = 0;
uint32_t ultFCnt = 0, ultToA = 0;
String   ultMotivo = "-";

// ======================= UTILIDADES ==========================
void imprimirEUI(const char* nombre, uint64_t v) {
  Serial.printf("%s: %08lX%08lX\n", nombre, (uint32_t)(v >> 32), (uint32_t)v);
}

uint64_t devEuiDesdeMac() {
  uint8_t mac[6];
  esp_efuse_mac_get_default(mac);
  uint8_t e[8] = { mac[0], mac[1], mac[2], 0xFF, 0xFE, mac[3], mac[4], mac[5] };
  uint64_t v = 0;
  for (int i = 0; i < 8; i++) v = (v << 8) | e[i];
  return v;
}

bool appKeyVacia() {
  for (int i = 0; i < 16; i++) if (appKey[i]) return false;
  return true;
}

uint8_t sfDeDR(uint8_t dr) { return dr <= 3 ? 10 - dr : 8; }   // US915: DR0..3 = SF10..7, DR4 = SF8/500 kHz

uint32_t horaUnix() {
  uint32_t s = millis() / 1000;
  return horaSync ? (uint32_t)(offsetUnix + s) : s;
}

// Persistencia de DevNonce: ChirpStack rechaza un DevNonce ya usado,
// así que hay que recordarlo entre reinicios (no se guarda la sesión:
// cada reinicio hace un join nuevo, que es lo que pide la Parte II).
void guardarNonces(uint8_t* buf, size_t len) { prefs.putBytes("nonces", buf, len); }
void leerNonces(uint8_t* buf, size_t len)    { memset(buf, 0, len); prefs.getBytes("nonces", buf, len); }

// ======================= PANTALLA ============================
bool pantallaOn = true;

void pantalla(const char* l1, const char* l2 = "", const char* l3 = "", const char* l4 = "", const char* l5 = "") {
  oled.clearBuffer();
  oled.setFont(u8g2_font_6x10_tf);
  oled.drawStr(0, 9, l1);
  oled.drawHLine(0, 11, 128);
  oled.drawStr(0, 23, l2);
  oled.drawStr(0, 35, l3);
  oled.drawStr(0, 47, l4);
  oled.drawStr(0, 59, l5);
  // Indicador del nodo: recuadro invertido "H1"/"H2" en la esquina superior derecha
  char id[4]; snprintf(id, sizeof id, "H%u", NODO_ID);
  oled.drawBox(111, 0, 17, 11);
  oled.setDrawColor(0);
  oled.drawStr(114, 9, id);
  oled.setDrawColor(1);
  oled.sendBuffer();
}

void pantallaEstado() {
  char l1[24], l2[24], l3[24], l4[24], l5[24];
  snprintf(l1, sizeof l1, "ONLINE %s SB%u", modoExc ? "EXC" : "PER", subBanda);
  snprintf(l2, sizeof l2, "Addr %08lX", (unsigned long)node->getDevAddr());
  snprintf(l3, sizeof l3, "FCnt %lu DR%u SF%u", (unsigned long)ultFCnt, ultDR, sfDeDR(ultDR));
  snprintf(l4, sizeof l4, "T%.1fC N%.1f%% %s", ultimaEnviada.temp / 10.0, ultimaEnviada.niv / 10.0,
           (ultimaEnviada.almT || ultimaEnviada.almN) ? "ALM" : "");
  if (modoExc) snprintf(l5, sizeof l5, "%s ToA%lums", ultMotivo.c_str(), (unsigned long)ultToA);
  else {
    int32_t falta = (int32_t)(tProximoTx - millis()) / 1000;
    snprintf(l5, sizeof l5, "Prox %lds ToA%lums", (long)max(falta, (int32_t)0), (unsigned long)ultToA);
  }
  pantalla(l1, l2, l3, l4, l5);
}

// "Apagar" = deep sleep del ESP32-S3: radio en sleep, OLED sin alimentación (Vext),
// LED apagado. Solo queda activo el detector del botón PRG (GPIO0), que lo despierta.
void apagarNodo() {
  Serial.println(F("\n>>> Apagando nodo. Pulsa PRG para encenderlo."));
  oled.setPowerSave(0);
  pantalla("APAGANDO NODO", "Suelta el boton", "", "Pulsa PRG para", "encender");
  while (digitalRead(PRG_BTN) == LOW) delay(10);   // si sigue pulsado, despertaría al instante
  delay(1500);

  radio.sleep();
  oled.setPowerSave(1);
  digitalWrite(LED_PIN, LOW);
  digitalWrite(VEXT_CTRL, HIGH);                   // corta la alimentación del OLED
  gpio_hold_en((gpio_num_t)VEXT_CTRL);             // mantenerlo así durante el deep sleep
  gpio_deep_sleep_hold_en();
  Serial.flush();

  esp_sleep_enable_ext0_wakeup((gpio_num_t)PRG_BTN, 0);   // despertar con PRG a nivel bajo
  esp_deep_sleep_start();
}

void revisarBoton() {
  static bool presionado = false;
  static uint32_t t0 = 0, tAviso = 0;
  bool abajo = (digitalRead(PRG_BTN) == LOW);
  uint32_t dur = millis() - t0;

  if (abajo && !presionado) { presionado = true; t0 = millis(); }
  else if (abajo && presionado) {
    if (dur >= PULSACION_LARGA_MS) { presionado = false; apagarNodo(); }
    else if (dur >= PULSACION_CORTA_MS && millis() - tAviso > 200) {   // cuenta atrás visible
      tAviso = millis();
      char l3[24]; snprintf(l3, sizeof l3, "Apagando en %lu s", (unsigned long)((PULSACION_LARGA_MS - dur) / 1000 + 1));
      oled.setPowerSave(0);
      pantalla("BOTON PRG", "Manten para apagar", l3, "Suelta = cancelar");
    }
  }
  else if (!abajo && presionado) {
    presionado = false;
    if (dur > 50 && dur < PULSACION_CORTA_MS) pantallaOn = !pantallaOn;   // pulsación corta
    oled.setPowerSave(!pantallaOn);                                       // (si se canceló, restaura)
    if (pantallaOn && unido) pantallaEstado();
  }
}

// ======================= DATOS Y TRAMA =======================
// PF (prueba de R2): valores forzados por consola, en décimas; -1 = sin forzar
int32_t forzT = -1, forzN = -1;

Muestra leerMuestra() {
  Muestra m;
#if USE_POTS
  m.temp = (uint32_t)analogRead(POT_TEMP_PIN) * 1000UL / 4095UL;   // 0-1000 décimas
  m.niv  = (uint32_t)analogRead(POT_NIV_PIN)  * 1000UL / 4095UL;
#else
  static int32_t t = 250, n = 600;                                  // paseo aleatorio
  t += random(-8, 9);  t = constrain(t, 0, 1000);
  n += random(-15, 16); n = constrain(n, 0, 1000);
  m.temp = t; m.niv = n;
#endif
  if (forzT >= 0) m.temp = forzT;                                   // PF: valor forzado por consola
  if (forzN >= 0) m.niv  = forzN;
  m.almT = (m.temp < T_MIN_DEC || m.temp > T_MAX_DEC);
  m.almN = (m.niv  < N_MIN_DEC || m.niv  > N_MAX_DEC);
  m.ts   = horaUnix();
  return m;
}

void empaquetar(const Muestra& m) {
  trama[0] = (0x1 << 4) | (m.almT << 3) | (m.almN << 2);   // VER=1 + alarmas
  trama[1] = m.temp >> 8;  trama[2] = m.temp & 0xFF;        // big-endian
  trama[3] = m.niv  >> 8;  trama[4] = m.niv  & 0xFF;
  trama[5] = m.ts >> 24;   trama[6] = (m.ts >> 16) & 0xFF;
  trama[7] = (m.ts >> 8) & 0xFF;  trama[8] = m.ts & 0xFF;
}

// ======================= ENVÍO ===============================
void enviar(const char* motivo) {
  Muestra m = leerMuestra();
  empaquetar(m);

  bool pedirHora = !horaSync || (millis() - tUltSync) / 1000 > RESYNC_HORA_S;
  if (pedirHora) node->sendMacCommandReq(RADIOLIB_LORAWAN_MAC_DEVICE_TIME);

  uint8_t dn[64]; size_t dnLen = 0;
  LoRaWANEvent_t up, down;
  digitalWrite(LED_PIN, HIGH);
  int16_t st = node->sendReceive(trama, sizeof(trama), FPORT, dn, &dnLen, false, &up, &down);
  digitalWrite(LED_PIN, LOW);
  tUltimoTx = millis();

  if (st == RADIOLIB_ERR_MAC_ANSWERS_PENDING) {
    // Con DR0 (SF10) en US915 caben 11 B: 9 B de trama + respuestas MAC (p. ej. DevStatusAns, 3 B) no caben
    // y RadioLib bloquea el envío. Se manda una trama vacía con las respuestas MAC; la normal sale en el siguiente ciclo.
    Serial.println(F("Respuestas MAC pendientes (DR0: max 11 B): envio trama vacia"));
    digitalWrite(LED_PIN, HIGH);
    st = node->sendReceive((const uint8_t*)nullptr, 0, FPORT, dn, &dnLen, false, &up, &down);
    digitalWrite(LED_PIN, LOW);
    tUltimoTx = millis();
    Serial.printf("Trama vacia: %d (FCnt %lu, %lu Hz)\n", st, (unsigned long)up.fCnt, (unsigned long)up.freq);
    return;
  }
  if (st < RADIOLIB_ERR_NONE) {
    Serial.printf("Error en sendReceive: %d\n", st);
    return;
  }

  if (pedirHora) {
    uint32_t unixT; uint16_t ms;
    if (node->getMacDeviceTimeAns(&unixT, &ms, true) == RADIOLIB_ERR_NONE) {
      offsetUnix = (int64_t)unixT - (int64_t)(millis() / 1000);
      horaSync = true; tUltSync = millis();
      Serial.printf("Hora de red sincronizada: %lu (Unix)\n", (unsigned long)unixT);
    }
  }

  nTx++;
  ultimaEnviada = m; hayEnviada = true;
  ultDR = up.datarate; ultFCnt = up.fCnt; ultToA = node->getLastToA();
  ultMotivo = motivo;

  // Línea CSV para la Tabla L10.9 / análisis:
  // TX,n,millis,motivo,fcnt,dr,sf,freq_hz,toa_ms,temp_C,niv_pct,almT,almN,ts,hex
  Serial.printf("TX,%lu,%lu,%s,%lu,%u,%u,%lu,%lu,%.1f,%.1f,%u,%u,%lu,",
                (unsigned long)nTx, (unsigned long)tUltimoTx, motivo, (unsigned long)up.fCnt,
                up.datarate, sfDeDR(up.datarate), (unsigned long)up.freq, (unsigned long)ultToA,
                m.temp / 10.0, m.niv / 10.0, m.almT, m.almN, (unsigned long)m.ts);
  for (uint8_t i = 0; i < sizeof(trama); i++) Serial.printf("%02X", trama[i]);
  Serial.println(st > 0 ? "  (+downlink)" : "");
}

void programarProximo() {
  uint32_t esperaMs = (periodoS + random(0, JITTER_S + 1)) * 1000UL;
  uint32_t minDc = ultToA * 100UL;                 // regla del 1 %: silencio >= 99 x ToA
  if (esperaMs < minDc) esperaMs = minDc;          // SF7 (57 ms) no limita; SF10 (370 ms) -> ~37 s
  tProximoTx = millis() + esperaMs;
}

// Criterio del Reto: ¿merece la pena transmitir este dato?
const char* motivoExcepcion(const Muestra& m) {
  if (!hayEnviada) return "inicio";
  if (abs((int)m.temp - (int)ultimaEnviada.temp) > DELTA_T_DEC) return "dT";
  if (abs((int)m.niv  - (int)ultimaEnviada.niv)  > DELTA_N_DEC) return "dN";
  if (m.almT != ultimaEnviada.almT || m.almN != ultimaEnviada.almN) return "alarma";
  if ((millis() - tUltimoTx) / 1000 >= LATIDO_S) return "latido";
  return nullptr;
}

// ======================= COMANDOS SERIE ======================
void ayuda() {
  Serial.printf("\n--- Nodo L10 · HELTEC %u ---\n", NODO_ID);
  imprimirEUI("DevEUI ", devEUI);
  imprimirEUI("JoinEUI", joinEUI);
  Serial.printf("AppKey : ...%02X%02X (solo ultimos 4 digitos)\n", appKey[14], appKey[15]);
  Serial.printf("Sub-banda %u | %s | ADR %s", subBanda, modoExc ? "excepcion" : "periodico", adrOn ? "ON" : "OFF");
  if (!adrOn) Serial.printf(" (DR%u = SF%u)", drFijo, sfDeDR(drFijo));
  Serial.printf(" | periodo %lu s + 0-%u s\n", (unsigned long)periodoS, JITTER_S);
  if (unido) Serial.printf("DevAddr %08lX | envios %lu | hora %s\n",
                           (unsigned long)node->getDevAddr(), (unsigned long)nTx, horaSync ? "de red" : "desde arranque");
  Serial.println(F("Comandos: ?, dr <0-3>, adr, periodo <s>, modo per|exc, sb <1-8>"));
  Serial.println(F("PF: nivel <0-100>, temp <C>, libre (forzar valores para probar la alarma R2)\n"));
}

void comandos() {
  if (!Serial.available()) return;
  String c = Serial.readStringUntil('\n'); c.trim();
  if (c == "?") ayuda();
  else if (c.startsWith("dr ")) {
    int dr = c.substring(3).toInt();
    if (dr < 0 || dr > 3) { Serial.println("DR valido: 0..3"); return; }
    drFijo = dr; adrOn = false;
    node->setADR(false); node->setDatarate(drFijo);
    Serial.printf("ADR OFF, DR%u (SF%u)\n", drFijo, sfDeDR(drFijo));
  } else if (c == "adr") {
    adrOn = true; node->setADR(true); Serial.println("ADR ON");
  } else if (c.startsWith("periodo ")) {
    uint32_t p = c.substring(8).toInt();
    if (p < SEPARACION_MIN_S) { Serial.printf("Minimo %u s\n", SEPARACION_MIN_S); return; }
    periodoS = p; programarProximo(); Serial.printf("Periodo %lu s\n", (unsigned long)periodoS);
  } else if (c == "modo exc") {
    modoExc = true; Serial.println("Modo por EXCEPCION + latido 30 min");
  } else if (c == "modo per") {
    modoExc = false; programarProximo(); Serial.println("Modo PERIODICO");
  } else if (c.startsWith("sb ")) {
    int sb = c.substring(3).toInt();
    if (sb < 1 || sb > 8) { Serial.println("Sub-banda valida: 1..8"); return; }
    prefs.putUChar("subbanda", sb);
    Serial.printf("Sub-banda %u guardada. Reiniciando...\n", sb);
    delay(300); ESP.restart();
  } else if (c.startsWith("nivel ")) {
    forzN = constrain((int32_t)(c.substring(6).toFloat() * 10), 0, 1000);
    Serial.printf("Nivel forzado a %.1f %% (alarma fuera de [%.0f, %.0f])\n", forzN / 10.0, N_MIN_DEC / 10.0, N_MAX_DEC / 10.0);
  } else if (c.startsWith("temp ")) {
    forzT = constrain((int32_t)(c.substring(5).toFloat() * 10), 0, 1000);
    Serial.printf("Temperatura forzada a %.1f C (alarma fuera de [%.0f, %.0f])\n", forzT / 10.0, T_MIN_DEC / 10.0, T_MAX_DEC / 10.0);
  } else if (c == "libre") {
    forzT = forzN = -1; Serial.println("Valores sin forzar (paseo aleatorio)");
  }
}

// ======================= SETUP ===============================
void setup() {
  Serial.begin(115200);
  pinMode(PRG_BTN, INPUT_PULLUP);
  pinMode(LED_PIN, OUTPUT);
  gpio_hold_dis((gpio_num_t)VEXT_CTRL);               // por si venimos de "apagado" (deep sleep)
  gpio_deep_sleep_hold_dis();
  pinMode(VEXT_CTRL, OUTPUT);
  digitalWrite(VEXT_CTRL, LOW);
  delay(100);
  Wire.begin(OLED_SDA, OLED_SCL);
  oled.begin();
#if USE_POTS
  analogReadResolution(12);
#endif
  delay(1500);                                        // tiempo para abrir el monitor serie
  if (esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_EXT0) {
    Serial.println(F(">>> Encendido con el boton PRG."));
    while (digitalRead(PRG_BTN) == LOW) delay(10);    // que soltarlo no cuente como pulsación
  }

  prefs.begin("lorawan", false);
  subBanda = prefs.getUChar("subbanda", SUBBANDA_LAB);
  devEUI = devEuiDesdeMac();

  char s1[24], s2[24];
  snprintf(s1, sizeof s1, "%08lX", (uint32_t)(devEUI >> 32));
  snprintf(s2, sizeof s2, "%08lX", (uint32_t)devEUI);
  ayuda();

  if (devEUI != DEVEUI_ESPERADO) {                    // ¿código cargado en la placa equivocada?
    Serial.printf("!!! AVISO: esta placa NO es la HELTEC %u registrada (su DevEUI es otro).\n", NODO_ID);
    Serial.println(F("!!! Carga el codigo del otro nodo o usa este DevEUI en ChirpStack."));
    pantalla("PLACA EQUIVOCADA?", "DevEUI de la placa:", s1, s2, "no es la esperada");
    delay(5000);
  }

  if (appKeyVacia()) {
    Serial.println(F(">>> AppKey sin configurar. Registra este DevEUI en ChirpStack,"));
    Serial.println(F(">>> genera la AppKey, copiala en credenciales.h y vuelve a cargar."));
    pantalla("Falta AppKey", "DevEUI:", s1, s2, "Ver monitor serie");
    while (true) delay(1000);
  }
  if (subBanda != SUBBANDA_LAB)
    Serial.printf("!!! AVISO: sub-banda %u (el gateway escucha la %u). Usa 'sb %u' para volver.\n",
                  subBanda, SUBBANDA_LAB, SUBBANDA_LAB);

  pantalla("Iniciando radio", "DevEUI:", s1, s2);
  SPI.begin(LORA_SCK, LORA_MISO, LORA_MOSI, LORA_NSS);
  radio.tcxoVoltage = RadioLibTCXOVoltage_t::Voltage1V8;   // TCXO de la Heltec V3
  ConfigLoRa_t cfg;
  cfg.frequency = RADIOLIB_UNIT_MEGA_FLT(915.0);           // la cambia LoRaWAN
  int16_t st = radio.begin(cfg);
  if (st != RADIOLIB_ERR_NONE) {
    Serial.printf("radio.begin() fallo: %d\n", st);
    pantalla("ERROR RADIO", "Revisa antena/placa");
    while (true) delay(1000);
  }
  radio.setCurrentLimit(140);

  node = new LoRaWANNode(&radio, &US915, subBanda);
  node->setCallbackStorePersistence(guardarNonces);
  node->setCallbackRestorePersistence(leerNonces);
  node->beginOTAA(joinEUI, devEUI, NULL, appKey);          // NULL = LoRaWAN 1.0.x (solo AppKey)
  node->loadBuffers();                                     // recupera el último DevNonce
  // Gateway LoPy4 de un canal (lora_dashboard): su JoinAccept llega a tiempo pero con algo de desfase;
  // la ventana RX por defecto de RadioLib es muy estrecha (SF10/500 kHz = 2 ms por símbolo). +50 ms.
  node->scanGuardA = 50;

  // Unión OTAA con reintentos y retardo aleatorio (no todos los nodos a la vez)
  uint32_t tEspera = millis(), espera0 = random(0, 10000);
  while (millis() - tEspera < espera0) { comandos(); revisarBoton(); delay(10); }
  uint16_t intento = 0;
  while (true) {
    intento++;
    char l3[24]; snprintf(l3, sizeof l3, "Intento %u SB%u", intento, subBanda);
    pantalla("Uniendo...", "DevEUI:", s1, s2, l3);
    Serial.printf("[%lu ms] JoinRequest (intento %u)...\n", (unsigned long)millis(), intento);
    st = node->activateOTAA();
    if (st == RADIOLIB_LORAWAN_NEW_SESSION) break;
    if (st == RADIOLIB_ERR_JOIN_NONCE_INVALID) {
      // El servidor respondió, pero con un JoinNonce menor que el guardado: pasa al cambiar
      // de ChirpStack (el nuevo empieza a contar desde 0). Se borran los nonces y se reinicia.
      Serial.println(F(">>> JoinNonce del servidor menor que el guardado (servidor nuevo)."));
      Serial.println(F(">>> Borrando nonces guardados y reiniciando..."));
      pantalla("SERVIDOR NUEVO", "Borrando nonces", "y reiniciando...");
      prefs.remove("nonces");
      delay(1500); ESP.restart();
    }
    uint32_t espera = 30 + random(0, 31);
    Serial.printf("Join fallido (%d). Reintento en %lu s\n", st, (unsigned long)espera);
    uint32_t t0 = millis();
    while (millis() - t0 < espera * 1000UL) { comandos(); revisarBoton(); delay(10); }
  }
  unido = true;
  Serial.printf("[%lu ms] JoinAccept OK. DevAddr %08lX. Sesion activa.\n",
                (unsigned long)millis(), (unsigned long)node->getDevAddr());

  // primer envío con retardo aleatorio corto
  tProximoTx = millis() + random(2000, 10000);
}

// ======================= LOOP ================================
void loop() {
  comandos();
  revisarBoton();

  bool separacionOk = (nTx == 0) || (millis() - tUltimoTx) >= SEPARACION_MIN_S * 1000UL;

  if (!modoExc) {
    if ((int32_t)(millis() - tProximoTx) >= 0 && separacionOk) {
      enviar("periodico");
      programarProximo();
    }
  } else if (millis() - tRevision >= REVISION_EXC_MS) {
    tRevision = millis();
    Muestra m = leerMuestra();
    const char* motivo = motivoExcepcion(m);
    if (motivo && separacionOk) enviar(motivo);
  }

  static uint32_t tPant = 0;
  if (millis() - tPant > 1000) { tPant = millis(); if (pantallaOn) pantallaEstado(); }
  delay(5);
}
