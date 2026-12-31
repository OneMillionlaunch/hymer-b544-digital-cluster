#!/usr/bin/env python3
"""Hymer Smart Cockpit – meritve na Pi-ju: hitrost, kilometri, GPS in umeritve.

Modul nima nobene povezave navzven (ne bere serijskih vrat, ne odpira omrežja). Most (pi_bridge.py)
mu podaja pakete ESP32 in GPS ter uro, modul pa vrača popravljene pakete za števec.

Kaj dela:
* HITROST S PLETENICE: ESP32 računa hitrost s stalnico REV_PER_KM. Modul jo pomnoži s faktorjem,
  ki ga sam umeri po GPS (enakomerna vožnja nad 30 km/h).
* KILOMETRI: sešteva pot, jo trajno hrani v dveh datotekah (glavna + rezerva, obe s kontrolno vsoto)
  in pošilja števcu kot "odo" in "trip".
* PRVI VNOS: stanje kilometrov se vnese enkrat, potem je zaklenjeno. Popravek je mogoč samo, če
  uporabnik prepiše trenutno stanje; vsaka sprememba gre v dnevnik (kilometri_dnevnik.csv).
* SAMO GPS (brez pletenice): hitrost je zglajena, pod 3 km/h je nič, skoki signala se zavržejo.
  Brez signala (predor) števec 60 s kaže zadnjo hitrost kot OCENO, potem nič; ko se signal vrne,
  se manjkajoča pot prišteje iz razdalje med zadnjo in prvo točko.
* GORIVO IN TEMPERATURA: popravek po točkah (»zdaj je poln«, »zdaj je rezerva«, »zdaj je 85 °C«).
* UMERITEV GORIVA OB TOČENJU: med točenjem od rezerve do vrha beleži plovec. Črpalka toči približno
  enakomerno, zato čas pove, koliko goriva je že v rezervoarju; iz enega točenja nastane cela krivulja.
"""
import csv, hashlib, json, math, os, time
from collections import deque

RES_DELEZ = 0.10          # delež rezervoarja, ko se prižge rezerva (ocena – popravi po meritvi)
GPS_MRTVO = 3.0           # km/h: pod tem je hitrost po GPS nič
GPS_TAU = 1.5             # s: glajenje hitrosti po GPS
GPS_SKOK = 25.0           # km/h na sekundo: večja sprememba je napaka signala
GPS_IZPAD = 2.5           # s brez veljavne točke = izpad signala
OCENA_S = 60.0            # s: toliko časa se ob izpadu kaže zadnja hitrost kot ocena
VRZEL_MAX_S = 900.0       # daljših izpadov ne dopolnjujemo
VRZEL_MAX_KMH = 130.0     # dopolnjena pot ne sme pomeniti višje povprečne hitrosti
UM_MIN_GPS, UM_MIN_ESP = 30.0, 15.0     # km/h: umerjanje samo pri vožnji
UM_VZORCEV = 60           # toliko enakomernih vzorcev za prvo umeritev
ESP_SVEZ = 3.0            # s: po tem času brez hitrosti z ESP32 velja, da pletenice ni
SHRANI_S, SHRANI_KM = 60.0, 0.5
TOC_MIN_S = 30.0          # s: krajše točenje ni dovolj za krivuljo
TOC_MAX_S = 1500.0        # s: po 25 minutah se snemanje samo prekliče
TOC_MIN_DVIG = 0.15       # plovec se mora dvigniti vsaj za toliko (delež skale)
TOC_TOCK = 8              # toliko točk ima krivulja (kot Popravek)


KM_MI = 0.621371192


def v_mi(km):
    """Cele milje na števcu; kilometri ostanejo osnova. Majhen dodatek, da se vpisane milje pokažejo enake."""
    return int(km * KM_MI + 1e-4)


def v_km(mi):
    return mi / KM_MI + 0.01                    # stanje se javlja na 0,01 km: brez dodatka bi se lahko pokazala 1 milja manj


def razdalja_km(a, b):
    """Razdalja med točkama (lat, lon) v km."""
    r = 6371.0088
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(h)))


