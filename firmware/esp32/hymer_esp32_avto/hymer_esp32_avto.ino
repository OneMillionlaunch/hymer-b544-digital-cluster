/* Hymer Smart Cockpit – ESP32, 2. korak: PRAVI SENZORJI V AVTU (različica PC814 + I2C)
 *
 * Lučke: vsaka prek PC814 (deluje v obe smeri) – Ž…s → 2,2 kΩ → nožica 1, nožica 2 → skupni vod
 * te lučke (M1.1 +15, M1.2 +15 olje/aku, M1.3 masa). Nožica 4 (kolektor) → pin ESP32, nožica 3 → GND.
 * Ko lučka sveti, je pin LOW.
 *
 *  Signal                 Veglia     ESP32 (tiskanina »Hymer vmesnik V1«)
 *  Nivo vode              Ž3s K1/4   D23
 *  Grelne svečke          Ž4s K1/5   D22
 *  Neznan simbol          Ž5s K2/4   D21
 *  Zavore / ročna         Ž6s K2/5   D19
 *  Rezerva goriva         Ž9s K2/6   D18
 *  Lučka temperature      Ž10s K3/2  D5
 *  Motorno olje           Ž11s K3/4  D4
 *  Akumulator D+          Ž12s K3/6  D15 (+ 68 Ω / 10 W med K3/5 in K3/6, ob vtičnici)
 *  Utripalke              Ž14s K4/2  D32
 *  Smerniki               Ž15s K4/3  D33
 *  Meglenke               Ž16s K4/4  D25
 *  Dolge luči             Ž17s K4/5  D26
 *  Pozicijske             Ž18s K4/6  D27
 *  Obrati W (nova žica)   alternator D14 (PC814 + 4,7 kΩ)
 *  Vzvratna (nova žica)   stikalo    D13
 *
 * I2C (SDA D17, SCL D16, 3V3, GND):
 *  AS5600  0x36  hitrost (magnet na pletenici)
 *  ADS1115 0x48  A0 = tipalo goriva (M1.4), A1 = tipalo temperature (M1.5), A2 = +15 prek 47k/10k
 *  BH1750  0x23  svetloba (lux) – zaenkrat samo izpis v DEBUG
 *  MPU6050 0x68  nagib in naklon (roll, pitch) + OBRATI IZ TRESLJAJEV, kadar žice W ni:
 *     tipalo samo beleži pospeške 500-krat na sekundo (FIFO), ESP32 poišče najmočnejšo frekvenco tresenja.
 *     4-valjni motor trese z 2 sunkoma na obrat (800 obr/min = 26,7 Hz). To je OCENA – v paketu je "rpmEst":true.
 *  MCP23017 0x20 HLAJENJE (»HeadMaster«):
 *     GPA0 ← plovec v posodi hladilne tekočine (prek PC814: +15 → 2,2 kΩ → PC814 → plovec → masa)
 *     GPA1 ← varovalka ventilatorja 1 (prek PC814: spodnja stran varovalke → 2,2 kΩ → PC814 → masa)
 *     GPA2 ← varovalka ventilatorja 2 (enako)
 *     GPB0 → BC337 na vmesniku V2 → sponka FAN1 = žica na pin 86 releja ventilatorja 1 (vzporedno s termostikalom)
 *     GPB1 → BC337 → sponka FAN2: enako za ventilator 2 (HIGH = tranzistor vklopi = ventilator teče)
 *  ADS1115 A3 = tipalo glave motorja: NTC 10k (B3950) – 3V3 → 10 kΩ → A3 → NTC → masa (+ 100 nF)
 *
 * VARNOST HLAJENJA: originalni termostikali ostaneta priklopljeni. ESP32 ventilator lahko samo DODATNO
 * vklopi (ozemlji pin 86), nikoli ga ne more ugasniti. Če senzor manjka ali odpove, ventilator 1 ob
 * delujočem motorju VKLOPI (napaka na varno stran). Ukazi s števca: {"cmd":"fan","n":1|2,"mode":"auto"|"on"|"off"}
 *   auto = po temperaturi, on = prisilno (največ 20 min), off = samo originalno termostikalo.
 *  Tipali: 3V3 → 220 Ω → žica tipala; z iste točke na vhod ADS1115 (+ 100 nF proti masi).
 *
 * KALIBRACIJA: vrednosti z oznako »POPRAVI«. Za izpis surovih vrednosti nastavi DEBUG na 1.
 */
#include <Wire.h>
#include <esp_task_wdt.h>

#define DEBUG 0

