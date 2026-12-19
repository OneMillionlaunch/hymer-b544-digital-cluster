/* Hymer – GLAVNA PLOŠČA V5.6e / V5.6f (prispajkan ESP32-WROOM-32E), program 0.3 – 20. 12. 2026
 *
 * STANJE: napisano po načrtu plošče (hardware/v5.6e/design_v56e.py) in preizkušeno samo v simulaciji na računalniku.
 *         Na pravi plošči in v vozilu še NI preizkušeno. Za staro ploščo »Hymer vmesnik V1« velja program hymer_esp32_avto.
 *
 * Lučke (optični sklopniki, pin LOW = lučka sveti) – enake nožice kot na V1:
 *   K1/4 voda v filtru goriva IO23 · K1/5 svečke IO22 · K2/4 zračni filter IO21 · K2/5 zavore IO19 · K2/6 rezerva goriva IO18
 *   K3/2 temperatura IO5 · K3/4 olje IO4 · K3/6 akumulator IO15 · K4/2 utripalke IO32 · K4/3 smerniki IO33
 *   K4/4 meglenke IO25 · K4/5 dolge IO26 · K4/6 pozicijske IO27 · W (obrati) IO14
 * Analogno na ESP32: T olja IO34 · P olja IO35 (delilnik 10k/20k) · REZ 1 IO36 · REZ 2 IO39 (220 Ω na 3,3 V)
 * 1-Wire (do 8 tipal DS18B20): IO13      I2C: SDA IO17, SCL IO16
 * Napajanje: HOLD IO2 (drži ploščo vklopljeno po odvzemu kontakta) · KILL IO12 (kratek izklop = ponovni zagon vsega)
 *
 * I2C:
 *   ADS1115  0x48  A0 gorivo, A1 temperatura, A2 napetost (+15 prek 47k/10k), A3 NTC na glavi motorja
 *   MCP23017 0x20  A0 plovec · A1 varovalka 1 · A2 varovalka 2 · A3 VHOD 1 · A4 VHOD 2 · A5 vzvratna · A6 kontakt (1 = vklopljen) · A7 piskač
 *                  B0 ventilator 1 · B1 ventilator 2 · B2 IZHOD 1 · B3 IZHOD 2 · B4 lučka temperature na plošči 1DIN
 *                  B5 osvetlitev okna 1DIN · B6 vklop merjenja obratov iz valovitosti napajanja (izhod na 0) · B7 prosto
 *   AS5600   0x36  hitrost (magnet na pletenici), na priključku SENZOR
 *   LIS3DH   0x19  tipalo nagiba, čip na plošči V5.6f (0x18, če je SA0 na masi). Pošilja pospeške ("acc", v g);
 *                  nagib in naklon izračuna Pi, ker plošča stoji pokonci in je treba osi nastaviti (nastavitve.json, "nagib")
 *   BH1750   0x23  svetloba (samo, če ga kdo priklopi na SENZOR; števec dan/noč preklaplja po soncu)
 *
 * Zadnja enota (Hymer_ZADAJ_V1) pošilja brezžično (ESP-NOW, kanal 1). Ta program njen paket samo posreduje Pi-ju: {"zadaj":{...},"rssi":-60}
 *
 * SAMODEJNI IZKLOP
 *   Kontakt vklopljen: plošča dela. Po odvzemu kontakta ESP32 drži napajanje (HOLD), dokler mu Pi ne sporoči, da se ugaša
 *   ({"cmd":"off"}); 30 s zatem napajanje spusti. Če se med tem kontakt vrne, vse skupaj za trenutek izklopi (KILL), da se Pi zažene znova.
 *   Pi, ki dela, se vsake 3 s javi z {"cmd":"hb"}. Če se brez kontakta 3 minute ne javi nihče, se plošča izklopi sama (varuje akumulator).
 *   Varovalo: brez kontakta plošča dela največ 4 ure, tudi če Pi še dela. Zadnji dve minuti to napove v paketu ("cut": sekunde), da se Pi ugasne sam.
 *
 * UKAZI s Pi-ja (ena vrstica JSON): fan (kot prej) · {"cmd":"lw","on":0|1} osvetlitev okna · {"cmd":"out","n":1|2,"on":0|1}
 *   {"cmd":"buz","ms":200} pisk · {"cmd":"hb"} · {"cmd":"off"}
 *
 * Arduino IDE: plošča »ESP32 Dev Module«. Knjižnica: OneWire. Nalaganje: letvica PROG (USB-serijski vmesnik) ali s Pi-ja.
 * KALIBRACIJA: vrednosti z oznako POPRAVI. Surove vrednosti (Hz, mV) gredo tudi v paket, zato se večina umeri na Pi-ju brez ponovnega nalaganja.
 */
