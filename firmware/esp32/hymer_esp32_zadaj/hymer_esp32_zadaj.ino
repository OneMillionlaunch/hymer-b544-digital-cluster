/* Hymer – ZADNJA ENOTA (ploščica Hymer_ZADAJ_V1), program 0.1 – 19. 12. 2026
 *
 * STANJE: napisano po risbi ploščice, prevedeno samo na računalniku. Na pravi ploščici in v vozilu še NI preizkušeno.
 *
 * Kaj meri in kam je vezano (glej hardware/zadaj_v1):
 *   AKU1+  → INA226 (0x40) napetost bivalnega akumulatorja          SHUNT+/− → INA226 tok (merilni upor na minus kablu)
 *   AKU2+  → IO32 (delilnik 100k/15k) napetost zagonskega akumulatorja
 *   REZ A, REZ B → skupni elektrodi dveh rezervoarjev (IO25, IO26)   ST 1–4 → stopnje (IO36, IO39, IO34, IO35), skupni vod BIAS = IO27
 *   RADAR 1, 2 → ADS1115 (0x48) AIN0, AIN1, tipalo 0–5 V prek delilnika 1:2
 *   TEMP   → do 8 tipal DS18B20 na IO4                              VHOD 1 → IO33 (0–25 V), VHOD 2 → IO14 (da/ne)
 *   lučka STANJE = IO2
 *
 * Kam pošilja:
 *   1) USB (115200): ena vrstica JSON na 2 s, z vsemi surovimi vrednostmi – za preizkus na mizi.
 *   2) ESP-NOW (brezžično, brez usmerjevalnika, kanal 1): krajši paket {"rear":1,...} vsem v dosegu. Sprejme ga glavna plošča V5.6e (program hymer_esp32_v56e) in ga posreduje Pi-ju.
 *
 * Bluetooth: enota samo POSLUŠA oddaje v okolici in jih izpiše na USB ({"ble":...}). Tako se bo dalo prebrati obliko oddaje
 *   brezžičnih tipal nivoja (npr. Simarine STR1), ko bo tipalo pri roki. Pretvorba v odstotke za nobeno tipalo še ni napisana.
 *
 * Arduino IDE: plošča »ESP32 Dev Module«, Partition Scheme »Huge APP« (Wi-Fi in Bluetooth skupaj ne gresta v privzeto razdelitev).
 * Knjižnica: OneWire.
 */
#include <Wire.h>
#include <WiFi.h>
#include <esp_now.h>
#include <OneWire.h>

#define BLE_POSLUSANJE 1          // 0 = brez Bluetootha (manjši program)
#if BLE_POSLUSANJE
#include <BLEDevice.h>
#include <BLEScan.h>
#include <BLEAdvertisedDevice.h>
#endif

// ---------- nožice ----------
const uint8_t P_ST[4] = {36, 39, 34, 35};
const uint8_t P_AKU2 = 32, P_IN1 = 33, P_IN2 = 14, P_REZ[2] = {25, 26}, P_BIAS = 27, P_OW = 4, P_LED = 2, P_SDA = 21, P_SCL = 22;

// ---------- nastavitve (POPRAVI po svoji vgradnji) ----------
const float SHUNT_MOHM = 0.75f;        // POPRAVI: upornost merilnega upora v miliohmih (100 A / 75 mV = 0,75 mΩ)
const float SHUNT_SMER = 1.0f;         // POPRAVI: −1, če tok kaže obrnjeno (polnjenje mora biti +)
const float DELILNIK = 115.0f / 15.0f; // 100k/15k na AKU2 in VHOD 1
const float RADAR_V0[2] = {0.0f, 0.0f}, RADAR_V1[2] = {5.0f, 5.0f};   // POPRAVI: napetost tipala pri praznem in polnem rezervoarju
const uint16_t ST_USTALI_MS = 400;     // čas, da se vhod stopnje ustali (100 nF in 1 MΩ)
const uint16_t ST_MOKRO_MV = 1100;     // meja med suho in mokro elektrodo (od 0 do 3300 mV)
const uint32_t PERIODA_MS = 2000;
const uint8_t VSI[6] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