// ---------- pini ----------
// razpored za tiskanino »Hymer vmesnik V1«
const uint8_t P_NIVO=23, P_SVECKE=22, P_NEZNAN=21, P_ZAVORE=19, P_REZERVA=18, P_TEMPL=5,
              P_OLJE=4, P_BAT=15, P_UTRIP=32, P_SMER=33, P_MEGLE=25, P_DOLGE=26, P_POZ=27,
              P_REVERSE=13, P_RPM=14, I2C_SDA=17, I2C_SCL=16;

// ---------- kalibracija (POPRAVI po meritvah) ----------
const float R_PULL     = 220.0f;   // upor 3V3 → tipalo
const float VOLT_SCALE = 5.7f;     // (47k+10k)/10k
const float ROLL_OFS = 0, PITCH_OFS = 0; // POPRAVI: odčitek na ravnem
const float W_HZ_PER_RPM = 0.25f;  // POPRAVI: Hz na W pri 1 obratu/min (umeri s tahometrom)
const float REV_PER_KM   = 1000.0f;// POPRAVI: obratov pletenice na km (umeri po GPS v Smeri)
// ---------- obrati iz tresljajev (ko na vhodu W ni signala) ----------
const bool  VIB_RPM     = true;    // false = izklopljeno
const float VIB_PER_REV = 2.0f;    // sunkov na obrat motorja (4 valji, 4 takti = 2)
const float VIB_MIN_G   = 0.004f;  // POPRAVI: šibkejše tresenje pomeni, da motor ne teče
const float VIB_MIN_Q   = 0.30f;   // najmanjši delež moči v vrhu (0..1), da oceni verjamemo
const float VIB_HZ_MIN  = 21.0f, VIB_HZ_MAX = 165.0f;   // 630 … 4950 obr/min
// tipalo temperature: upornost [Ω] → lega kazalca 0..1 (0 = 50 °C, 0.5 = 90 °C, 1 = 130 °C) – POPRAVI
const float T_OHM[] = {800, 290, 150, 80, 45};
const float T_POS[] = {0.0f, 0.25f, 0.5f, 0.75f, 1.0f};
// tipalo goriva: upornost [Ω] → 0..1 (0 = prazno, 1 = polno) – POPRAVI
const float F_OHM[] = {300, 160, 90, 45, 10};
const float F_POS[] = {0.0f, 0.25f, 0.5f, 0.75f, 1.0f};
// ---------- hlajenje (POPRAVI po želji) ----------
const float FAN1_ON = 88, FAN1_OFF = 84;     // °C hladilne tekočine (originalno termostikalo ≈ 85/92 °C)
const float FAN2_ON = 96, FAN2_OFF = 92;
const float HEAD_FAN1 = 110, HEAD_FAN2 = 120; // °C na glavi (NTC je na zunanji strani – kaže manj kot v vodi)
const uint32_t FAN_MIN_MS = 30000;           // najkrajši čas delovanja po vklopu
const uint32_t FAN_MAN_MS = 20UL * 60000;    // ročni vklop se po 20 min vrne na auto
const uint32_t LEVEL_MS = 3000;              // nizek nivo mora trajati 3 s (pljuskanje)
const bool FLOAT_CLOSED_OK = true;           // POPRAVI: plovec sklenjen = nivo v redu (pri obrnjenem plovcu false)
const bool RELAY_ACTIVE_HIGH = true;         // vmesnik V2: BC337 (HIGH = vklop); pri zunanjem modulu »Low trigger« nastavi false
const bool HEAD_SENSOR = true;               // NTC na glavi je nameščen
const float NTC_R0 = 10000, NTC_B = 3950, NTC_RS = 10000;