#include <Wire.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <esp_task_wdt.h>
#include <OneWire.h>

// ---------- nožice ----------
const uint8_t P_VODA=23, P_SVECKE=22, P_FILTER=21, P_ZAVORE=19, P_REZERVA=18, P_TEMPL=5,
              P_OLJE=4, P_BAT=15, P_UTRIP=32, P_SMER=33, P_MEGLE=25, P_DOLGE=26, P_POZ=27,
              P_RPM=14, P_OW=13, P_HOLD=2, P_KILL=12, P_OILT=34, P_OILP=35, P_TK1=36, P_TK2=39, I2C_SDA=17, I2C_SCL=16;

// ---------- kalibracija (POPRAVI po meritvah) ----------
const float R_PULL     = 220.0f;   // upor 3V3 → tipalo
const float VOLT_SCALE = 5.7f;     // (47k+10k)/10k
const float W_HZ_PER_RPM   = 0.25f;  // POPRAVI: Hz na sponki W pri 1 obratu/min (na Pi-ju: nastavitev "wHzNaObrat")
const float NAP_HZ_PER_RPM = 1.50f;  // POPRAVI: Hz valovitosti napajanja pri 1 obratu/min (trifazni alternator: 6 × W)
const uint8_t OBRATI_VIR = 0;        // 0 = samodejno (žica W; če je ni, valovitost napajanja), 1 = samo W, 2 = samo valovitost
const float REV_PER_KM   = 1000.0f;  // obratov pletenice na km (točno umeri Pi po GPS)
const float T_OHM[] = {800, 290, 150, 80, 45};          // tipalo temperature: Ω → lega kazalca 0..1
const float T_POS[] = {0.0f, 0.25f, 0.5f, 0.75f, 1.0f};
const float F_OHM[] = {300, 160, 90, 45, 10};           // tipalo goriva: Ω → 0..1
const float F_POS[] = {0.0f, 0.25f, 0.5f, 0.75f, 1.0f};
// ---------- hlajenje ----------
const float FAN1_ON = 88, FAN1_OFF = 84, FAN2_ON = 96, FAN2_OFF = 92;
const float HEAD_FAN1 = 110, HEAD_FAN2 = 120;
const float TEMP_LUCKA_C = 110, GLAVA_LUCKA_C = 125;    // lučka temperature na plošči 1DIN zasveti tudi pri teh vrednostih
const uint32_t FAN_MIN_MS = 30000, FAN_MAN_MS = 20UL * 60000, LEVEL_MS = 3000;
const bool FLOAT_CLOSED_OK = true;
const bool HEAD_SENSOR = true;
const float NTC_R0 = 10000, NTC_B = 3950, NTC_RS = 10000;
// ---------- napajanje ----------
const uint32_t IZKLOP_PO_UKAZU_MS = 30000;   // po {"cmd":"off"}: čas, da se Pi ugasne
const uint32_t IZKLOP_BREZ_PI_MS  = 180000;  // brez kontakta in brez javljanja Pi-ja
const uint32_t PI_ZIV_MS          = 15000;   // toliko časa velja zadnje javljanje Pi-ja
#ifndef NAJVEC_MIN
#define NAJVEC_MIN 240                        // brez kontakta plošča dela največ toliko minut, tudi če Pi še dela (varuje akumulator)
#endif
const uint32_t IZKLOP_NAJVEC_MS   = NAJVEC_MIN * 60000UL;