// ---------- stanje ----------
bool inaOk = false, adsOk = false, nowOk = false;
float aku1 = -1, aku2 = -1, tok = 0, ah = 0, radarV[2] = {-1, -1}, in1 = -1;
uint32_t tokMs = 0;
int8_t stopenj[2] = {-1, -1};           // število mokrih stopenj (0–4), −1 = še ni meritve, −2 = nesmiseln vzorec
uint16_t stMv[2][2][4];                 // [rezervoar][faza][stopnja] surovo v mV
uint8_t rezFaza = 0; uint32_t rezMs = 0;
OneWire ow(P_OW);
uint8_t owN = 0, owRom[8][8]; float owC[8]; uint32_t owMs = 0; bool owTece = false;

// ---------- I2C ----------
bool wr(uint8_t a, uint8_t r, const uint8_t *d, uint8_t n) {
  Wire.beginTransmission(a); Wire.write(r);
  for (uint8_t i = 0; i < n; i++) Wire.write(d[i]);
  return Wire.endTransmission() == 0;
}
bool rd(uint8_t a, uint8_t r, uint8_t *d, uint8_t n) {
  Wire.beginTransmission(a); Wire.write(r);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(a, n) != n) return false;
  for (uint8_t i = 0; i < n; i++) d[i] = Wire.read();
  return true;
}
bool rd16(uint8_t a, uint8_t r, int16_t &v) { uint8_t b[2]; if (!rd(a, r, b, 2)) return false; v = (int16_t)((b[0] << 8) | b[1]); return true; }

// ---------- INA226: napetost AKU1 in tok ----------
bool inaInit() { const uint8_t c[2] = {0x47, 0x27}; return wr(0x40, 0x00, c, 2); }   // povprečje 64 meritev, neprekinjeno
void inaBeri(uint32_t now) {
  if (!inaOk) { inaOk = inaInit(); return; }
  int16_t sh, bus;
  if (!rd16(0x40, 0x01, sh) || !rd16(0x40, 0x02, bus)) { inaOk = false; aku1 = -1; return; }
  aku1 = (uint16_t)bus * 0.00125f;
  tok = SHUNT_SMER * (sh * 2.5e-6f) / (SHUNT_MOHM * 1e-3f);                           // 2,5 µV na korak
  if (tokMs) ah += tok * (now - tokMs) / 3600000.0f;
  tokMs = now;
}

// ---------- ADS1115: radarski tipali 0–5 V ----------
float adsKanal(uint8_t ch) {                                                          // ±4,096 V, enkratna meritev
  const uint8_t c[2] = {(uint8_t)(0xC3 | (ch << 4)), 0x83};
  if (!wr(0x48, 0x01, c, 2)) { adsOk = false; return -1; }
  delay(10);
  int16_t v; if (!rd16(0x48, 0x00, v)) { adsOk = false; return -1; }
  adsOk = true;
  return v * 0.000125f * 2.0f;                                                        // delilnik 47k/47k
}
int radarPct(uint8_t i) {
  if (radarV[i] < 0.05f) return -1;                                                   // ni tipala ali ni signala
  float p = (radarV[i] - RADAR_V0[i]) / (RADAR_V1[i] - RADAR_V0[i]) * 100.0f;
  return (int)(p < 0 ? 0 : p > 100 ? 100 : p + 0.5f);
}