// ---------- stanje ----------
const uint32_t PERIOD_MS = 100;
uint32_t nextTx = 0, nextAng = 0;
volatile uint32_t wPulses = 0;
uint32_t lastW = 0, lastWms = 0;
float rpm = 0, speed = 0, tempF = -1, fuelF = -1, volt = 0;
bool asOk = false;
int16_t lastAng = -1;
int32_t angAcc = 0;               // nabrani koraki (4096 na obrat) od zadnjega izračuna
uint32_t lastSpdMs = 0;
uint32_t lastSmer = 0, lastUtrip = 0;
bool adsOk = false, bhOk = false, mpuOk = false;
uint8_t adsCh = 0; uint32_t adsT = 0; float adsV[4] = {-1, -1, -1, -1};
float lux = -1, roll = 0, pitch = 0; uint32_t nextSlow = 0;
float ohmT = -1, ohmF = -1;
// hlajenje
bool mcpOk = false; uint8_t fanMode[2] = {0, 0}; bool fanOn[2] = {false, false};
uint32_t fanSince[2] = {0, 0}, manSince[2] = {0, 0}, runMs[2] = {0, 0}, lowSince = 0, lastCool = 0;
float headC = -100, coolC = -100; int8_t lvl = -1, fuse[2] = {-1, -1};
char rx[96]; uint8_t rxN = 0;
// obrati iz tresljajev
#define VN 256                    // vzorcev na okno (0,51 s pri 500 Hz); novo okno vsakih 0,26 s
const float VIB_FS = 500.0f;
static float vbuf[3][VN], vRe[VN], vIm[VN], vHann[VN];
uint16_t vN = 0; uint32_t nextVib = 0, vibGood = 0, vibLast = 0, vibRetry = 0; bool wSeen = false;
float vibHz = 0, vibQ = 0, vibA = 0, rpmV = 0;
// diagnostika tipala tresljajev (vidna v polju "vib"): analize, prelivi FIFO, napake branja, ponovni zagoni, zadnje stanje FIFO, oznaka čipa
uint32_t dbgAn = 0, dbgOv = 0, dbgEr = 0, dbgIn = 0, dbgEc = 0; uint16_t dbgCnt = 0; uint8_t dbgId = 0;

void IRAM_ATTR onW() { wPulses++; }

float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

// interpolacija po padajoči tabeli upornosti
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
int dbgTx = 0, dbgRc = 0; uint32_t dbgGap = 0;          // diagnostika vodila: zadnja napaka pošiljanja, zadnja prekratka dolžina, najdaljši zastoj zanke
bool rd(uint8_t a, uint8_t r, uint8_t *d, uint8_t n) {
  Wire.beginTransmission(a); Wire.write(r);
  int tx = Wire.endTransmission(false);
  if (tx != 0) { if (a == 0x68) dbgTx = tx; return false; }
  int rc = Wire.requestFrom(a, n);
  if (rc != n) { if (a == 0x68) dbgRc = 1000 + rc; while (Wire.available()) Wire.read(); return false; }
  for (uint8_t i = 0; i < n; i++) d[i] = Wire.read();
  return true;
}
// ADS1115: enkratna pretvorba, ±4,096 V, 475 SPS (≈2 ms) – ne blokira zanke
bool adsStart(uint8_t ch) {
  uint16_t cfg = 0x8000 | ((4 + ch) << 12) | (1 << 9) | (1 << 8) | (6 << 5) | 0x03;
  uint8_t d[2] = {(uint8_t)(cfg >> 8), (uint8_t)cfg};
  return wr(0x48, 0x01, d, 2);
}
float adsRead() {
  uint8_t d[2]; if (!rd(0x48, 0x00, d, 2)) return -1;
  return (int16_t)((d[0] << 8) | d[1]) * 4.096f / 32768.0f;
}
float toOhm(float v) { return (v < 0 || v > 3.15f) ? -1 : R_PULL * v / (3.3f - v); }

bool on(uint8_t pin) { return digitalRead(pin) == LOW; }   // PC817 vleče na maso, ko lučka sveti

