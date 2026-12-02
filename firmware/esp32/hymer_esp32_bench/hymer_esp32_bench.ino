/* Hymer Smart Cockpit – ESP32, 1. korak: SIMULACIJA NA MIZI
 *
 * ESP32 je z USB kablom priklopljen na Raspberry Pi 5.
 * Vsakih 100 ms pošlje eno vrstico JSON (115200 baud), ki jo pi_bridge.py
 * preda števcu. Ta program še NE bere senzorjev – simulira krožno vožnjo
 * (~2 min), da preizkusiš celotno verigo ESP32 → Pi → števec na zaslonu.
 *
 * Potek kroga:
 *   0–5 s    kontakt, motor ne teče (lučki olje in polnjenje svetita)
 *   5–15 s   motor v prostem teku, ročna zavora
 *   15–45 s  speljevanje in pospeševanje skozi prestave do ~90 km/h
 *   45–70 s  vožnja, dolge luči, desni smernik
 *   70–95 s  zaviranje, levi smernik, ustavljanje
 *   95–120 s mirovanje, ročna zavora, motor teče
 *
 * Nalaganje: Arduino IDE → Board "ESP32 Dev Module" (ali tvoja plošča),
 * Upload Speed 921600, nato Upload. Knjižnice niso potrebne.
 *
 * Vrednosti (enake kot v NAMESTITEV.md):
 *   speed km/h · rpm ×1000 /min · temp, fuel 0–1 (lega kazalca) · volt V
 *   oilPressure bar · oilTemp °C · boost bar · egt °C · lamps {…}
 */

#ifndef LED_BUILTIN
#define LED_BUILTIN 2            // večina plošč ESP32 DevKit ima modro LED na GPIO2
#endif

const uint32_t PERIOD_MS = 100;  // 10 paketov na sekundo (števec rabi vsaj 5)
const float    CYCLE_S   = 120;  // dolžina simuliranega kroga

float speed = 0, rpm = 0, temp = 0.30f, fuel = 0.62f;
uint32_t nextTx = 0;

const float GEAR[] = {0, 0.118f, 0.068f, 0.045f, 0.034f, 0.027f};   // obrati ×1000 na km/h

float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }
float approach(float v, float target, float rate) { return v + (target - v) * rate; }

void setup() {
  Serial.begin(115200);
  pinMode(LED_BUILTIN, OUTPUT);
  delay(300);
}

void loop() {
  uint32_t now = millis();
  if ((int32_t)(now - nextTx) < 0) return;
  nextTx = now + PERIOD_MS;

  float t = fmodf(now / 1000.0f, CYCLE_S);
  bool engine    = t >= 5;
  bool handbrake = t < 15 || t >= 97;
  bool high      = t >= 45 && t < 70;
  bool right     = t >= 50 && t < 56;
  bool left      = t >= 74 && t < 79;

  // ciljna hitrost po fazah
  float target = 0;
  if (t >= 15 && t < 45)      target = 90.0f * (t - 15) / 30.0f;
  else if (t >= 45 && t < 70) target = 88 + 4 * sinf(t * 0.4f);
  else if (t >= 70 && t < 95) target = 90.0f * (95 - t) / 25.0f;
  speed = clampf(approach(speed, target, 0.08f), 0, 160);
  if (speed < 0.3f) speed = 0;

  // obrati glede na prestavo
  int gear = speed < 15 ? 1 : speed < 30 ? 2 : speed < 50 ? 3 : speed < 72 ? 4 : 5;
  float rpmT = engine ? fmaxf(0.85f, speed * GEAR[gear]) : 0;
  rpm = clampf(approach(rpm, rpmT, 0.25f), 0, 4.8f);

  // počasne vrednosti
  if (engine) temp = approach(temp, 0.55f, 0.002f);       // segrevanje do delovne temperature
  fuel = clampf(fuel - speed * 0.0000004f, 0.05f, 1);
  if (fuel <= 0.06f) fuel = 0.62f;                          // ponovno "natoči" za neskončen preizkus

  float volt  = engine ? 14.1f + 0.1f * sinf(t) : 12.4f;
  float oilP  = engine ? clampf(0.8f + rpm * 0.9f, 0, 5) : 0;
  float boost = engine ? clampf((rpm - 1.4f) * 0.35f * (target > speed ? 1.0f : 0.3f), 0, 0.9f) : 0;
  float egt   = engine ? 180 + rpm * 90 + boost * 220 : 30;
  float oilT  = engine ? 60 + temp * 50 : 25;

  char buf[520];
  snprintf(buf, sizeof buf,
    "{\"speed\":%.1f,\"rpm\":%.2f,\"temp\":%.3f,\"fuel\":%.3f,\"volt\":%.2f,"
    "\"oilPressure\":%.2f,\"boost\":%.2f,\"egt\":%.0f,\"oilTemp\":%.0f,"
    "\"engine\":%s,\"handbrake\":%s,\"reverse\":false,\"left\":%s,\"right\":%s,"
    "\"lamps\":{\"olje\":%s,\"bat\":%s,\"temp\":false,\"zavore\":%s,\"nivo\":false,"
    "\"dolge\":%s,\"smer\":%s,\"poz\":true,\"megle\":false,\"svecke\":%s,\"gorivo\":%s}}",
    speed, rpm, temp, fuel, volt, oilP, boost, egt, oilT,
    engine ? "true" : "false", handbrake ? "true" : "false",
    left ? "true" : "false", right ? "true" : "false",
    engine ? "false" : "true", engine ? "false" : "true", handbrake ? "true" : "false",
    high ? "true" : "false", (left || right) ? "true" : "false",
    (t >= 1 && t < 4) ? "true" : "false", fuel < 0.12f ? "true" : "false");
  Serial.println(buf);
  digitalWrite(LED_BUILTIN, (now / PERIOD_MS) & 1);        // utripanje = pošilja
}