// ---------- stopenjske sonde: dve fazi z obrnjeno napetostjo (da elektrode ne korodirajo), med meritvami brez napetosti ----------
// faze: 0 mirovanje · 1,2 rezervoar A (+, −) · 3,4 rezervoar B (+, −). Vsaka faza traja ST_USTALI_MS, nato se prebere.
void rezMiruj() { pinMode(P_REZ[0], INPUT); pinMode(P_REZ[1], INPUT); pinMode(P_BIAS, INPUT); }
void rezNastavi(uint8_t rez, bool plus) {
  pinMode(P_REZ[1 - rez], INPUT);                                                     // drugi rezervoar je odklopljen
  pinMode(P_REZ[rez], OUTPUT); digitalWrite(P_REZ[rez], plus ? HIGH : LOW);
  pinMode(P_BIAS, OUTPUT); digitalWrite(P_BIAS, plus ? LOW : HIGH);                   // suha elektroda sledi BIAS, mokra skupni elektrodi
}
void rezOceni(uint8_t rez) {
  uint8_t n = 0; bool nesmisel = false, prej = true;
  for (uint8_t k = 0; k < 4; k++) {
    bool a = stMv[rez][0][k] > ST_MOKRO_MV, b = stMv[rez][1][k] < 3300 - ST_MOKRO_MV;
    if (a != b) nesmisel = true;                                                      // fazi se ne ujemata
    bool mokro = a && b;
    if (mokro && !prej) nesmisel = true;                                              // višja stopnja mokra, nižja suha
    if (mokro) n++;
    prej = mokro;
  }
  stopenj[rez] = nesmisel ? -2 : n;
}
void rezKorak(uint32_t now) {
  if (rezFaza == 0) { if (now - rezMs >= 3000) { rezFaza = 1; rezNastavi(0, true); rezMs = now; } return; }
  if (now - rezMs < ST_USTALI_MS) return;
  uint8_t rez = (rezFaza - 1) / 2, f = (rezFaza - 1) % 2;
  for (uint8_t k = 0; k < 4; k++) stMv[rez][f][k] = analogReadMilliVolts(P_ST[k]);
  if (f == 1) rezOceni(rez);
  rezFaza++; rezMs = now;
  if (rezFaza > 4) { rezFaza = 0; rezMiruj(); return; }
  rezNastavi((rezFaza - 1) / 2, (rezFaza - 1) % 2 == 0);
}

// ---------- DS18B20 ----------
void owIsci() {
  owN = 0; ow.reset_search();
  while (owN < 8 && ow.search(owRom[owN])) { if (OneWire::crc8(owRom[owN], 7) == owRom[owN][7] && owRom[owN][0] == 0x28) { owC[owN] = -127; owN++; } }
}
void owKorak(uint32_t now) {
  if (!owTece) {
    if (now - owMs < 5000) return;
    if (owN == 0) owIsci();
    if (owN == 0) { owMs = now; return; }
    ow.reset(); ow.write(0xCC); ow.write(0x44); owTece = true; owMs = now; return;    // vsa tipala merijo hkrati
  }
  if (now - owMs < 800) return;
  for (uint8_t i = 0; i < owN; i++) {
    uint8_t d[9];
    ow.reset(); ow.write(0x55); for (uint8_t k = 0; k < 8; k++) ow.write(owRom[i][k]);
    ow.write(0xBE); for (uint8_t k = 0; k < 9; k++) d[k] = ow.read();
    owC[i] = (OneWire::crc8(d, 8) == d[8]) ? (int16_t)((d[1] << 8) | d[0]) / 16.0f : -127;
  }
  owTece = false; owMs = now;
}

// ---------- Bluetooth: samo poslušanje in izpis ----------
#if BLE_POSLUSANJE
class Poslusalec : public BLEAdvertisedDeviceCallbacks {
  void onResult(BLEAdvertisedDevice d) override {
    if (!d.haveManufacturerData()) return;
    auto m = d.getManufacturerData(); auto ime = d.getName();
    char hex[2 * 31 + 1]; size_t n = m.length() > 31 ? 31 : m.length();
    for (size_t i = 0; i < n; i++) snprintf(hex + 2 * i, 3, "%02X", (uint8_t)m[i]);
    hex[2 * n] = 0;
    char cisto[25]; size_t j = 0;                                                       // ime brez znakov, ki bi pokvarili JSON
    for (size_t i = 0; i < ime.length() && j < sizeof(cisto) - 1; i++) { char c = ime[i]; if (c >= 32 && c < 127 && c != '"' && c != '\\') cisto[j++] = c; }
    cisto[j] = 0;
    Serial.printf("{\"ble\":\"%s\",\"ime\":\"%s\",\"rssi\":%d,\"podatki\":\"%s\"}\n", d.getAddress().toString().c_str(), cisto, d.getRSSI(), hex);
  }
};
BLEScan *iskalec = nullptr; uint32_t bleMs = 0;
void bleKonec(BLEScanResults) {}
void bleKorak(uint32_t now) {
  if (!iskalec || now - bleMs < 30000) return;                                        // 5 s poslušanja vsakih 30 s
  bleMs = now; iskalec->clearResults(); iskalec->start(5, bleKonec, false);
}
#endif