// ---------- MCP23017 (hlajenje) ----------
bool mcpW(uint8_t r, uint8_t v) { return wr(0x20, r, &v, 1); }
void relays() {                                   // B0 = FAN1, B1 = FAN2
  uint8_t v = 0;
  for (int i = 0; i < 2; i++) if (fanOn[i] == RELAY_ACTIVE_HIGH) v |= 1 << i;
  if (mcpOk) mcpOk = mcpW(0x15, v);               // OLATB
}
bool mcpInit() {
  if (!mcpW(0x0C, 0x07)) return false;            // GPPUA: pull-up na A0..A2
  bool r = true; for (int i = 0; i < 2; i++) fanOn[i] = false;
  uint8_t off = RELAY_ACTIVE_HIGH ? 0x00 : 0x03;
  r &= mcpW(0x15, off);                           // najprej izhod »izklop«, šele nato smer
  r &= mcpW(0x01, 0xFC);                          // IODIRB: B0, B1 izhoda
  r &= mcpW(0x00, 0xFF);                          // IODIRA: vse vhodi
  return r;
}
float ntcC(float v) {
  if (v < 0.05f || v > 3.2f) return -100;         // odprto ali kratek stik
  float r = NTC_RS * v / (3.3f - v);
  return 1.0f / (1.0f / 298.15f + logf(r / NTC_R0) / NTC_B) - 273.15f;
}
void command(const char *l) {                     // {"cmd":"fan","n":2,"mode":"on"}
  if (!strstr(l, "\"cmd\":\"fan\"")) return;
  const char *n = strstr(l, "\"n\":"); if (!n) return;
  int i = atoi(n + 4) - 1; if (i < 0 || i > 1) return;
  uint8_t m = strstr(l, "\"mode\":\"on\"") ? 1 : strstr(l, "\"mode\":\"off\"") ? 2 : strstr(l, "\"mode\":\"auto\"") ? 0 : 255;
  if (m == 255) return;
  fanMode[i] = m; manSince[i] = millis();
}
void readCommands() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') { if (rxN) { rx[rxN] = 0; command(rx); rxN = 0; } }
    else if (rxN < sizeof rx - 1) rx[rxN++] = c; else rxN = 0;   // predolga vrstica – zavrzi
  }
}
void cooling(uint32_t now, bool ign, bool engine) {
  uint32_t dt = lastCool ? now - lastCool : 0; lastCool = now;
  uint8_t a = 0xFF;
  if (mcpOk) { if (!rd(0x20, 0x12, &a, 1)) mcpOk = false; }      // GPIOA
  else if (now % 5000 < PERIOD_MS) mcpOk = mcpInit();            // poskusi znova vsakih 5 s
  // nivo: PC814 vleče na maso (LOW), ko je plovec sklenjen
  if (mcpOk) {
    bool closed = !(a & 0x01);
    bool low = ign && (closed != FLOAT_CLOSED_OK);
    if (!ign) lvl = -1; else if (low) { if (!lowSince) lowSince = now; if (now - lowSince > LEVEL_MS) lvl = 0; }
    else { lowSince = 0; lvl = 1; }
    for (int i = 0; i < 2; i++) fuse[i] = ign ? !(a & (2 << i)) : -1;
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
      float on = i ? FAN2_ON : FAN1_ON, off = i ? FAN2_OFF : FAN1_OFF, hd = i ? HEAD_FAN2 : HEAD_FAN1;
      bool hot = (coolOk && coolC >= on) || (headOk && HEAD_SENSOR && headC >= hd);
      bool cool = (!coolOk || coolC < off) && (!headOk || !HEAD_SENSOR || headC < hd - 8);
      bool fault = engine && (!coolOk || !headOk);
      want = fanOn[i] ? !(cool && now - fanSince[i] > FAN_MIN_MS) : hot;
      if (i == 0 && fault) want = true;          // napaka senzorja → ventilator 1 na varno stran
    }
    if (want != fanOn[i]) { fanOn[i] = want; fanSince[i] = now; }
    if (fanOn[i]) runMs[i] += dt;
  }
  relays();
}

int16_t readAngle() {
  Wire.beginTransmission(0x36); Wire.write(0x0C);
  if (Wire.endTransmission(false) != 0) return -1;
  if (Wire.requestFrom(0x36, 2) != 2) return -1;
  return ((Wire.read() & 0x0F) << 8) | Wire.read();
}

// ---------- obrati iz tresljajev ----------
void fft(float *re, float *im, int n) {
  for (int i = 1, j = 0; i < n; i++) {
    int bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) { float t = re[i]; re[i] = re[j]; re[j] = t; t = im[i]; im[i] = im[j]; im[j] = t; }
  }
  for (int len = 2; len <= n; len <<= 1) {
    float ang = -6.2831853f / len, wr_ = cosf(ang), wi_ = sinf(ang);
    for (int i = 0; i < n; i += len) {
      float cr = 1, ci = 0;
      for (int j = 0; j < len / 2; j++) {
        int a = i + j, b = a + len / 2;
        float xr = re[b] * cr - im[b] * ci, xi = re[b] * ci + im[b] * cr;
        re[b] = re[a] - xr; im[b] = im[a] - xi; re[a] += xr; im[a] += xi;
        float t = cr * wr_ - ci * wi_; ci = cr * wi_ + ci * wr_; cr = t;
      }
    }
  }
}

