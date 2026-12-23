#!/usr/bin/env python3
"""Brezžična tipala prek Bluetootha (BLE), ki jih Pi posluša sam – brez dodatne strojne opreme.

* Mopeka (plinska jeklenka, ultrazvok od spodaj): proizvajalec 0x0059, 10 bajtov podatkov.
* Victron »Instant Readout« (SmartShunt, BMV, SmartSolar, Phoenix, Orion ...): proizvajalec 0x02E1,
  podatki šifrirani (AES-CTR) s ključem iz aplikacije VictronConnect (Settings → Product info → Encryption data).
  Razčleni jih knjižnica victron_ble (pip3 install --break-system-packages --no-deps victron-ble).

Nastavitve (nastavitve.json):
    "ble": {"mopeka": {"mac": "AA:BB:CC:DD:EE:FF", "polnoMm": 300, "prazenMm": 0},
            "victron": [{"mac": "AA:BB:..", "kljuc": "32 šestnajstiških znakov"}]}

Paket za števec (vsako sekundo, samo sveži podatki, starejši od 120 s se ne pošljejo):
    {"ble": true, "house": {"soc": 0..1, "v": V, "a": A, "solar": W, "ac": W}, "gas": 0..1, "gasMm": mm}
"""
import asyncio, time

MOPEKA_ID = 0x0059
VICTRON_ID = 0x02E1
STAROST = 120.0          # s – starejših podatkov ne pošiljamo
PROPAN = (0.573045, -0.002822, -0.00000535)   # Mopeka: hitrost zvoka v propanu glede na temperaturo


def mopeka(data):
    """10 bajtov podatkov proizvajalca 0x0059 → dict ali None."""
    if not data or len(data) < 10:
        return None
    temp_raw = data[2] & 0x7F
    raw = ((data[4] << 8) + data[3]) & 0x3FFF
    koef = PROPAN[0] + PROPAN[1] * temp_raw + PROPAN[2] * temp_raw * temp_raw
    return {"hw": data[0], "bat": round(data[1] / 32.0, 2), "temp": temp_raw - 40,
            "mm": round(raw * koef, 1), "q": data[4] >> 6}


def delez_plina(mm, nast):
    """Višina tekočine v mm → delež polnosti 0..1 (polnoMm privzeto 300 mm, prazenMm 0)."""
    polno = nast.get("polnoMm", 300) if isinstance(nast, dict) else 300
    prazno = nast.get("prazenMm", 0) if isinstance(nast, dict) else 0
    if not isinstance(polno, (int, float)) or not isinstance(prazno, (int, float)) or polno <= prazno:
        polno, prazno = 300, 0
    return round(min(1.0, max(0.0, (mm - prazno) / (polno - prazno))), 3)


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def victron_vrednosti(p):
    """Razčlenjen paket victron_ble (predmet z get_* ali dict) → dict z znanimi polji."""
    def dobi(ime):
        if isinstance(p, dict):
            return p.get(ime)
        fn = getattr(p, "get_" + ime, None)
        try:
            return fn() if callable(fn) else None
        except Exception:
            return None
    out = {}
    soc = _f(dobi("soc"))
    if soc is not None and 0 <= soc <= 100:
        out["soc"] = round(soc / 100.0, 3)
    v = _f(dobi("voltage"))
    if v is not None and 0 < v <= 20:
        out["v"] = round(v, 2)
    a = _f(dobi("current"))
    if a is not None and -300 <= a <= 300:
        out["a"] = round(a, 1)
    s = _f(dobi("solar_power"))
    if s is not None and 0 <= s <= 2000:
        out["solar"] = round(s)
    ac = _f(dobi("ac_apparent_power"))
    if ac is None:
        ac = _f(dobi("ac_power"))
    if ac is not None and 0 <= ac <= 5000:
        out["ac"] = round(ac)
    if "soc" in out or ("v" in out and "a" in out):
        out["monitor"] = True          # merilnik baterije (SmartShunt/BMV) ima prednost pri v in a
    return out


