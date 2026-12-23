"""Preverbe Bluetooth tipal (ble_senzorji.py): Mopeka, Victron Instant Readout, sestava paketa. Brez strojne opreme.
Zagon:  python3 test_ble.py"""
import ble_senzorji as S

ok = [0, 0]
def preveri(ime, p, info=""):
    ok[0] += 1; ok[1] += bool(p); print(("OK      " if p else "NAPAKA  ") + ime + (("  – " + str(info)) if info != "" else ""))

# --- Mopeka ---
d = bytes([0x03, 96, 60, 0x10, 0x41, 0, 0, 0, 0, 0])   # bat 3,0 V, temp 20 °C, raw 0x110 = 272, q = 1
m = S.mopeka(d)
preveri("Mopeka: baterija", m and m["bat"] == 3.0, m)
preveri("Mopeka: temperatura", m and m["temp"] == 20, m)
preveri("Mopeka: kakovost", m and m["q"] == 1, m)
k = 0.573045 - 0.002822 * 60 - 0.00000535 * 3600
preveri("Mopeka: višina (mm)", m and abs(m["mm"] - 272 * k) < 0.1, m)
preveri("Mopeka: prekratek paket", S.mopeka(b"\x01\x02") is None)
preveri("Mopeka: prazen", S.mopeka(None) is None)

# --- delež plina ---
preveri("plin: polovica", S.delez_plina(150, {}) == 0.5)
preveri("plin: polno 160/320", S.delez_plina(160, {"polnoMm": 320}) == 0.5)
preveri("plin: s prazenMm", S.delez_plina(160, {"polnoMm": 310, "prazenMm": 10}) == 0.5)
preveri("plin: nad polno", S.delez_plina(500, {}) == 1.0)
preveri("plin: pod prazno", S.delez_plina(-5, {}) == 0.0)
preveri("plin: napačne nastavitve", S.delez_plina(150, {"polnoMm": "x"}) == 0.5)
preveri("plin: polno < prazno", S.delez_plina(150, {"polnoMm": 10, "prazenMm": 20}) == 0.5)

# --- Victron vrednosti ---
v = S.victron_vrednosti({"soc": 87.4, "voltage": 12.85, "current": -4.5})
preveri("Victron: soc", v.get("soc") == 0.874, v)
preveri("Victron: napetost", v.get("v") == 12.85, v)
preveri("Victron: tok", v.get("a") == -4.5, v)
preveri("Victron: merilnik baterije", v.get("monitor") is True, v)
v = S.victron_vrednosti({"solar_power": 120, "voltage": 13.6})
preveri("Victron: sončna moč", v.get("solar") == 120, v)
preveri("Victron: regulator ni merilnik", "monitor" not in v, v)
v = S.victron_vrednosti({"ac_apparent_power": 350})
preveri("Victron: razsmernik AC", v.get("ac") == 350, v)
v = S.victron_vrednosti({"voltage": 48.0, "soc": 150, "current": 999})
preveri("Victron: nesmiselne vrednosti zavržene", v == {}, v)

class Paket:
    def get_soc(self): return 50.0
    def get_voltage(self): return 12.4
    def get_current(self): raise RuntimeError("ni")
p = S.victron_vrednosti(Paket())
preveri("Victron: predmet z get_*", p.get("soc") == 0.5 and p.get("v") == 12.4 and "a" not in p, p)

# --- pravi šifriran paket (primer iz knjižnice victron_ble) ---
podatki = bytes.fromhex("100289a30234120062fa87f02d9c4666153530ddc60960")
r = S.victron_razcleni(podatki, "00112233445566778899aabbccddeeff")
try:
    import victron_ble  # noqa
    preveri("Victron: šifriran paket – soc", r and r.get("soc") == 0.874, r)
    preveri("Victron: šifriran paket – napetost", r and r.get("v") == 12.85, r)
    preveri("Victron: šifriran paket – tok", r and r.get("a") == -4.5, r)
    preveri("Victron: napačen ključ", S.victron_razcleni(podatki, "ff" * 16) in (None, {}) or
            S.victron_razcleni(podatki, "ff" * 16).get("soc") != 0.874)
except ImportError:
    preveri("Victron: brez knjižnice vrne None", r is None)
preveri("Victron: smeti", S.victron_razcleni(b"\x00\x01", "00" * 16) is None)

# --- sestava house ---
h = S.sestavi_house([{"v": 13.6, "solar": 100}, {"soc": 0.8, "v": 12.7, "a": -3.0, "monitor": True}, {"solar": 50, "ac": 200}])
preveri("house: v od merilnika", h.get("v") == 12.7, h)
preveri("house: soc", h.get("soc") == 0.8, h)
preveri("house: sončna moč seštevek", h.get("solar") == 150, h)
preveri("house: AC", h.get("ac") == 200, h)
h = S.sestavi_house([{"v": 13.6, "a": 5.0}])
preveri("house: brez merilnika vzame regulator", h == {"v": 13.6, "a": 5.0}, h)

# --- zbiralnik ---
z = S.Zbiralnik({"mopeka": {"mac": "aa:bb:cc:dd:ee:ff", "polnoMm": 300}})
preveri("zbiralnik: prazen", z.paket(0) is None)
z.oglas("AA:BB:CC:DD:EE:FF", {S.MOPEKA_ID: d}, 100.0)
p = z.paket(101.0)
preveri("zbiralnik: plin", p and p.get("ble") is True and 0 < p.get("gas", 0) <= 1 and "gasMm" in p, p)
preveri("zbiralnik: staro se ne pošlje", z.paket(100.0 + S.STAROST + 1) is None)
z.oglas("11:22:33:44:55:66", {S.MOPEKA_ID: d}, 200.0)
preveri("zbiralnik: tuja jeklenka prezrta", "11:22:33:44:55:66" not in z.zadnje)
z.oglas("AA:BB:CC:DD:EE:FF", {S.MOPEKA_ID: bytes([3, 96, 60, 0x10, 0x01, 0, 0, 0, 0, 0])}, 300.0)
preveri("zbiralnik: kakovost 0 prezrta", z.paket(301.0) is None)
z2 = S.Zbiralnik({"victron": [{"mac": "AA:00:00:00:00:01", "kljuc": "00112233445566778899aabbccddeeff"}]})
z2.oglas("aa:00:00:00:00:01", {S.VICTRON_ID: podatki}, 10.0)
p = z2.paket(11.0)
try:
    import victron_ble  # noqa
    preveri("zbiralnik: Victron house", p and p.get("house", {}).get("soc") == 0.874, p)
except ImportError:
    preveri("zbiralnik: Victron brez knjižnice", p is None)
z3 = S.Zbiralnik("napaka")
preveri("zbiralnik: napačne nastavitve", z3.paket(0) is None)

print("\n%d/%d preverb uspešnih" % (ok[1], ok[0]))
raise SystemExit(0 if ok[0] == ok[1] else 1)