bool vibInit() {
  uint8_t v; dbgIn++; rd(0x68, 0x75, &dbgId, 1);
  v = 0x01; if (!wr(0x68, 0x6B, &v, 1)) return false;   // zbudi, ura z žiroskopa (natančnejša)
  v = 0x01; wr(0x68, 0x1A, &v, 1);                       // nizkoprepustni filter 184 Hz
  v = 0x01; wr(0x68, 0x19, &v, 1);                       // 1 kHz / 2 = 500 vzorcev na sekundo
  v = 0x00; wr(0x68, 0x1C, &v, 1);                       // območje ±2 g
  v = 0x08; wr(0x68, 0x23, &v, 1);                       // v FIFO gredo samo pospeški
  v = 0x04; wr(0x68, 0x6A, &v, 1);                       // izprazni FIFO
  v = 0x40; wr(0x68, 0x6A, &v, 1);                       // vklopi FIFO
  for (int i = 0; i < VN; i++) vHann[i] = 0.5f - 0.5f * cosf(6.2831853f * i / VN);
  vN = 0;
  return true;
}

void vibAnalyze(uint32_t now) {
  vibLast = now; dbgAn++;
  static float P[VN / 2];
  for (int k = 0; k < VN / 2; k++) P[k] = 0;
  for (int ax = 0; ax < 3; ax++) {
    float m = 0;
    for (int i = 0; i < VN; i++) m += vbuf[ax][i];
    m /= VN;
    for (int i = 0; i < VN; i++) { vRe[i] = (vbuf[ax][i] - m) * vHann[i]; vIm[i] = 0; }
    fft(vRe, vIm, VN);
    for (int k = 1; k < VN / 2; k++) P[k] += vRe[k] * vRe[k] + vIm[k] * vIm[k];
  }
  const float df = VIB_FS / VN;
  int k0 = (int)ceilf(VIB_HZ_MIN / df), k1 = (int)floorf(VIB_HZ_MAX / df), kp = k0;
  if (k1 > VN / 2 - 2) k1 = VN / 2 - 2;
  float tot = 0;
  for (int k = k0; k <= k1; k++) { tot += P[k]; if (P[k] > P[kp]) kp = k; }
  // včasih je močnejši dvojni ton (4 sunki na obrat): če je na polovični frekvenci jasen vrh, velja ta
  int kh = (kp + 1) / 2;
  if (kh - 1 >= k0) {
    int kb = kh;
    for (int k = kh - 1; k <= kh + 1; k++) if (P[k] > P[kb]) kb = k;
    if (P[kb] > 0.10f * P[kp] && P[kb] > P[kb - 2] * 2 && P[kb] > P[kb + 2] * 2) kp = kb;
  }
  // sledenje: če obrate že poznamo, velja vrh blizu zadnje vrednosti, tudi ko ga cesta delno preglasi
  bool sledi = false;
  if (rpmV > 0.3f) {
    float f0 = rpmV * 1000.0f * VIB_PER_REV / 60.0f;
    int a0 = (int)(f0 * 0.82f / df), a1 = (int)(f0 * 1.22f / df) + 1, kl;
    if (a0 < k0) a0 = k0;
    if (a1 > k1) a1 = k1;
    kl = a0;
    for (int k = a0; k <= a1; k++) if (P[k] > P[kl]) kl = k;
    if (a0 <= a1 && P[kl - 1] + P[kl] + P[kl + 1] > 0.12f * tot) { kp = kl; sledi = true; }
  }
  float a = sqrtf(P[kp - 1] + 1e-9f), b = sqrtf(P[kp] + 1e-9f), c = sqrtf(P[kp + 1] + 1e-9f);
  float d = (a - 2 * b + c) != 0 ? 0.5f * (a - c) / (a - 2 * b + c) : 0;      // natančnejša lega vrha med dvema točkama
  vibHz = (kp + clampf(d, -0.5f, 0.5f)) * df;
  float vrh = P[kp - 1] + P[kp] + P[kp + 1];
  if (2 * kp + 1 <= k1) vrh += P[2 * kp - 1] + P[2 * kp] + P[2 * kp + 1];      // dvojni ton spada k istemu tresenju
  vibQ = tot > 0 ? vrh / tot : 0;
  vibA = 2.0f * sqrtf(P[kp - 1] + P[kp] + P[kp + 1]) / (VN * 0.5f) / 16384.0f * 0.82f;   // amplituda v g (okno Hann)
  if (vibA >= VIB_MIN_G && (vibQ >= VIB_MIN_Q || sledi)) {
    float r = vibHz * 60.0f / VIB_PER_REV / 1000.0f;
    rpmV = (rpmV < 0.15f || fabsf(r - rpmV) > 0.6f) ? r : rpmV * 0.5f + r * 0.5f;
    vibGood = now;
  } else if (now - vibGood > 3000) rpmV = 0;
}