class Popravek:
    """Popravek po točkah: surova vrednost -> prava vrednost, med točkami ravna črta."""

    def __init__(self, lo, hi, tocke=None):
        self.lo, self.hi = lo, hi
        self.tocke = [tuple(map(float, p)) for p in (tocke or []) if len(p) == 2][:8]

    def dodaj(self, surova, prava):
        surova, prava = float(surova), min(max(float(prava), self.lo), self.hi)
        razpon = self.hi - self.lo
        self.tocke = [p for p in self.tocke if abs(p[0] - surova) > 0.03 * razpon]
        self.tocke.append((surova, prava))
        self.tocke.sort()
        self.tocke = self.tocke[-8:]

    def _vse(self):
        razpon = self.hi - self.lo
        t = list(self.tocke)
        if not t:
            return [(self.lo, self.lo), (self.hi, self.hi)]
        if t[0][0] - self.lo > 0.02 * razpon:
            t.insert(0, (self.lo, min(self.lo, t[0][1])))
        if self.hi - t[-1][0] > 0.02 * razpon:
            t.append((self.hi, max(self.hi, t[-1][1])))
        out, top = [], -1e9
        for x, y in t:                      # prava vrednost ne sme padati
            top = max(top, y)
            out.append((x, top))
        return out

    def __call__(self, x):
        t = self._vse()
        if x <= t[0][0]:
            return t[0][1]
        for (x0, y0), (x1, y1) in zip(t, t[1:]):
            if x <= x1:
                return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        return t[-1][1]