// ---------- stanje ----------
const uint32_t PERIOD_MS = 100;
uint32_t nextTx = 0, nextAng = 0;
volatile uint32_t wPulses = 0;
uint32_t lastW = 0, lastWms = 0;
float rpm = 0, wHz = 0, speed = 0, tempF = -1, fuelF = -1, volt = 0;
bool asOk = false; int16_t lastAng = -1; int32_t angAcc = 0; uint32_t lastSpdMs = 0;
uint32_t lastSmer = 0, lastUtrip = 0;
bool adsOk = false, bhOk = false, mpuOk = false;   // mpuOk = tipalo nagiba (LIS3DH) se odziva
uint8_t lisAdr = 0x19;
uint8_t adsCh = 0; uint32_t adsT = 0; float adsV[4] = {-1, -1, -1, -1};
float lux = -1, acc[3] = {0, 0, 0}; bool accOk = false; uint32_t nextSlow = 0;
float ohmT = -1, ohmF = -1;
uint16_t mvOt = 0, mvOp = 0, mvT1 = 0, mvT2 = 0;
// MCP
bool mcpOk = false; uint8_t mcpA = 0x3F, olatB = 0, olatA = 0;
uint8_t fanMode[2] = {0, 0}; bool fanOn[2] = {false, false};
uint32_t fanSince[2] = {0, 0}, manSince[2] = {0, 0}, runMs[2] = {0, 0}, lowSince = 0, lastCool = 0;
float headC = -100, coolC = -100; int8_t lvl = -1, fuse[2] = {-1, -1};
bool lwOn = true, outOn[2] = {false, false}, ignOdOk = false; uint32_t buzDo = 0, ignOd = 0;
// obrati iz valovitosti
bool valovitost = false, wViden = false, motorTece = false; uint32_t motorOd = 0;
// napajanje
bool ign = false, hold = true, offUkaz = false, brezKontakta = false, killTece = false, piKdaj = false; uint32_t offMs = 0, piMs = 0, ignOffMs = 0, killMs = 0; int cutS = -1;
// zadnja enota
char zadajBuf[220]; volatile uint8_t zadajN = 0; volatile int8_t zadajRssi = 0; volatile bool zadajNov = false; bool nowOk = false;
// 1-Wire
OneWire ow(P_OW);
uint8_t owRom[8][8], owN = 0, owFaza = 0, owI = 0, owK = 0, owD[9]; float owC[8]; uint32_t owMs = 0; bool owIskano = false;
char rx[96]; uint8_t rxN = 0;

void IRAM_ATTR onW() { wPulses++; }
float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }
float lut(float ohm, const float *o, const float *p, int n) {
  if (ohm >= o[0]) return p[0];
  for (int i = 1; i < n; i++)
    if (ohm >= o[i]) return p[i-1] + (p[i]-p[i-1]) * (o[i-1]-ohm) / (o[i-1]-o[i]);
  return p[n-1];
}
bool wr(uint8_t a, uint8_t r, const uint8_t *d, uint8_t n) {
  Wire.beginTransmission(a); Wire.write(r); for (uint8_t i = 0; i < n; i++) Wire.write(d[i]);
  return Wire.endTransmission() == 0;
}
bool rd(uint8_t a, uint8_t r, uint8_t *d, uint8_t n) {
  Wire.beginTransmission(a); Wire.write(r);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(a, n) != n) { while (Wire.available()) Wire.read(); return false; }
  for (uint8_t i = 0; i < n; i++) d[i] = Wire.read();
  return true;
}
bool adsStart(uint8_t ch) {                               // enkratna pretvorba, ±4,096 V, 475 SPS
  uint16_t cfg = 0x8000 | ((4 + ch) << 12) | (1 << 9) | (1 << 8) | (6 << 5) | 0x03;
  uint8_t d[2] = {(uint8_t)(cfg >> 8), (uint8_t)cfg};
  return wr(0x48, 0x01, d, 2);
}
float adsRead() {
  uint8_t d[2]; if (!rd(0x48, 0x00, d, 2)) return -1;
  return (int16_t)((d[0] << 8) | d[1]) * 4.096f / 32768.0f;
}
float toOhm(float v) { return (v < 0 || v > 3.15f) ? -1 : R_PULL * v / (3.3f - v); }
bool on(uint8_t pin) { return digitalRead(pin) == LOW; }

// ---------- LIS3DH (tipalo nagiba) ----------
bool lisInit() {
  const uint8_t naslova[2] = {0x19, 0x18};
  for (uint8_t k = 0; k < 2; k++) {
    uint8_t a = naslova[k], id = 0;
    if (!rd(a, 0x0F, &id, 1) || id != 0x33) continue;                              // WHO_AM_I
    uint8_t v = 0x47; if (!wr(a, 0x20, &v, 1)) continue;                           // 50 Hz, vse tri osi
    v = 0x88; if (!wr(a, 0x23, &v, 1)) continue;                                   // ±2 g, visoka ločljivost, branje celih vrednosti
    lisAdr = a; return true;
  }
  return false;
}