void vibPoll(uint32_t now) {
  uint8_t c[2];
  if (!rd(0x68, 0x72, c, 2)) { dbgEc++; return; }
  uint16_t cnt = ((uint16_t)c[0] << 8) | c[1]; dbgCnt = cnt;
  if (cnt >= 1000) {                                     // FIFO se je prelil (zastoj): začni znova
    uint8_t v = 0x04; wr(0x68, 0x6A, &v, 1); v = 0x40; wr(0x68, 0x6A, &v, 1);
    vN = 0; dbgOv++; return;
  }
  // kratka branja (največ 5 vzorcev): dolga branja po 120 bajtov so na pravi plošči padala
  for (uint8_t krog = 0; krog < 6 && cnt >= 6; krog++) {
    uint8_t n = cnt / 6 > 5 ? 30 : (cnt / 6) * 6, d[30];
    if (!rd(0x68, 0x74, d, n)) {
      dbgEr++;
      if (!rd(0x68, 0x74, d, n)) {                       // tudi drugi poskus ni uspel: vzorci niso več poravnani, začni znova
        uint8_t v = 0x04; wr(0x68, 0x6A, &v, 1); v = 0x40; wr(0x68, 0x6A, &v, 1);
        vN = 0; dbgOv++; return;
      }
    }
    cnt -= n;
    for (uint8_t i = 0; i < n; i += 6) {
      for (uint8_t ax = 0; ax < 3; ax++) vbuf[ax][vN] = (int16_t)((d[i + 2 * ax] << 8) | d[i + 2 * ax + 1]);
      if (++vN >= VN) {
        vibAnalyze(now);
        for (uint8_t ax = 0; ax < 3; ax++) memmove(vbuf[ax], vbuf[ax] + VN / 2, sizeof(float) * (VN / 2));
        vN = VN / 2;
      }
    }
  }
}

void setup() {
  Serial.begin(115200);
#if ESP_ARDUINO_VERSION_MAJOR >= 3                      // zamrznjen ESP32 se po 3 s sam ponovno zažene
  { esp_task_wdt_config_t c = {3000, 0, true}; esp_task_wdt_reconfigure(&c); }
#else
  esp_task_wdt_init(3, true);
#endif
  esp_task_wdt_add(NULL);
  const uint8_t ins[] = {P_NIVO,P_SVECKE,P_NEZNAN,P_ZAVORE,P_REZERVA,P_OLJE,P_BAT,P_UTRIP,P_SMER,P_MEGLE,P_DOLGE,P_POZ,P_REVERSE};
  for (uint8_t p : ins) pinMode(p, INPUT_PULLUP);
  pinMode(P_TEMPL, INPUT_PULLUP);   // na vmesniku V1 notranji pull-up (D5)
  pinMode(P_RPM, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(P_RPM), onW, FALLING);
  Wire.begin(I2C_SDA, I2C_SCL, 400000);
  asOk = readAngle() >= 0;
  adsOk = adsStart(0); adsT = millis();
  Wire.beginTransmission(0x23); Wire.write(0x10); bhOk = Wire.endTransmission() == 0;   // BH1750 neprekinjeno, 1 lx
  uint8_t wake = 0; mpuOk = wr(0x68, 0x6B, &wake, 1);                                   // MPU6050 zbudi
  if (mpuOk && VIB_RPM) vibInit();
  mcpOk = mcpInit();                                                                    // releja takoj izklopljena
  lastSpdMs = lastWms = millis();
}