class Merilnik:
    def __init__(self, mapa, ura=time.time):
        self.mapa, self.ura = mapa, ura
        self.f_glavna = os.path.join(mapa, "meritve_stanje.json")
        self.f_rezerva = os.path.join(mapa, "meritve_stanje.rezerva.json")
        self.f_dnevnik = os.path.join(mapa, "kilometri_dnevnik.csv")
        s = self._nalozi()
        self.odo = float(s.get("odo", 0.0))
        self.odo_vnesen = bool(s.get("odo_vnesen", False))
        self.trip = float(s.get("trip", 0.0))
        self.k = float(s.get("k", 1.0))
        self.k_umerjen = bool(s.get("k_umerjen", False))
        self.samo_gps = bool(s.get("samo_gps", False))
        self.gorivo = Popravek(0.0, 1.0, s.get("gorivo"))
        r = s.get("rezervoar")
        self.rezervoar = float(r) if isinstance(r, (int, float)) and not isinstance(r, bool) and 20 <= r <= 300 else None
        self.toc = None                   # snemanje točenja: {"vz": [(aktivni čas, plovec)], "akt": s, "t": zadnji čas, "premor": bool}
        self.temp = Popravek(0.0, 1.2, s.get("temp"))
        # tekoče stanje (se ne shranjuje)
        self.t_esp = None; self.v_esp_sur = 0.0; self.v_esp_prej = None
        self.sur_gorivo = None; self.sur_temp = None
        self.v = 0.0                      # hitrost, ki jo kaže števec
        self.ocena = False                # hitrost je ocena (ni signala)
        self.gps_t = None; self.gps_tocka = None; self.gps_v = 0.0; self.gps_sur_prej = None
        self.gps_zavrnjenih = 0; self.v_pred_izpadom = 0.0; self.v_izpad = False
        self.vzorci = deque(maxlen=300); self.vz_od_zadnje = 0
        self.dopolnjeno_km = 0.0
        self._t_shr = self.ura(); self._odo_shr = self.odo; self._umazano = False

    # ---------------- trajni zapis ----------------
    @staticmethod
    def _vsota(d):
        return hashlib.sha256(json.dumps(d, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def _beri(self, pot):
        try:
            with open(pot) as f:
                o = json.load(f)
            d = o["podatki"]
            return d if isinstance(d, dict) and o.get("vsota") == self._vsota(d) else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _nalozi(self):
        a, b = self._beri(self.f_glavna), self._beri(self.f_rezerva)
        if a and b:                        # obe veljavni: tista z več kilometri (novejša)
            return a if a.get("odo", 0) >= b.get("odo", 0) else b
        return a or b or {}

    def _pisi(self, pot, obj):
        tmp = pot + ".tmp"
        with open(tmp, "w") as f:
            json.dump(obj, f, separators=(",", ":"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, pot)

    def shrani(self):
        d = {"odo": round(self.odo, 3), "odo_vnesen": self.odo_vnesen, "trip": round(self.trip, 3),
             "k": round(self.k, 5), "k_umerjen": self.k_umerjen, "samo_gps": self.samo_gps,
             "gorivo": [list(p) for p in self.gorivo.tocke], "temp": [list(p) for p in self.temp.tocke],
             "rezervoar": self.rezervoar}
        obj = {"podatki": d, "vsota": self._vsota(d)}
        try:
            self._pisi(self.f_glavna, obj)
            self._pisi(self.f_rezerva, obj)
        except OSError as e:
            print("Stanja meritev ni bilo mogoče shraniti:", e, flush=True)
            return False
        self._t_shr, self._odo_shr, self._umazano = self.ura(), self.odo, False
        return True

    def _dnevnik(self, kaj, staro, novo):
        try:
            nov = not os.path.exists(self.f_dnevnik)
            with open(self.f_dnevnik, "a", newline="") as f:
                w = csv.writer(f)
                if nov:
                    w.writerow(["cas", "dogodek", "staro", "novo"])
                w.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.ura())), kaj, staro, novo])
                f.flush()
                os.fsync(f.fileno())
        except OSError as e:
            print("Dnevnika kilometrov ni bilo mogoče zapisati:", e, flush=True)

    def _po_potrebi_shrani(self, t):
        if (self.odo - self._odo_shr >= SHRANI_KM or
                ((self._umazano or self.odo != self._odo_shr) and t - self._t_shr >= SHRANI_S)):
            self.shrani()

    def _dodaj_pot(self, km):
        if km > 0:
            self.odo += km
            self.trip += km

    # ---------------- paketi z ESP32 ----------------
    def esp(self, obj, t=None):
        """Popravi paket ESP32 (hitrost, gorivo, temperatura) in mu doda kilometre."""
        t = self.ura() if t is None else t
        if isinstance(obj.get("speed"), (int, float)) and not isinstance(obj.get("speed"), bool):
            sur = min(max(0.0, float(obj["speed"])), 300.0)
            v = sur * self.k
            if self.t_esp is not None and 0 < t - self.t_esp <= 2.0:
                self._dodaj_pot(v * (t - self.t_esp) / 3600.0)
            self.v_esp_prej, self.v_esp_sur, self.t_esp = self.v_esp_sur, sur, t
            self.v, self.ocena = v, False
            obj["speed"] = round(min(v, 250.0), 1)
            obj["odo"] = round(self.odo, 2)
            obj["trip"] = round(min(self.trip, 99999.0), 2)
        if isinstance(obj.get("fuel"), (int, float)) and not isinstance(obj.get("fuel"), bool):
            self.sur_gorivo = float(obj["fuel"])
            self._toc_vzorec(t)
            obj["fuel"] = round(min(max(self.gorivo(self.sur_gorivo), 0.0), 1.0), 3)
        if isinstance(obj.get("temp"), (int, float)) and not isinstance(obj.get("temp"), bool):
            self.sur_temp = float(obj["temp"])
            obj["temp"] = round(min(max(self.temp(self.sur_temp), 0.0), 1.2), 3)
        self._po_potrebi_shrani(t)
        return obj

    # ---------------- umeritev goriva ob točenju ----------------
    def _toc_vzorec(self, t):
        """Med snemanjem vsako sekundo zabeleži plovec. Čas teče samo, ko ni premora."""
        T = self.toc
        if T is None:
            return
        dt = t - T["t"]
        T["t"] = t
        if T["premor"] or dt <= 0 or dt > 5.0:          # premor ali luknja v podatkih: čas se ne šteje
            return
        T["akt"] += dt
        if T["akt"] > TOC_MAX_S:
            self.toc = None
            self._dnevnik("umeritev ob točenju", "preklicano", "predolgo")
            return
        if not T["vz"] or T["akt"] - T["vz"][-1][0] >= 1.0:
            T["vz"].append((T["akt"], self.sur_gorivo))

    def _toc_dvig(self):
        vz = self.toc["vz"] if self.toc else []
        return (max(v for _, v in vz) - vz[0][1]) if vz else 0.0

    def _toc_krivulja(self, litri=None):
        """Iz posnetka izračuna točke (plovec, delež rezervoarja). Vrne (točke, sporočilo)."""
        T = self.toc
        vz = T["vz"]
        if T["akt"] < TOC_MIN_S or len(vz) < 20:
            return None, "prekratko"
        cas = [c for c, _ in vz]
        sur = [v for _, v in vz]
        gl = []                                          # mediana petih (pljuskanje), nato nikoli navzdol
        for i in range(len(sur)):
            okno = sorted(sur[max(0, i - 2):i + 3])
            gl.append(okno[len(okno) // 2])
        rep = sorted(sur[-max(5, len(sur) // 10):])      # vrh: mediana zadnje desetine (šum ga ne sme dvigniti)
        vrh = rep[len(rep) // 2]
        gl = [min(v, vrh) for v in gl]
        for i in range(1, len(gl)):
            gl[i] = max(gl[i], gl[i - 1])
        r0, r1 = gl[0], gl[-1]
        if r1 - r0 < TOC_MIN_DVIG:
            return None, "ni dviga"
        konec = cas[-1]
        # začetno stanje: iz litrov in prostornine, sicer velja, da se je začelo pri lučki rezerve
        if litri is not None and self.rezervoar:
            f0 = min(max(1.0 - litri / self.rezervoar, 0.0), 0.9)
        else:
            f0 = RES_DELEZ
        delez = lambda c: f0 + (1.0 - f0) * c / konec
        i_vrh = next(j for j, v in enumerate(gl) if v >= r1 - 1e-9)      # trenutek, ko plovec pride do vrha
        tocke = [(round(r0, 4), round(f0, 4))]
        for k in range(1, TOC_TOCK - 1):                 # točke enakomerno po času (= po litrih) do vrha plovca
            c = cas[i_vrh] * k / (TOC_TOCK - 1)
            i = next(j for j, x in enumerate(cas) if x >= c)
            if gl[i] - tocke[-1][0] > 0.01 and r1 - gl[i] > 0.01:
                tocke.append((round(gl[i], 4), round(delez(cas[i]), 4)))
        tocke.append((round(r1, 4), 1.0))                # plovec na vrhu = poln (zadnjih litrov ne zazna)
        return tocke, "ok"

    def _toc_ukaz(self, arg):
        if arg == "start":
            if self.sur_gorivo is None:
                return False, "ni meritve"
            t = self.ura()
            self.toc = {"vz": [(0.0, self.sur_gorivo)], "akt": 0.0, "t": t, "premor": False}
            return True, "ok"
        if self.toc is None:
            return False, "ni snemanja"
        if arg in ("pause", "resume"):
            self.toc["premor"], self.toc["t"] = arg == "pause", self.ura()
            return True, "ok"
        if arg == "cancel":
            self.toc = None
            return True, "ok"
        if isinstance(arg, dict) and set(arg) == {"stop"}:
            litri = arg["stop"]
            if litri is not None and not (isinstance(litri, (int, float)) and not isinstance(litri, bool) and 1 <= litri <= 300):
                return False, "vrednost"
            tocke, kaj = self._toc_krivulja(litri)
            if tocke is None:
                return False, kaj                         # snemanje ostane, da se lahko nadaljuje ali prekliče
            stare = len(self.gorivo.tocke)
            self.gorivo.tocke = tocke
            self._dnevnik("umeritev ob točenju", "%d točk, %d s%s" % (stare, int(self.toc["akt"]), "" if litri is None else ", %s l" % litri),
                          " ".join("%.2f>%.2f" % p for p in tocke))
            self.toc = None
            return self.shrani(), "ok"
        return False, "vrednost"

    def pletenica(self, t):
        return self.t_esp is not None and t - self.t_esp < ESP_SVEZ

    # ---------------- točke GPS ----------------
    def gps(self, g, t=None):
        """Veljavna točka GPS: {"lat","lon","spd"}. Umeri pletenico ali (brez nje) meri hitrost in pot."""
        t = self.ura() if t is None else t
        sur = float(g.get("spd", 0.0))
        tocka = (float(g["lat"]), float(g["lon"]))
        dt = None if self.gps_t is None else t - self.gps_t
        if self.pletenica(t):
            self._umeri(sur, dt)
            self.gps_t, self.gps_tocka, self.gps_sur_prej = t, tocka, sur
            self.gps_v, self.v_izpad = sur, False
            return
        if not self.samo_gps:
            self.gps_t, self.gps_tocka, self.gps_sur_prej = t, tocka, sur
            return
        # ---- način samo GPS ----
        if dt is not None and dt > GPS_IZPAD:                       # signal se je vrnil po izpadu
            d = razdalja_km(self.gps_tocka, tocka)
            if (dt <= VRZEL_MAX_S and self.v_pred_izpadom >= GPS_MRTVO
                    and d <= dt * VRZEL_MAX_KMH / 3600.0):
                self._dodaj_pot(d)
                self.dopolnjeno_km += d
            self.gps_v, self.gps_zavrnjenih = sur, 0                # glajenje začne znova
        elif dt is not None and dt > 0:
            if abs(sur - self.gps_sur_prej) / dt > GPS_SKOK and self.gps_zavrnjenih < 3:
                self.gps_zavrnjenih += 1                            # skok signala: točko zavrzi
                return
            self.gps_zavrnjenih = 0
            self.gps_v += (sur - self.gps_v) * dt / (GPS_TAU + dt)
            v = self.gps_v if self.gps_v >= GPS_MRTVO else 0.0
            self._dodaj_pot(v * dt / 3600.0)
        else:
            self.gps_v = sur
        self.gps_t, self.gps_tocka, self.gps_sur_prej = t, tocka, sur
        self.v = self.gps_v if self.gps_v >= GPS_MRTVO else 0.0
        self.v_pred_izpadom, self.v_izpad, self.ocena = self.v, False, False

    def _umeri(self, gps_v, dt):
        """Faktor hitrosti pletenice po GPS – samo pri enakomerni vožnji."""
        if (dt is None or not 0 < dt <= 2.0 or self.gps_sur_prej is None or self.v_esp_prej is None
                or gps_v < UM_MIN_GPS or self.v_esp_sur < UM_MIN_ESP
                or abs(gps_v - self.gps_sur_prej) > 1.5
                or abs(self.v_esp_sur - self.v_esp_prej) > 0.03 * self.v_esp_sur + 0.5):
            return
        r = gps_v / self.v_esp_sur
        if not 0.2 <= r <= 5.0:
            return
        self.vzorci.append(r)
        self.vz_od_zadnje += 1
        if len(self.vzorci) < UM_VZORCEV or self.vz_od_zadnje < 30:
            return
        self.vz_od_zadnje = 0
        s = sorted(self.vzorci)
        med, q1, q3 = s[len(s) // 2], s[len(s) // 4], s[3 * len(s) // 4]
        if (q3 - q1) / med > 0.04:                                   # preveč raztreseno – počakaj
            return
        staro = self.k
        self.k = med if not self.k_umerjen else self.k + (med - self.k) * 0.25
        if not self.k_umerjen or abs(self.k - staro) / staro > 0.002:
            self._umazano = True
        if not self.k_umerjen:
            self.k_umerjen = True
            self._dnevnik("umeritev hitrosti (faktor)", round(staro, 4), round(self.k, 4))
            self.shrani()

    # ---------------- redni klic (nekajkrat na sekundo) ----------------
    def tik(self, t=None):
        """V načinu samo GPS vrne paket za števec, sicer None. Skrbi tudi za zapis."""
        t = self.ura() if t is None else t
        self._po_potrebi_shrani(t)
        if self.pletenica(t):
            return None
        if self.t_esp is not None and not self.samo_gps:
            self.v = 0.0                                             # pletenica je utihnila
        if not self.samo_gps:
            return None
        brez = None if self.gps_t is None else t - self.gps_t
        if brez is None:
            self.v, self.ocena = 0.0, True                           # po zagonu še ni signala
        elif brez > GPS_IZPAD:
            self.v_izpad = True
            self.ocena = True
            self.v = self.v_pred_izpadom if brez <= OCENA_S else 0.0
        return {"speed": round(min(self.v, 250.0), 1), "odo": round(self.odo, 2),
                "trip": round(min(self.trip, 99999.0), 2), "spdEst": self.ocena}

    def vozi(self):
        return self.v > 2.0

    # ---------------- ukazi z daljinca ----------------
    def stanje(self):
        return {"odo": int(self.odo), "odoMi": v_mi(self.odo), "vnesen": self.odo_vnesen, "trip": round(self.trip, 1),
                "k": round(self.k, 4), "umerjen": self.k_umerjen, "samoGps": self.samo_gps,
                "gorivoT": len(self.gorivo.tocke), "tempT": len(self.temp.tocke), "rezervoar": self.rezervoar,
                "toc": None if self.toc is None else {"s": int(self.toc["akt"]), "premor": self.toc["premor"],
                                                      "dvig": round(self._toc_dvig(), 2)},
                "gorivo": None if self.sur_gorivo is None else round(self.gorivo(self.sur_gorivo), 2),
                "temp": None if self.sur_temp is None else round(40 + self.temp(self.sur_temp) * 100)}

    def ukaz(self, cmd, arg):
        """Vrne (uspeh, sporočilo). Ukazi so dovoljeni samo, ko vozilo stoji."""
        if self.vozi():
            return False, "vozi"
        cel = lambda v: isinstance(v, int) and not isinstance(v, bool)
        if cmd == "odoset":
            if self.odo_vnesen:
                return False, "zaklenjeno"
            if isinstance(arg, dict) and set(arg) == {"mi"} and cel(arg["mi"]) and 0 <= arg["mi"] <= 6000000:      # vpis v miljah
                staro, self.odo, self.odo_vnesen = round(self.odo, 1), v_km(arg["mi"]), True
                self._dnevnik("prvi vnos kilometrov (%d mi)" % arg["mi"], staro, round(self.odo, 1))
                return self.shrani(), "ok"
            if not cel(arg) or not 0 <= arg <= 9999999:
                return False, "vrednost"
            staro, self.odo, self.odo_vnesen = round(self.odo, 1), float(arg), True
            self._dnevnik("prvi vnos kilometrov", staro, arg)
            return self.shrani(), "ok"
        if cmd == "odofix":
            if isinstance(arg, dict) and set(arg) == {"zdaj", "novo", "enota"}:                                    # popravek v miljah
                if arg["enota"] != "mi" or not cel(arg["zdaj"]) or not cel(arg["novo"]) or not 0 <= arg["novo"] <= 6000000:
                    return False, "vrednost"
                if not self.odo_vnesen:
                    return False, "ni vnosa"
                if arg["zdaj"] != v_mi(self.odo):
                    return False, "potrditev"
                staro, self.odo = int(self.odo), v_km(arg["novo"])
                self._dnevnik("popravek kilometrov (%d mi)" % arg["novo"], staro, round(self.odo, 1))
                return self.shrani(), "ok"
            if (not isinstance(arg, dict) or set(arg) != {"zdaj", "novo"} or not cel(arg["zdaj"])
                    or not cel(arg["novo"]) or not 0 <= arg["novo"] <= 9999999):
                return False, "vrednost"
            if not self.odo_vnesen:
                return False, "ni vnosa"
            if arg["zdaj"] != int(self.odo):
                return False, "potrditev"
            staro, self.odo = int(self.odo), float(arg["novo"])
            self._dnevnik("popravek kilometrov", staro, arg["novo"])
            return self.shrani(), "ok"
        if cmd == "trip0":
            self.trip = 0.0
            return self.shrani(), "ok"
        if cmd == "gpsonly":
            if not isinstance(arg, bool):
                return False, "vrednost"
            self.samo_gps = arg
            self._dnevnik("način samo GPS", "", "vklop" if arg else "izklop")
            return self.shrani(), "ok"
        if cmd == "fuelcal":
            cilj = {"full": 1.0, "half": 0.5, "res": RES_DELEZ}.get(arg)
            if cilj is None:
                return False, "vrednost"
            if self.sur_gorivo is None:
                return False, "ni meritve"
            self.gorivo.dodaj(self.sur_gorivo, cilj)
            self._dnevnik("umeritev goriva", round(self.sur_gorivo, 3), cilj)
            return self.shrani(), "ok"
        if cmd == "tempcal":
            if not cel(arg) or not 40 <= arg <= 130:
                return False, "vrednost"
            if self.sur_temp is None:
                return False, "ni meritve"
            self.temp.dodaj(self.sur_temp, (arg - 40) / 100.0)
            self._dnevnik("umeritev temperature", round(self.sur_temp, 3), arg)
            return self.shrani(), "ok"
        if cmd == "tank":                              # prostornina rezervoarja v litrih (za umeritev z litri)
            if arg is None:
                self.rezervoar = None
            elif cel(arg) and 20 <= arg <= 300:
                self.rezervoar = float(arg)
            else:
                return False, "vrednost"
            return self.shrani(), "ok"
        if cmd == "fuelrec":
            return self._toc_ukaz(arg)
        if cmd == "calreset":
            if arg == "fuel":
                self.gorivo.tocke = []
            elif arg == "temp":
                self.temp.tocke = []
            elif arg == "speed":
                self.k, self.k_umerjen = 1.0, False
                self.vzorci.clear()
            else:
                return False, "vrednost"
            self._dnevnik("izbris umeritve", arg, "")
            return self.shrani(), "ok"
        return False, "ukaz"


UKAZI = ("odoset", "odofix", "trip0", "gpsonly", "fuelcal", "tempcal", "calreset", "tank", "fuelrec")
