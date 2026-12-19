#!/usr/bin/env python3
"""Hymer – dodatki mostu za ploščo V5.6e, ploščo 1DIN in zadnjo enoto. Samo računanje, brez strojne opreme (da se da preveriti na mizi).

* pretvori(paket, nastavitve)  – surove vrednosti ESP32 (Hz, mV) in paket zadnje enote pretvori v podatke, ki jih števec že pozna.
* Dajalnik                     – vrtljivi gumb (dva signala A, B) -> koraki levo/desno.
* Izklop                       – kdaj se Pi po odvzemu kontakta ugasne in kdaj ostane vklopljen (kamp).

NASTAVITVE (~/cockpit/nastavitve.json), vse po želji:
  "wHzNaObrat": 0.25        Hz na sponki W pri 1 obratu/min motorja (obrati = Hz / to)
  "napHzNaObrat": 1.5       enako za merjenje iz valovitosti napajanja
  "oljeTlak": {"v0": 0.5, "v1": 4.5, "bar": 10}     tipalo tlaka olja: napetost pri 0 bar, pri polnem obsegu, obseg v barih
  "oljeTemp": {"r25": 10000, "b": 3950}             tipalo temperature olja (NTC): upornost pri 25 °C in koeficient B
  "tipalaSpredaj": ["tOut", "tIn"]                  kaj merijo tipala DS18B20 na glavni plošči, po vrsti (tOut, tIn, tFr ali "")
  "tipalaZadaj": ["tFr"]                            enako za tipala na zadnji enoti
  "vhod1": "door", "vhod2": "step"                  kaj pomenita VHOD 1 in VHOD 2 na glavni plošči (door, step, mains)
  "voda": {"cista": "a", "odpadna": "b"}            vir nivoja: "a"/"b" = stopenjska sonda REZ A/B, "r1"/"r2" = RADAR 1/2 na zadnji enoti
  "nagib": {"gor": "+y", "naprej": "+z", "desno": "-x", "roll0": 0, "pitch0": 0}
                            tipalo nagiba na plošči V5.6f: katera os čipa kaže gor, naprej in desno (plošča stoji pokonci),
                            in odčitek na ravnem (roll0, pitch0), ki se odšteje
  "gumbKorak": 2, "gumbObrni": false                vrtljivi gumb: prehodov na en zaskok (EC11E18244A5: 2) in smer
  "izklopS": 30, "kampMin": 20                      sekunde do izklopa po odvzemu kontakta; minute delovanja v kampu po zadnjem dotiku
"""
import math

_ST = lambda v: not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)
TEMP_KLJUCI = ("tOut", "tIn", "tFr")
VHOD_KLJUCI = ("door", "step", "mains")


def _ntc_c(mv, r25, b, r_gor=10000.0, vcc=3300.0):
    """NTC proti masi, zgoraj upor r_gor na 3,3 V. Vrne °C ali None (odprto, kratek stik)."""
    if not 60 <= mv <= 3200:
        return None
    r = r_gor * mv / (vcc - mv)
    return 1.0 / (1.0 / 298.15 + math.log(r / r25) / b) - 273.15


_OSI = {"+x": (0, 1), "-x": (0, -1), "+y": (1, 1), "-y": (1, -1), "+z": (2, 1), "-z": (2, -1)}
NAGIB_PRIVZETO = {"gor": "+y", "naprej": "+z", "desno": "-x"}