void loop() {
  uint32_t now = millis();
  { static uint32_t zadnji = 0; if (zadnji && now - zadnji > dbgGap) dbgGap = now - zadnji; zadnji = now; }
  esp_task_wdt_reset();
  readCommands();

  // --- AS5600: vzorčenje vsako 1 ms (do ~200 km/h brez izgube obratov) ---
  if ((int32_t)(now - nextAng) >= 0) {
    nextAng = now + 1;
    int16_t a = readAngle();
    if (a >= 0) {
      asOk = true;
      if (lastAng >= 0) {
        int16_t d = a - lastAng;
        if (d > 2048) d -= 4096; else if (d < -2048) d += 4096;
        angAcc += d;
      }
      lastAng = a;
    } else asOk = false;
  }

  // --- ADS1115: vsakih ~5 ms en kanal (A0 gorivo, A1 temp, A2 napetost, A3 NTC glave) ---
  if (adsOk && now - adsT >= 5) {
    float v = adsRead();
    if (v > -1) adsV[adsCh] = v; else adsOk = false;
    adsCh = (adsCh + 1) % 4; adsStart(adsCh); adsT = now;
  }

  // --- tresljaji: vsakih 20 ms poberi nabrane vzorce iz tipala ---
  if (mpuOk && VIB_RPM && (int32_t)(now - nextVib) >= 0) { nextVib = now + 20; vibPoll(now); }
  // tipalo je obmolknilo (padec napetosti ob zagonu motorja ga ponastavi, FIFO se izklopi): stare ocene ne kažemo, tipalo zbudimo znova
  if (mpuOk && VIB_RPM && now - vibLast > 1500) {
    rpmV = 0; vibHz = 0; vibQ = 0; vibA = 0;
    if (now - vibRetry > 2000) { vibRetry = now; vibInit(); }
  }

  if ((int32_t)(now - nextTx) < 0) return;
  nextTx = now + PERIOD_MS;

  // --- hitrost (okno 500 ms, glajenje) ---
  if (now - lastSpdMs >= 500) {
    float revs = fabsf(angAcc / 4096.0f);
    float s = revs / REV_PER_KM * 3600000.0f / (now - lastSpdMs);
    speed = speed * 0.5f + s * 0.5f;
    if (speed < 1) speed = 0;
    angAcc = 0; lastSpdMs = now;
  }

  // --- obrati (okno 250 ms) ---
  if (now - lastWms >= 250) {
    noInterrupts(); uint32_t n = wPulses; interrupts();
    float hz = (n - lastW) * 1000.0f / (now - lastWms);
    if (n != lastW) wSeen = true;                     // žica W je priklopljena: tresljajev ne rabimo
    float r = hz / W_HZ_PER_RPM / 1000.0f;            // ×1000 /min
    rpm = rpm * 0.6f + clampf(r, 0, 6) * 0.4f;
    if (rpm < 0.15f) rpm = 0;
    lastW = n; lastWms = now;
  }

  // --- analogni (ADS1115) ---
  ohmF = toOhm(adsV[0]); ohmT = toOhm(adsV[1]);
  tempF = ohmT < 0 ? -1 : lut(ohmT, T_OHM, T_POS, 5);
  if (ohmF >= 0) { float f = lut(ohmF, F_OHM, F_POS, 5); fuelF = fuelF < 0 ? f : fuelF * 0.97f + f * 0.03f; }
  volt = adsV[2] < 0 ? 0 : adsV[2] * VOLT_SCALE;

  // --- počasni senzorji (2× na sekundo) ---
  if ((int32_t)(now - nextSlow) >= 0) {
    nextSlow = now + 500;
    // tipalo, ki se ob zagonu ali po motnji ni javilo, poskusimo znova (prej je do ponovnega zagona ostalo izklopljeno)
    static uint8_t probe = 0;
    if (++probe >= 4) {                                  // vsaki 2 s
      probe = 0;
      if (!adsOk) { adsOk = adsStart(0); adsT = now; }
      if (!bhOk)  { Wire.beginTransmission(0x23); Wire.write(0x10); bhOk = Wire.endTransmission() == 0; }
      if (!mpuOk) { uint8_t wk = 0; mpuOk = wr(0x68, 0x6B, &wk, 1); if (mpuOk && VIB_RPM) vibInit(); }
    }
    uint8_t d[6];
    if (bhOk) { Wire.requestFrom((uint8_t)0x23, (uint8_t)2); if (Wire.available() >= 2) { uint16_t r = (Wire.read() << 8) | Wire.read(); lux = r / 1.2f; } }
    if (mpuOk && rd(0x68, 0x3B, d, 6)) {
      float ax = (int16_t)(d[0] << 8 | d[1]), ay = (int16_t)(d[2] << 8 | d[3]), az = (int16_t)(d[4] << 8 | d[5]);
      float r = atan2f(ay, az) * 57.2958f - ROLL_OFS, p = atan2f(-ax, sqrtf(ay * ay + az * az)) * 57.2958f - PITCH_OFS;
      roll = roll * 0.7f + clampf(r, -45, 45) * 0.3f; pitch = pitch * 0.7f + clampf(p, -45, 45) * 0.3f;
    }
  }

  // --- lučke (smerniki utripajo → drži 700 ms) ---
  if (on(P_SMER))  lastSmer = now;
  if (on(P_UTRIP)) lastUtrip = now;
  bool smer = lastSmer && now - lastSmer < 700, utrip = lastUtrip && now - lastUtrip < 700;
  bool olje = on(P_OLJE), bat = on(P_BAT);
  bool rpmEst = VIB_RPM && mpuOk && !wSeen && rpm < 0.15f && rpmV > 0.3f;   // brez žice W: obrati iz tresljajev
  float rpmOut = rpmEst ? rpmV : rpm;
  bool engine = rpmOut > 0.4f || (volt > 13.2f && !bat);
  bool ign = volt > 9.0f;
  cooling(now, ign, engine);

#if DEBUG
  Serial.printf("temp %.0f Ω  gorivo %.0f Ω  volt %.2f  W %.1f Hz  AS5600 %s kot %d  hitrost %.1f  lux %.0f  roll %.1f  pitch %.1f  ADS %s\n",
                ohmT, ohmF, volt, rpm * 1000 * W_HZ_PER_RPM, asOk ? "OK" : "NI", lastAng, speed, lux, roll, pitch, adsOk ? "OK" : "NI");
  return;
#endif

  char buf[1000]; int n = 0;
  n += snprintf(buf+n, sizeof buf-n, "{\"rpm\":%.2f,\"volt\":%.2f,\"engine\":%s,\"reverse\":%s,\"handbrake\":%s,"
                "\"left\":%s,\"right\":%s",
                rpmOut, clampf(volt, 0, 20), engine?"true":"false", on(P_REVERSE)?"true":"false", on(P_ZAVORE)?"true":"false",
                (smer||utrip)?"true":"false", (smer||utrip)?"true":"false");
  if (asOk)       n += snprintf(buf+n, sizeof buf-n, ",\"speed\":%.1f", speed);
  if (tempF >= 0) n += snprintf(buf+n, sizeof buf-n, ",\"temp\":%.3f", tempF);
  if (fuelF >= 0) n += snprintf(buf+n, sizeof buf-n, ",\"fuel\":%.3f", fuelF);
  if (mpuOk)      n += snprintf(buf+n, sizeof buf-n, ",\"roll\":%.1f,\"pitch\":%.1f", roll, pitch);
  if (mpuOk && VIB_RPM) n += snprintf(buf+n, sizeof buf-n, ",\"rpmEst\":%s,\"vib\":{\"hz\":%.1f,\"q\":%.2f,\"a\":%.4f,\"an\":%lu,\"ov\":%lu,\"er\":%lu,\"in\":%lu,\"cnt\":%u,\"id\":%u,\"ec\":%lu,\"tx\":%d,\"rc\":%d,\"gap\":%lu}",
                                      rpmEst?"true":"false", vibHz, clampf(vibQ, 0, 1), clampf(vibA, 0, 4),
                                      (unsigned long)dbgAn, (unsigned long)dbgOv, (unsigned long)dbgEr, (unsigned long)dbgIn, (unsigned)dbgCnt, (unsigned)dbgId, (unsigned long)dbgEc, dbgTx, dbgRc, (unsigned long)dbgGap);
  dbgGap = 0;
  n += snprintf(buf+n, sizeof buf-n,
    ",\"lamps\":{\"olje\":%s,\"bat\":%s,\"temp\":%s,\"zavore\":%s,\"nivo\":%s,\"dolge\":%s,"
    "\"smer\":%s,\"utrip\":%s,\"poz\":%s,\"megle\":%s,\"svecke\":%s,\"gorivo\":%s}}",
    olje?"true":"false", bat?"true":"false", digitalRead(P_TEMPL)==LOW?"true":"false",
    on(P_ZAVORE)?"true":"false", (on(P_NIVO)||lvl==0)?"true":"false", on(P_DOLGE)?"true":"false",
    smer?"true":"false", utrip?"true":"false", on(P_POZ)?"true":"false", on(P_MEGLE)?"true":"false",   // zelena = žica smernikov (K4/3), rdeč trikotnik = žica vseh štirih (K4/2)
    on(P_SVECKE)?"true":"false", on(P_REZERVA)?"true":"false");
  n += snprintf(buf+n-1, sizeof buf-n+1, ",\"cool\":{\"c\":%.1f,\"h\":%.1f,\"lvl\":%d,\"f1\":%d,\"f2\":%d,\"m1\":%d,\"m2\":%d,"
    "\"fu1\":%d,\"fu2\":%d,\"r1\":%lu,\"r2\":%lu,\"ok\":%d}}",
    coolC, headC, lvl, fanOn[0], fanOn[1], fanMode[0], fanMode[1], fuse[0], fuse[1],
    (unsigned long)(runMs[0] / 1000), (unsigned long)(runMs[1] / 1000), mcpOk) - 1;
  Serial.println(buf);
}