// ---------- pošiljanje ----------
void poslji(uint32_t now) {
  char t[96]; int tn = 0; t[0] = 0;
  for (uint8_t i = 0; i < owN && tn < (int)sizeof(t) - 8; i++) tn += snprintf(t + tn, sizeof(t) - tn, "%s%.1f", i ? "," : "", owC[i]);
  char kratko[250];
  int n = snprintf(kratko, sizeof kratko,
    "{\"rear\":1,\"b1\":%.2f,\"b2\":%.2f,\"i\":%.1f,\"ah\":%.2f,\"wa\":%d,\"wb\":%d,\"r1\":%d,\"r2\":%d,\"in1\":%.1f,\"in2\":%d,\"t\":[%s]}",
    aku1, aku2, tok, ah, stopenj[0], stopenj[1], radarPct(0), radarPct(1), in1, digitalRead(P_IN2) == HIGH ? 1 : 0, t);
  if (nowOk && n > 0 && n < (int)sizeof kratko) esp_now_send(VSI, (const uint8_t *)kratko, n);
  Serial.printf("%s\n", kratko);
  Serial.printf("{\"surovo\":1,\"ina\":%d,\"ads\":%d,\"now\":%d,\"radarV\":[%.3f,%.3f],\"stA\":[[%u,%u,%u,%u],[%u,%u,%u,%u]],\"stB\":[[%u,%u,%u,%u],[%u,%u,%u,%u]],\"ms\":%lu}\n",
    inaOk, adsOk, nowOk, radarV[0], radarV[1],
    stMv[0][0][0], stMv[0][0][1], stMv[0][0][2], stMv[0][0][3], stMv[0][1][0], stMv[0][1][1], stMv[0][1][2], stMv[0][1][3],
    stMv[1][0][0], stMv[1][0][1], stMv[1][0][2], stMv[1][0][3], stMv[1][1][0], stMv[1][1][1], stMv[1][1][2], stMv[1][1][3], (unsigned long)now);
}

void setup() {
  Serial.begin(115200);
  pinMode(P_LED, OUTPUT); pinMode(P_IN2, INPUT); rezMiruj();
  memset(stMv, 0, sizeof stMv);
  Wire.begin(P_SDA, P_SCL, 100000);
  inaOk = inaInit();
  WiFi.mode(WIFI_STA); WiFi.disconnect();
  if (esp_now_init() == ESP_OK) {
    esp_now_peer_info_t p; memset(&p, 0, sizeof p); memcpy(p.peer_addr, VSI, 6); p.channel = 0; p.encrypt = false;
    nowOk = esp_now_add_peer(&p) == ESP_OK;
  }
#if BLE_POSLUSANJE
  BLEDevice::init("");
  iskalec = BLEDevice::getScan(); iskalec->setAdvertisedDeviceCallbacks(new Poslusalec(), true);
  iskalec->setActiveScan(false); iskalec->setInterval(160); iskalec->setWindow(80);  // posluša polovico časa, da Wi-Fi pride na vrsto
#endif
}

uint32_t zadnjic = 0;
void loop() {
  uint32_t now = millis();
  rezKorak(now); owKorak(now);
#if BLE_POSLUSANJE
  bleKorak(now);
#endif
  if (now - zadnjic >= PERIODA_MS) {
    zadnjic = now;
    inaBeri(now);
    aku2 = analogReadMilliVolts(P_AKU2) / 1000.0f * DELILNIK;
    in1 = analogReadMilliVolts(P_IN1) / 1000.0f * DELILNIK;
    radarV[0] = adsKanal(0); radarV[1] = adsKanal(1);
    poslji(now);
    digitalWrite(P_LED, !digitalRead(P_LED));                                          // lučka utripa, dokler program teče
  }
  delay(5);
}