def nagib(acc, n=None):
    """Pospeški čipa (v g) -> (roll, pitch) v stopinjah, ali None. Osi so nastavljive, ker je od lege čipa na plošči in
    plošče v vozilu odvisno, katera kaže kam. Privzeto: plošča pokonci, deli gledajo proti motorju."""
    if not (isinstance(acc, list) and len(acc) == 3 and all(_ST(v) and -4 <= v <= 4 for v in acc)):
        return None
    n = n if isinstance(n, dict) else {}
    v = {}
    for ime, privzeto in NAGIB_PRIVZETO.items():
        i, p = _OSI.get(n.get(ime), _OSI[privzeto])
        v[ime] = acc[i] * p
    if len({_OSI.get(n.get(k), _OSI[NAGIB_PRIVZETO[k]])[0] for k in NAGIB_PRIVZETO}) < 3:
        return None                                                  # dve smeri na isti osi: nastavitev je napačna
    if math.hypot(v["gor"], v["desno"], v["naprej"]) < 0.5:
        return None                                                  # tipalo ne meri težnosti (okvara)
    r = math.degrees(math.atan2(v["desno"], v["gor"])) - (n["roll0"] if _ST(n.get("roll0")) else 0)
    p = math.degrees(math.atan2(v["naprej"], math.hypot(v["desno"], v["gor"]))) - (n["pitch0"] if _ST(n.get("pitch0")) else 0)
    return round(min(max(r, -45.0), 45.0), 1), round(min(max(p, -45.0), 45.0), 1)


def _temperature(vrednosti, kljuci, ven):
    if not isinstance(vrednosti, list) or not isinstance(kljuci, list):
        return
    for v, k in zip(vrednosti, kljuci):
        if k in TEMP_KLJUCI and _ST(v) and -55 <= v <= 125:      # -127 = tipalo se ni odzvalo
            ven[k] = round(float(v), 1)


def pretvori(obj, nast=None):
    """Vrne nov paket za števec. Neznanih ali pokvarjenih vrednosti ne prepiše v nič izmišljenega – samo izpusti jih."""
    if not isinstance(obj, dict):
        return obj
    n = nast if isinstance(nast, dict) else {}
    ven = {k: v for k, v in obj.items() if k not in ("zadaj", "rssi", "v56", "wHz", "rpmVir")}
    # --- obrati: umeritev na Pi-ju, brez ponovnega nalaganja programa na ESP32 ---
    if _ST(obj.get("wHz")):
        k = n.get("napHzNaObrat") if obj.get("rpmVir") == 2 else n.get("wHzNaObrat")
        if _ST(k) and k > 0:
            ven["rpm"] = round(min(max(obj["wHz"] / k / 1000.0, 0.0), 8.0), 2)
    # --- dodatni vhodi glavne plošče ---
    v = obj.get("v56")
    if isinstance(v, dict):
        t = n.get("oljeTlak")
        if isinstance(t, dict) and _ST(v.get("op")) and all(_ST(t.get(i)) for i in ("v0", "v1", "bar")) and t["v1"] > t["v0"]:
            u = v["op"] * 1.5 / 1000.0                                # delilnik 10k/20k na plošči
            if t["v0"] - 0.25 <= u <= t["v1"] + 0.25:                 # zunaj tega tipalo ni priklopljeno ali je v okvari
                ven["oilPressure"] = round(min(max((u - t["v0"]) / (t["v1"] - t["v0"]) * t["bar"], 0.0), 10.0), 2)
        t = n.get("oljeTemp")
        if isinstance(t, dict) and _ST(v.get("ot")) and _ST(t.get("r25")) and _ST(t.get("b")) and t["r25"] > 0 and t["b"] > 0:
            c = _ntc_c(v["ot"], t["r25"], t["b"])
            if c is not None and -40 <= c <= 180:
                ven["oilTemp"] = round(c, 1)
        np_ = nagib(v.get("acc"), n.get("nagib"))
        if np_:
            ven["roll"], ven["pitch"] = np_
        _temperature(v.get("ow"), n.get("tipalaSpredaj"), ven)
        for i in (1, 2):
            k = n.get("vhod%d" % i)
            if k in VHOD_KLJUCI and v.get("in%d" % i) in (0, 1):
                ven[k] = bool(v["in%d" % i])
    # --- zadnja enota ---
    z = obj.get("zadaj")
    if isinstance(z, dict):
        h = {}
        if _ST(z.get("b1")) and 5 <= z["b1"] <= 20:                   # pod 5 V akumulator ni priklopljen
            h["v"] = round(float(z["b1"]), 2)
            if _ST(z.get("i")) and -300 <= z["i"] <= 300:
                h["a"] = round(float(z["i"]), 1)
        if h:
            ven["house"] = h
        vn = n.get("voda") if isinstance(n.get("voda"), dict) else {}
        w = {}
        for kljuc, ime, privzeto in (("fresh", "cista", "a"), ("grey", "odpadna", "b")):
            vir = vn.get(ime, privzeto)
            if vir in ("a", "b"):
                s = z.get("wa" if vir == "a" else "wb")
                if _ST(s) and 0 <= s <= 4:                            # -2 = stopnje se med seboj ne ujemajo
                    w[kljuc] = s / 4.0
            elif vir in ("r1", "r2"):
                s = z.get(vir)
                if _ST(s) and 0 <= s <= 100:                          # -1 = tipala ni
                    w[kljuc] = s / 100.0
        if w:
            ven["water"] = w
        _temperature(z.get("t"), n.get("tipalaZadaj"), ven)
    return ven