// ---------- MCP23017 ----------
bool mcpW(uint8_t r, uint8_t v) { return wr(0x20, r, &v, 1); }
void mcpIzhodi(uint32_t now) {
  uint8_t b = 0;
  if (fanOn[0]) b |= 0x01;
  if (fanOn[1]) b |= 0x02;
  if (outOn[0]) b |= 0x04;
  if (outOn[1]) b |= 0x08;
  bool preizkus = ign && ignOdOk && now - ignOd < 2000;                               // ob vklopu kontakta lučka 2 s sveti (preizkus)
  bool vroce = on(P_TEMPL) || (coolC > -50 && coolC >= TEMP_LUCKA_C) || (HEAD_SENSOR && headC > -50 && headC >= GLAVA_LUCKA_C);
  if (ign && (preizkus || vroce)) b |= 0x10;
  if (ign && lwOn) b |= 0x20;
  uint8_t a = (buzDo && (int32_t)(buzDo - now) > 0) ? 0x80 : 0x00;
  if (!a) buzDo = 0;
  if (!mcpOk) return;
  if (b != olatB) { if (mcpW(0x15, b)) olatB = b; else mcpOk = false; }
  if (mcpOk && a != olatA) { if (mcpW(0x14, a)) olatA = a; else mcpOk = false; }
}
bool mcpInit() {
  bool r = mcpW(0x15, 0x00);                        // najprej vsi izhodi B na 0, šele nato smer
  r &= mcpW(0x14, 0x00);
  r &= mcpW(0x0C, 0x3F);                            // pull-up na A0..A5 (sklopniki); A6 = kontakt prek delilnika, brez pull-upa
  r &= mcpW(0x0D, 0x00);
  r &= mcpW(0x00, 0x7F);                            // A7 izhod (piskač), ostalo vhodi
  r &= mcpW(0x01, valovitost ? 0x80 : 0xC0);        // B0..B5 izhodi; B6 izhod samo, ko merimo valovitost; B7 vhod
  olatB = 0; olatA = 0;
  return r;
}
void valovitostVklop(bool da) {
  if (da == valovitost) return;
  valovitost = da;
  if (mcpOk) mcpOk = mcpW(0x01, da ? 0x80 : 0xC0);  // OLATB bit 6 je vedno 0: izhod = emitor Q12 na maso
  noInterrupts(); lastW = wPulses; interrupts();
}
float ntcC(float v) {
  if (v < 0.05f || v > 3.2f) return -100;
  float r = NTC_RS * v / (3.3f - v);
  return 1.0f / (1.0f / 298.15f + logf(r / NTC_R0) / NTC_B) - 273.15f;
}

// ---------- ukazi ----------
int stevilo(const char *l, const char *kljuc, int privzeto) { const char *p = strstr(l, kljuc); return p ? atoi(p + strlen(kljuc)) : privzeto; }
void command(const char *l) {
  uint32_t now = millis();
  if (strstr(l, "\"cmd\":\"hb\"")) { piMs = now; piKdaj = true; return; }
  if (strstr(l, "\"cmd\":\"off\"")) { piMs = now; piKdaj = true; if (!offUkaz) { offUkaz = true; offMs = now; } return; }
  if (strstr(l, "\"cmd\":\"lw\"")) { lwOn = stevilo(l, "\"on\":", 1) != 0; return; }
  if (strstr(l, "\"cmd\":\"buz\"")) { int ms = stevilo(l, "\"ms\":", 150); if (ms > 0) { buzDo = now + (ms > 2000 ? 2000 : ms); if (!buzDo) buzDo = 1; } return; }
  if (strstr(l, "\"cmd\":\"out\"")) { int i = stevilo(l, "\"n\":", 0) - 1; if (i == 0 || i == 1) outOn[i] = stevilo(l, "\"on\":", 0) != 0; return; }
  if (!strstr(l, "\"cmd\":\"fan\"")) return;
  int i = stevilo(l, "\"n\":", 0) - 1; if (i < 0 || i > 1) return;
  uint8_t m = strstr(l, "\"mode\":\"on\"") ? 1 : strstr(l, "\"mode\":\"off\"") ? 2 : strstr(l, "\"mode\":\"auto\"") ? 0 : 255;
  if (m == 255) return;
  fanMode[i] = m; manSince[i] = now;
}
void readCommands() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') { if (rxN) { rx[rxN] = 0; command(rx); rxN = 0; } }
    else if (rxN < sizeof rx - 1) rx[rxN++] = c; else rxN = 0;
  }
}