def victron_razcleni(data, kljuc):
    """Šifriran paket 0x02E1 → dict ali None (napačen ključ, neznana naprava, ni knjižnice)."""
    try:
        from victron_ble.devices import detect_device_type
        cls = detect_device_type(data)
        if cls is None:
            return None
        return victron_vrednosti(cls(kljuc).parse(data))
    except Exception:
        return None


def sestavi_house(naprave):
    """Vrednosti več naprav Victron združi: v in a od merilnika baterije, sončna in AC moč se seštejeta."""
    h = {}
    mon = [d for d in naprave if d.get("monitor")]
    for d in (mon or naprave):
        for k in ("soc", "v", "a"):
            if k in d and k not in h:
                h[k] = d[k]
    for k in ("solar", "ac"):
        vs = [d[k] for d in naprave if k in d]
        if vs:
            h[k] = sum(vs)
    return h


class Zbiralnik:
    """Zadnje vrednosti po MAC naslovih; paket sestavi samo iz svežih."""
    def __init__(self, nast):
        self.nast = nast if isinstance(nast, dict) else {}
        m = self.nast.get("mopeka") if isinstance(self.nast.get("mopeka"), dict) else {}
        self.mop_mac = str(m.get("mac", "")).upper()
        self.mop_nast = m
        self.vic = {str(v.get("mac", "")).upper(): str(v.get("kljuc", ""))
                    for v in self.nast.get("victron", []) if isinstance(v, dict) and v.get("mac") and v.get("kljuc")}
        self.zadnje = {}          # mac -> (t, vrsta, vrednosti)

    def oglas(self, mac, mfr, t):
        """mfr: dict {id proizvajalca: bajti}."""
        mac = str(mac).upper()
        if MOPEKA_ID in mfr and (not self.mop_mac or mac == self.mop_mac):
            m = mopeka(mfr[MOPEKA_ID])
            if m and m["q"] >= 1:                 # kakovost 0 = branje ni zanesljivo
                self.zadnje[mac] = (t, "mop", m)
        if VICTRON_ID in mfr and mac in self.vic:
            v = victron_razcleni(mfr[VICTRON_ID], self.vic[mac])
            if v:
                self.zadnje[mac] = (t, "vic", v)

    def paket(self, t):
        sveze = [(k, v) for (tt, k, v) in self.zadnje.values() if t - tt <= STAROST]
        if not sveze:
            return None
        p = {"ble": True}
        vic = [v for k, v in sveze if k == "vic"]
        if vic:
            h = sestavi_house(vic)
            if h:
                p["house"] = h
        mop = [v for k, v in sveze if k == "mop"]
        if mop:
            p["gasMm"] = mop[0]["mm"]
            p["gas"] = delez_plina(mop[0]["mm"], self.mop_nast)
        return p if len(p) > 1 else None


async def zanka(nast, poslji, log=print):
    """Posluša BLE (bleak) in vsako sekundo pošlje paket. Brez knjižnice bleak ali brez nastavitev se konča."""
    if not isinstance(nast, dict) or not (nast.get("mopeka") or nast.get("victron")):
        return
    try:
        from bleak import BleakScanner
    except Exception as e:
        log("Bluetooth tipala niso na voljo (bleak):", e)
        return
    z = Zbiralnik(nast)

    def ob_oglasu(dev, adv):
        try:
            z.oglas(dev.address, dict(adv.manufacturer_data or {}), time.time())
        except Exception:
            pass
    while True:
        try:
            async with BleakScanner(detection_callback=ob_oglasu):
                log("Bluetooth tipala: poslušam")
                while True:
                    p = z.paket(time.time())
                    if p:
                        await poslji(p)
                    await asyncio.sleep(1)
        except Exception as e:
            log("Bluetooth tipala – napaka, poskusim znova čez 30 s:", e)
            await asyncio.sleep(30)