class Dajalnik:
    """Vrtljivi gumb z izhodoma A in B (sklenjeno na maso = 0). Vsaka sprememba se sporoči s spremeni(a, b); vrne −1, 0 ali +1.
    korak = število prehodov na en zaskok (EC11E18244A5: 36 zaskokov, 18 impulzov na obrat -> 2). Odskakovanje kontaktov
    (naprej–nazaj na istem signalu) se samo izniči, neveljaven skok obeh signalov hkrati se prezre."""
    _T = {(0, 1): 1, (1, 3): 1, (3, 2): 1, (2, 0): 1, (1, 0): -1, (3, 1): -1, (2, 3): -1, (0, 2): -1}

    def __init__(self, korak=2, obrni=False, a=1, b=1):
        self.korak = korak if korak in (1, 2, 4) else 2
        self.smer = -1 if obrni else 1
        self.s = (int(bool(a)) << 1) | int(bool(b))
        self.n = 0

    def spremeni(self, a, b):
        s = (int(bool(a)) << 1) | int(bool(b))
        d = self._T.get((self.s, s), 0)
        self.s = s
        self.n += d
        k = 0
        if abs(self.n) >= self.korak:
            k = 1 if self.n > 0 else -1
            self.n -= k * self.korak
        mirno = (0, 3) if self.korak == 2 else (3,) if self.korak == 4 else (0, 1, 2, 3)
        if s in mirno:
            self.n = 0                                               # v mirovni legi ne sme ostati nič: po neveljavnem skoku začni znova
        return k * self.smer


class Izklop:
    """Odloča, kdaj se Pi ugasne. korak(kontakt, zdaj) vrne (dejanje, sekunde): dejanje je None, "opozori" ali "ugasni".

    * Kontakt vklopljen: nič.
    * Kontakt izklopljen po vožnji: po izklop_s sekundah ugasni. Dotik gumba ali ukaz z daljinca vmes pomeni »ostajam«:
      preide v kamp.
    * Zagon brez kontakta (tipka VKLOP): takoj kamp.
    * Kamp: ugasne kamp_s sekund po zadnjem dotiku. Zadnjo minuto opozarja, dotik čas podaljša."""

    def __init__(self, izklop_s=30, kamp_s=1200):
        self.izklop_s, self.kamp_s = max(5, izklop_s), max(60, kamp_s)
        self.vozil = False
        self.kamp = False
        self.od = None          # trenutek odvzema kontakta ali zadnjega dotika

    def dotik(self, zdaj):
        if self.od is not None:              # kontakta ni: dotik pomeni, da nekdo še uporablja zaslon
            self.kamp = True
            self.od = zdaj

    def korak(self, kontakt, zdaj):
        if kontakt:
            self.vozil, self.kamp, self.od = True, False, None
            return None, 0
        if self.od is None:
            self.od = zdaj
            if not self.vozil:
                self.kamp = True
        rok = self.kamp_s if self.kamp else self.izklop_s
        ostane = rok - (zdaj - self.od)
        if ostane <= 0:
            return "ugasni", 0
        if not self.kamp or ostane <= 60:
            return "opozori", int(math.ceil(ostane))
        return None, int(math.ceil(ostane))