// ---------- hlajenje ----------
void cooling(uint32_t now, bool engine) {
  uint32_t dt = lastCool ? now - lastCool : 0; lastCool = now;
  if (mcpOk) {
    bool closed = !(mcpA & 0x01);
    bool low = ign && (closed != FLOAT_CLOSED_OK);
    if (!ign) lvl = -1; else if (low) { if (!lowSince) lowSince = now; if (now - lowSince > LEVEL_MS) lvl = 0; }
    else { lowSince = 0; lvl = 1; }
    for (int i = 0; i < 2; i++) fuse[i] = ign ? !(mcpA & (2 << i)) : -1;
  } else { lvl = -1; fuse[0] = fuse[1] = -1; }
  headC = HEAD_SENSOR ? ntcC(adsV[3]) : -100;
  coolC = tempF < 0 ? -100 : 50 + tempF * 80;
  bool coolOk = coolC > -50, headOk = !HEAD_SENSOR || headC > -50;
  for (int i = 0; i < 2; i++) {
    if (fanMode[i] == 1 && now - manSince[i] > FAN_MAN_MS) fanMode[i] = 0;
    bool want;
    if (!ign || !mcpOk) want = false;
    else if (fanMode[i] == 1) want = true;
    else if (fanMode[i] == 2) want = false;
    else {
      float von = i ? FAN2_ON : FAN1_ON, voff = i ? FAN2_OFF : FAN1_OFF, hd = i ? HEAD_FAN2 : HEAD_FAN1;
      bool hot = (coolOk && coolC >= von) || (headOk && HEAD_SENSOR && headC >= hd);
      bool cool = (!coolOk || coolC < voff) && (!headOk || !HEAD_SENSOR || headC < hd - 8);
      bool fault = engine && (!coolOk || !headOk);
      want = fanOn[i] ? !(cool && now - fanSince[i] > FAN_MIN_MS) : hot;
      if (i == 0 && fault) want = true;            // napaka tipala → ventilator 1 na varno stran
    }
    if (want != fanOn[i]) { fanOn[i] = want; fanSince[i] = now; }
    if (fanOn[i]) runMs[i] += dt;
  }
}

int16_t readAngle() {
  Wire.beginTransmission(0x36); Wire.write(0x0C);
  if (Wire.endTransmission(false) != 0) return -1;
  if (Wire.requestFrom(0x36, 2) != 2) return -1;
  return ((Wire.read() & 0x0F) << 8) | Wire.read();
}

// ---------- DS18B20 po korakih: v enem obhodu zanke največ en bajt (~0,6 ms), da ne zmoti štetja obratov pletenice ----------
// faze: 0 čakanje · 1 zahteva meritve (reset, 0xCC, 0x44) · 2 čakanje 800 ms · 3 branje tipala owI (reset, 0x55, 8 × ROM, 0xBE, 9 × branje)
void owKorak(uint32_t now) {
  if (owFaza == 0) {
    if (now - owMs < 5000) return;
    if (owN == 0) {                                 // iskanje traja ~15 ms na tipalo: med vožnjo samo enkrat po zagonu, sicer le, ko vozilo stoji
      if (speed > 0 && owIskano) { owMs = now; return; }
      owIskano = true; ow.reset_search();
      while (owN < 8 && ow.search(owRom[owN])) { if (OneWire::crc8(owRom[owN], 7) == owRom[owN][7] && owRom[owN][0] == 0x28) { owC[owN] = -127; owN++; } }
      owMs = now; if (owN == 0) return;
    }
    owFaza = 1; owK = 0; return;
  }
  if (owFaza == 1) {
    if (owK == 0) ow.reset(); else if (owK == 1) ow.write(0xCC); else { ow.write(0x44); owFaza = 2; owMs = now; }
    owK++; return;
  }
  if (owFaza == 2) { if (now - owMs >= 800) { owFaza = 3; owI = 0; owK = 0; } return; }
  if (owK == 0) ow.reset();
  else if (owK == 1) ow.write(0x55);
  else if (owK < 10) ow.write(owRom[owI][owK - 2]);
  else if (owK == 10) ow.write(0xBE);
  else owD[owK - 11] = ow.read();
  if (++owK < 20) return;
  owC[owI] = (OneWire::crc8(owD, 8) == owD[8]) ? (int16_t)((owD[1] << 8) | owD[0]) / 16.0f : -127;
  owK = 0;
  if (++owI >= owN) { owFaza = 0; owMs = now; }
}

// ---------- zadnja enota (ESP-NOW) ----------
void zadajSprejem(const uint8_t *d, int n, int rssi) {
  if (zadajNov || n < 10 || n >= (int)sizeof zadajBuf || memcmp(d, "{\"rear\":", 8) != 0 || d[n - 1] != '}') return;
  for (int i = 0; i < n; i++) if (d[i] < 0x20 || d[i] > 0x7E) return;                // samo navaden tisk: nič, kar bi pokvarilo vrstico za Pi
  memcpy(zadajBuf, d, n); zadajBuf[n] = 0; zadajN = n; zadajRssi = rssi; zadajNov = true;
}
#if ESP_ARDUINO_VERSION_MAJOR >= 3
void onNow(const esp_now_recv_info_t *info, const uint8_t *d, int n) { zadajSprejem(d, n, info && info->rx_ctrl ? info->rx_ctrl->rssi : 0); }
#else
void onNow(const uint8_t *mac, const uint8_t *d, int n) { zadajSprejem(d, n, 0); }
#endif

// ---------- napajanje ----------
void napajanje(uint32_t now) {
  if (killTece) {                                   // KILL je bil sprožen, a plošča še dela (npr. napajanje z USB): spusti in pojdi naprej
    if (now - killMs > 3000) { digitalWrite(P_KILL, LOW); killTece = false; offUkaz = false; }
    return;
  }
  bool piZiv = piKdaj && now - piMs < PI_ZIV_MS;
  if (ign) {
    brezKontakta = false; cutS = -1;
    if (!hold) { hold = true; digitalWrite(P_HOLD, HIGH); }
    if (offUkaz && now - offMs > IZKLOP_PO_UKAZU_MS) {
      digitalWrite(P_KILL, HIGH); killMs = now; killTece = true;                                    // Pi je ugasnjen, kontakt pa je nazaj: zaženi vse znova
    }
    return;
  }
  if (!brezKontakta) { brezKontakta = true; ignOffMs = now; }
  bool spusti = false;
  if (offUkaz) spusti = now - offMs > IZKLOP_PO_UKAZU_MS;
  else if (!piZiv) { uint32_t od = piKdaj && (int32_t)(piMs - ignOffMs) > 0 ? piMs : ignOffMs; spusti = now - od > IZKLOP_BREZ_PI_MS; }
  uint32_t brez = now - ignOffMs;
  if (brez > IZKLOP_NAJVEC_MS) spusti = true;                                        // varovalo: Pi dela, a kontakta ni že predolgo
  cutS = (hold && !offUkaz && brez + 120000UL > IZKLOP_NAJVEC_MS) ? (brez > IZKLOP_NAJVEC_MS ? 0 : (int)((IZKLOP_NAJVEC_MS - brez) / 1000)) : -1;
  if (spusti && hold) { hold = false; digitalWrite(P_HOLD, LOW); }                   // če plošča po tem še dela, jo napaja nekaj drugega (USB)
}

void setup() {
  pinMode(P_HOLD, OUTPUT); digitalWrite(P_HOLD, HIGH);       // najprej: drži napajanje
  pinMode(P_KILL, OUTPUT); digitalWrite(P_KILL, LOW);
  Serial.setTxBufferSize(2048);
  Serial.begin(115200);
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  { esp_task_wdt_config_t c = {3000, 0, true}; esp_task_wdt_reconfigure(&c); }
#else
  esp_task_wdt_init(3, true);
#endif
  esp_task_wdt_add(NULL);
  const uint8_t ins[] = {P_VODA,P_SVECKE,P_FILTER,P_ZAVORE,P_REZERVA,P_TEMPL,P_OLJE,P_BAT,P_UTRIP,P_SMER,P_MEGLE,P_DOLGE,P_POZ,P_RPM};
  for (uint8_t p : ins) pinMode(p, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(P_RPM), onW, FALLING);
  analogSetAttenuation(ADC_11db);
  Wire.begin(I2C_SDA, I2C_SCL, 400000);
  asOk = readAngle() >= 0;
  adsOk = adsStart(0); adsT = millis();
  Wire.beginTransmission(0x23); Wire.write(0x10); bhOk = Wire.endTransmission() == 0;
  mpuOk = lisInit();
  valovitost = OBRATI_VIR == 2;
  mcpOk = mcpInit();
  WiFi.mode(WIFI_STA); WiFi.disconnect();
  WiFi.setSleep(false);                             // brez varčevanja: sicer sprejemnik oddaje zadnje enote zamuja
  esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);
  if (esp_now_init() == ESP_OK) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    nowOk = esp_now_register_recv_cb([](const esp_now_recv_info_t *info, const uint8_t *d, int n) { zadajSprejem(d, n, info && info->rx_ctrl ? info->rx_ctrl->rssi : 0); }) == ESP_OK;
#else
    nowOk = esp_now_register_recv_cb([](const uint8_t *mac, const uint8_t *d, int n) { zadajSprejem(d, n, 0); }) == ESP_OK;
#endif
  }
  lastSpdMs = lastWms = millis();
}

void loop() {
  uint32_t now = millis();
  esp_task_wdt_reset();
  readCommands();

  // --- AS5600: vzorčenje vsako 1 ms ---
  if ((int32_t)(now - nextAng) >= 0) {
    nextAng = now + 1;
    int16_t a = readAngle();
    if (a >= 0) {
      asOk = true;
      if (lastAng >= 0) { int16_t d = a - lastAng; if (d > 2048) d -= 4096; else if (d < -2048) d += 4096; angAcc += d; }
      lastAng = a;
    } else asOk = false;
  }
  // --- ADS1115: vsakih ~5 ms en kanal ---
  if (adsOk && now - adsT >= 5) {
    float v = adsRead();
    if (v > -1) adsV[adsCh] = v; else adsOk = false;
    adsCh = (adsCh + 1) % 4; adsStart(adsCh); adsT = now;
  }
  owKorak(now);

  if ((int32_t)(now - nextTx) < 0) return;
  nextTx = now + PERIOD_MS;

  // --- vhodi MCP ---
  if (mcpOk) { if (!rd(0x20, 0x12, &mcpA, 1)) mcpOk = false; }
  else if (now % 5000 < PERIOD_MS) mcpOk = mcpInit();

  // --- hitrost (okno 500 ms) ---
  if (now - lastSpdMs >= 500) {
    float revs = fabsf(angAcc / 4096.0f);
    float s = revs / REV_PER_KM * 3600000.0f / (now - lastSpdMs);
    speed = speed * 0.5f + s * 0.5f;
    if (speed < 1) speed = 0;
    angAcc = 0; lastSpdMs = now;
  }
  // --- analogni (ADS1115) ---
  ohmF = toOhm(adsV[0]); ohmT = toOhm(adsV[1]);
  tempF = ohmT < 0 ? -1 : lut(ohmT, T_OHM, T_POS, 5);
  if (ohmF >= 0) { float f = lut(ohmF, F_OHM, F_POS, 5); fuelF = fuelF < 0 ? f : fuelF * 0.97f + f * 0.03f; }
  volt = adsV[2] < 0 ? 0 : adsV[2] * VOLT_SCALE;

  // --- kontakt ---
  bool ignZdaj = (mcpOk && (mcpA & 0x40)) || volt > 9.0f;
  if (ignZdaj && !ign) { ignOd = now; ignOdOk = true; }
  ign = ignZdaj;

  // --- obrati (okno 250 ms): žica W ali valovitost napajanja ---
  bool bat = on(P_BAT), olje = on(P_OLJE);
  if (now - lastWms >= 250) {
    noInterrupts(); uint32_t n = wPulses; interrupts();
    wHz = (n - lastW) * 1000.0f / (now - lastWms);
    if (n != lastW && !valovitost) wViden = true;
    float r = wHz / (valovitost ? NAP_HZ_PER_RPM : W_HZ_PER_RPM) / 1000.0f;
    rpm = rpm * 0.6f + clampf(r, 0, 6) * 0.4f;
    if (rpm < 0.15f) rpm = 0;
    lastW = n; lastWms = now;
    // samodejno: motor očitno teče (alternator polni), na W pa 3 s ni ničesar → meri valovitost
    bool polni = volt > 13.3f && !bat;
    if (!polni) motorTece = false; else if (!motorTece) { motorTece = true; motorOd = now; }
    if (OBRATI_VIR == 0 && !valovitost && !wViden && motorTece && now - motorOd > 3000) valovitostVklop(true);
    if (OBRATI_VIR == 0 && valovitost && !ign) valovitostVklop(false);               // ob naslednjem zagonu spet najprej poskusi W
  }

  // --- počasni senzorji (2× na sekundo) ---
  if ((int32_t)(now - nextSlow) >= 0) {
    nextSlow = now + 500;
    static uint8_t probe = 0;
    if (++probe >= 4) {
      probe = 0;
      if (!adsOk) { adsOk = adsStart(0); adsT = now; }
      if (!bhOk)  { Wire.beginTransmission(0x23); Wire.write(0x10); bhOk = Wire.endTransmission() == 0; }
      if (!mpuOk) mpuOk = lisInit();
    }
    uint8_t d[6];
    if (bhOk) { Wire.requestFrom((uint8_t)0x23, (uint8_t)2); if (Wire.available() >= 2) { uint16_t r = (Wire.read() << 8) | Wire.read(); lux = r / 1.2f; } }
    if (mpuOk && rd(lisAdr, 0x28 | 0x80, d, 6)) {                                  // X, Y, Z, nižji bajt prvi; 12 bitov levo poravnanih, 1 mg na enoto
      for (uint8_t i = 0; i < 3; i++) {
        float v = ((int16_t)(d[2 * i + 1] << 8 | d[2 * i]) >> 4) / 1000.0f;
        acc[i] = accOk ? acc[i] * 0.7f + v * 0.3f : v;
      }
      accOk = true;
    } else if (mpuOk) { mpuOk = false; accOk = false; }
    mvOt = analogReadMilliVolts(P_OILT); mvOp = analogReadMilliVolts(P_OILP);
    mvT1 = analogReadMilliVolts(P_TK1); mvT2 = analogReadMilliVolts(P_TK2);
  }

  // --- lučke ---
  if (on(P_SMER))  lastSmer = now;
  if (on(P_UTRIP)) lastUtrip = now;
  bool smer = lastSmer && now - lastSmer < 700, utrip = lastUtrip && now - lastUtrip < 700;
  bool engine = rpm > 0.4f || (volt > 13.2f && !bat);
  bool vzvratna = mcpOk && !(mcpA & 0x20);
  cooling(now, engine);
  mcpIzhodi(now);
  napajanje(now);

  // --- paket za Pi ---
  char buf[1100]; int n = 0;
  n += snprintf(buf+n, sizeof buf-n, "{\"rpm\":%.2f,\"wHz\":%.1f,\"rpmVir\":%d,\"volt\":%.2f,\"engine\":%s,\"ign\":%s,\"reverse\":%s,\"handbrake\":%s,"
                "\"left\":%s,\"right\":%s",
                rpm, wHz, valovitost ? 2 : 1, clampf(volt, 0, 20), engine?"true":"false", ign?"true":"false", vzvratna?"true":"false",
                on(P_ZAVORE)?"true":"false", (smer||utrip)?"true":"false", (smer||utrip)?"true":"false");
  if (asOk)       n += snprintf(buf+n, sizeof buf-n, ",\"speed\":%.1f", speed);
  if (tempF >= 0) n += snprintf(buf+n, sizeof buf-n, ",\"temp\":%.3f", tempF);
  if (fuelF >= 0) n += snprintf(buf+n, sizeof buf-n, ",\"fuel\":%.3f", fuelF);
  if (bhOk && lux >= 0) n += snprintf(buf+n, sizeof buf-n, ",\"lux\":%.0f", lux);
  n += snprintf(buf+n, sizeof buf-n,
    ",\"lamps\":{\"olje\":%s,\"bat\":%s,\"temp\":%s,\"zavore\":%s,\"voda\":%s,\"dolge\":%s,"
    "\"smer\":%s,\"utrip\":%s,\"poz\":%s,\"megle\":%s,\"svecke\":%s,\"gorivo\":%s,\"filter\":%s}",
    olje?"true":"false", bat?"true":"false", on(P_TEMPL)?"true":"false",
    on(P_ZAVORE)?"true":"false", on(P_VODA)?"true":"false", on(P_DOLGE)?"true":"false",
    smer?"true":"false", utrip?"true":"false", on(P_POZ)?"true":"false", on(P_MEGLE)?"true":"false",
    on(P_SVECKE)?"true":"false", on(P_REZERVA)?"true":"false", on(P_FILTER)?"true":"false");
  n += snprintf(buf+n, sizeof buf-n, ",\"cool\":{\"c\":%.1f,\"h\":%.1f,\"lvl\":%d,\"f1\":%d,\"f2\":%d,\"m1\":%d,\"m2\":%d,"
    "\"fu1\":%d,\"fu2\":%d,\"r1\":%lu,\"r2\":%lu,\"ok\":%d}",
    coolC, headC, lvl, fanOn[0], fanOn[1], fanMode[0], fanMode[1], fuse[0], fuse[1],
    (unsigned long)(runMs[0] / 1000), (unsigned long)(runMs[1] / 1000), mcpOk);
  // surove vrednosti dodatnih vhodov: pretvorbo v bare, °C in odstotke naredi Pi po nastavitvah
  n += snprintf(buf+n, sizeof buf-n, ",\"v56\":{\"ot\":%u,\"op\":%u,\"t1\":%u,\"t2\":%u,\"in1\":%d,\"in2\":%d,\"o1\":%d,\"o2\":%d,\"lw\":%d,\"hold\":%d,\"off\":%d,\"cut\":%d,\"pi\":%d,\"now\":%d,\"ow\":[",
    mvOt, mvOp, mvT1, mvT2, mcpOk ? !(mcpA & 0x08) : -1, mcpOk ? !(mcpA & 0x10) : -1, outOn[0], outOn[1], lwOn, hold, offUkaz, cutS,
    (piKdaj && now - piMs < PI_ZIV_MS) ? 1 : 0, nowOk);
  for (uint8_t i = 0; i < owN && n < (int)sizeof buf - 12; i++) n += snprintf(buf+n, sizeof buf-n, "%s%.1f", i ? "," : "", owC[i]);
  n += snprintf(buf+n, sizeof buf-n, "]");
  if (mpuOk && accOk) n += snprintf(buf+n, sizeof buf-n, ",\"acc\":[%.3f,%.3f,%.3f]", acc[0], acc[1], acc[2]);
  n += snprintf(buf+n, sizeof buf-n, "}}");
  Serial.println(buf);

  if (zadajNov) {                                   // paket zadnje enote gre naprej v svoji vrstici
    Serial.printf("{\"zadaj\":%s,\"rssi\":%d}\n", zadajBuf, (int)zadajRssi);
    zadajNov = false;
  }
}
