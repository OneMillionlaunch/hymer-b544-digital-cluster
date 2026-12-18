#!/usr/bin/env python3
"""Zemljevid za stran NAVIGACIJA v aplikaciji števca (brez brskalnika).

* Podatki: vektorske ploščice OpenFreeMap (ista storitev kot v brskalniški različici), stopnja 14.
  Prenesejo se v ozadju in ostanejo na kartici (mapa zemljevid_cache), zato že prevožene kraje
  pokaže tudi brez povezave.
* Risanje: Pillow, pogled poševno naprej (kot v navigacijah), smer vožnje je gor. Ceste so trakovi
  s pravo širino v metrih, stavbe v bližini imajo stene in streho, v daljavi se slika zlije z ozadjem.
* Brez ploščic (ni povezave) nariše isti pogled samo s potjo.

Vse je v čistem Pythonu, ker na Pi-ju ni numpy-ja; račun na sliko je nekaj tisoč točk.
"""
import gzip
import json
import math
import os
import queue
import threading
import time
import urllib.request

from PIL import Image, ImageDraw

Z = 14
N = 1 << Z
OBSEG = 40075016.686
DALEC_NAJVEC = 1800.0     # m naprej, do koder rišemo pri najširšem pogledu (po tem se ravnajo ploščice)
STAVBE_3D = 330.0         # m: do tu imajo stavbe stene
STAVBE = 650.0            # m: do tu so stavbe narisane (plosko)
VIR = "https://tiles.openfreemap.org/planet"
DOVOLJEN = "https://tiles.openfreemap.org/"
NAJVEC_V_POMNILNIKU = 20
NAJVEC_NA_KARTICI = 4000  # ploščic (pribl. 200 MB); starejše se pobrišejo ob zagonu

# razred ceste -> (skupina: 0 glavna, 1 stranska; širina v metrih)
CESTE = {"motorway": (0, 15.0), "trunk": (0, 13.0), "primary": (0, 11.0), "secondary": (0, 9.5),
         "tertiary": (1, 8.0), "minor": (1, 6.0), "service": (1, 4.0)}
ZELENO = {"landcover": ("wood", "grass", "farmland"), "landuse": ("park", "cemetery", "pitch", "playground", "garden"), "park": None}
BARVE = {"tla": (14, 18, 24), "cesta": (86, 98, 122), "glavna": (195, 147, 34), "streha": (58, 67, 82), "stena": (40, 47, 58),
         "stena2": (27, 32, 40), "stavba": (38, 44, 54), "zeleno": (24, 66, 32), "zeleno2": (20, 48, 30), "voda": (11, 36, 66),
         "pot": (255, 138, 30), "pot_rob": (120, 66, 14), "pot_sred": (255, 214, 160)}


# ---------------------------------------------------------------- branje ploščic (Mapbox Vector Tile)
def _polja(b):
    """Polja sporočila protobuf: (številka, vrsta zapisa, vrednost)."""
    i, n = 0, len(b)
    while i < n:
        k = b[i]
        i += 1
        if k >= 0x80:
            k &= 0x7F
            s = 7
            while True:
                c = b[i]
                i += 1
                k |= (c & 0x7F) << s
                if c < 0x80:
                    break
                s += 7
        f, w = k >> 3, k & 7
        if w == 0:
            v = b[i]
            i += 1
            if v >= 0x80:
                v &= 0x7F
                s = 7
                while True:
                    c = b[i]
                    i += 1
                    v |= (c & 0x7F) << s
                    if c < 0x80:
                        break
                    s += 7
        elif w == 2:
            l = b[i]
            i += 1
            if l >= 0x80:
                l &= 0x7F
                s = 7
                while True:
                    c = b[i]
                    i += 1
                    l |= (c & 0x7F) << s
                    if c < 0x80:
                        break
                    s += 7
            v = b[i:i + l]
            if len(v) != l:
                raise ValueError("odrezano polje")
            i += l
        elif w == 5:
            v = b[i:i + 4]
            i += 4
        elif w == 1:
            v = b[i:i + 8]
            i += 8
        else:
            raise ValueError("neznana vrsta zapisa")
        yield f, w, v


def _pakirano(b):
    out, i, n = [], 0, len(b)
    while i < n:
        v = b[i]
        i += 1
        if v >= 0x80:
            v &= 0x7F
            s = 7
            while True:
                c = b[i]
                i += 1
                v |= (c & 0x7F) << s
                if c < 0x80:
                    break
                s += 7
        out.append(v)
    return out


def _vrednost(b):
    import struct
    for f, w, v in _polja(b):
        if f == 1:
            return v.decode("utf-8", "replace")
        if f == 2:
            return struct.unpack("<f", v)[0]
        if f == 3:
            return struct.unpack("<d", v)[0]
        if f in (4, 5):
            return v
        if f == 6:
            return (v >> 1) ^ -(v & 1)
        if f == 7:
            return bool(v)
    return None


def _geometrija(g, ext, tx, ty):
    """Ukazi MoveTo/LineTo/ClosePath -> seznam delov; točke so v enotah ploščic stopnje 14 (celi svet = 16384)."""
    deli, del_ = [], []
    x = y = 0
    i, n = 0, len(g)
    e = 1.0 / ext
    while i < n:
        c = g[i]
        i += 1
        cmd, cnt = c & 7, c >> 3
        if cmd == 1 or cmd == 2:
            if i + 2 * cnt > n:
                raise ValueError("odrezana geometrija")
            for _ in range(cnt):
                dx, dy = g[i], g[i + 1]
                i += 2
                x += (dx >> 1) ^ -(dx & 1)
                y += (dy >> 1) ^ -(dy & 1)
                if cmd == 1:
                    if len(del_) > 1:
                        deli.append(del_)
                    del_ = []
                del_.append((tx + x * e, ty + y * e))
        elif cmd != 7:
            raise ValueError("neznan ukaz geometrije")
    if len(del_) > 1:
        deli.append(del_)
    return deli


def _ploscina(r):
    s = 0.0
    x0, y0 = r[-1]
    for x, y in r:
        s += x0 * y - x * y0
        x0, y0 = x, y
    return s


def _okvir(deli):
    xs = [p[0] for d in deli for p in d]
    ys = [p[1] for d in deli for p in d]
    return (min(xs), min(ys), max(xs), max(ys))


def razberi(podatki, tx, ty):
    """Ploščica -> {"voda": [(okvir, obroč, luknje)], "zeleno": [(okvir, obroč, pokrovnost)], "stavbe": [(okvir, obroč, višina)],
    "ceste": [(okvir, skupina, širina, črta)]}."""
    out = {"voda": [], "zeleno": [], "stavbe": [], "ceste": []}
    for f, w, v in _polja(podatki):
        if f != 3 or w != 2:
            continue
        ime, ext, kljuci, vred, znac = "", 4096, [], [], []
        for f2, w2, v2 in _polja(v):
            if f2 == 1:
                ime = v2.decode("utf-8", "replace")
            elif f2 == 2:
                znac.append(v2)
            elif f2 == 3:
                kljuci.append(v2.decode("utf-8", "replace"))
            elif f2 == 4:
                vred.append(v2)
            elif f2 == 5 and w2 == 0 and v2 > 0:
                ext = v2
        if ime not in ("water", "transportation", "building") and ime not in ZELENO:
            continue
        zaloga = {}

        def vr(i):
            if i not in zaloga:
                zaloga[i] = _vrednost(vred[i]) if 0 <= i < len(vred) else None
            return zaloga[i]
        for fb in znac:
            oznake, vrsta, geom = (), 0, ()
            for f3, w3, v3 in _polja(fb):
                if f3 == 2 and w3 == 2:
                    oznake = _pakirano(v3)
                elif f3 == 3 and w3 == 0:
                    vrsta = v3
                elif f3 == 4 and w3 == 2:
                    geom = _pakirano(v3)
            last = {}
            for i in range(0, len(oznake) - 1, 2):
                k = kljuci[oznake[i]] if oznake[i] < len(kljuci) else ""
                if k in ("class", "render_height", "brunnel"):
                    last[k] = vr(oznake[i + 1])
            if ime == "transportation":
                if vrsta != 2 or last.get("class") not in CESTE:
                    continue
                sk, sir = CESTE[last["class"]]
                for crta in _geometrija(geom, ext, tx, ty):
                    out["ceste"].append((_okvir([crta]), sk, sir, crta))
                continue
            if vrsta != 3:
                continue
            if ime in ZELENO and ZELENO[ime] is not None and last.get("class") not in ZELENO[ime]:
                continue
            obroci = [r for r in _geometrija(geom, ext, tx, ty) if len(r) >= 3]
            if not obroci:
                continue
            predznak = _ploscina(obroci[0]) >= 0
            mnogokotniki = []
            for r in obroci:
                if (_ploscina(r) >= 0) == predznak or not mnogokotniki:
                    mnogokotniki.append((r, []))
                else:
                    mnogokotniki[-1][1].append(r)
            for r, luknje in mnogokotniki:
                o = _okvir([r])
                if ime == "water":
                    out["voda"].append((o, r, luknje))
                elif ime == "building":
                    vis = last.get("render_height")
                    vis = float(vis) if isinstance(vis, (int, float)) and not isinstance(vis, bool) and 1 <= vis <= 300 else 8.0
                    out["stavbe"].append((o, r, vis))
                else:
                    out["zeleno"].append((o, r, ime == "landcover"))   # pokrovnost (travniki, njive, gozd) je temnejša od parkov
    return out


def v_enote(lat, lon):
    """Zemljepisna lega -> enote ploščic stopnje 14 (x proti vzhodu, y proti jugu)."""
    lat = max(-85.0, min(85.0, lat))
    r = math.radians(lat)
    return (lon + 180.0) / 360.0 * N, (1.0 - math.log(math.tan(r) + 1.0 / math.cos(r)) / math.pi) / 2.0 * N


def ploscice_ob_poti(tocke, najvec=40):
    """Ploščice (x, y) vzdolž seznama točk (lat, lon) – za prenos vnaprej."""
    out, videne = [], set()
    for lat, lon in tocke:
        x, y = v_enote(lat, lon)
        k = (int(x), int(y))
        if k not in videne:
            videne.add(k)
            out.append(k)
            if len(out) >= najvec:
                break
    return tuple(out)


# ---------------------------------------------------------------- zaloga ploščic in risanje
class Zemljevid:
    def __init__(self, mapa, ua="hymer-stevec", splet=True):
        self.mapa, self.ua, self.splet = mapa, ua, splet
        self.plo, self.raba, self.napaka = {}, {}, {}
        self.vrsta, self.v_vrsti = queue.PriorityQueue(), set()
        self.predloga, self.predloga_t = None, 0.0
        self.verzija, self.nit, self.st = 0, None, 0
        self._bliznje = (None, None)
        self._megla = {}
        self.stanje, self.ms, self.zadnja_napaka = "", None, ""
        self.sirina = None                                  # trenutna širina pogleda v metrih (mehko prilagajanje hitrosti)
        self.z = threading.Lock()

    # ----- datoteke -----
    def _pot(self, x, y):
        return os.path.join(self.mapa, str(Z), str(x), "%d.pbf" % y)

    def _pocisti(self):
        try:
            vse = []
            for koren, _, dat in os.walk(os.path.join(self.mapa, str(Z))):
                for d in dat:
                    p = os.path.join(koren, d)
                    vse.append((os.path.getmtime(p), p))
            vse.sort()
            for _, p in vse[:max(0, len(vse) - NAJVEC_NA_KARTICI)]:
                os.remove(p)
        except OSError:
            pass

    def _beri_splet(self, url, casovna=8):
        r = urllib.request.Request(url, headers={"User-Agent": self.ua, "Accept-Encoding": "gzip"})
        with urllib.request.urlopen(r, timeout=casovna) as o:
            if o.status == 204:
                return b""
            b = o.read(8 << 20)
        return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b

    def _naslov(self, x, y):
        """Naslov ploščice. Predloga pride iz opisa vira (TileJSON) in se hrani tudi na kartici."""
        t = time.time()
        dat = os.path.join(self.mapa, "vir.json")
        if self.predloga is None or t - self.predloga_t > 86400:
            p = None
            try:
                j = json.loads(self._beri_splet(VIR).decode("utf-8"))
                p = j["tiles"][0]
                if not (isinstance(p, str) and p.startswith(DOVOLJEN) and "{z}" in p and "{x}" in p and "{y}" in p):
                    p = None
                    self.vir_napaka = "nepričakovan opis vira"
                else:
                    try:                                            # kopija na kartici je samo rezerva – če zapis ne uspe, ni napaka
                        os.makedirs(self.mapa, exist_ok=True)
                        with open(dat, "w") as f:
                            json.dump({"tiles": [p]}, f)
                    except OSError:
                        pass
            except Exception as e:
                p = None
                self.vir_napaka = "%s: %s" % (type(e).__name__, str(e)[:90])
            if p is None and self.predloga is None:
                try:
                    with open(dat) as f:
                        p = json.load(f)["tiles"][0]
                    if not (isinstance(p, str) and p.startswith(DOVOLJEN)):
                        p = None
                except Exception:
                    p = None
            if p:
                self.predloga = p
            self.predloga_t = t if p else t - 86400 + 8             # po neuspehu (npr. Wi-Fi ob zagonu še ni povezan) nov poskus čez 8 s
        if not self.predloga:
            raise OSError("ni naslova ploščic (%s)" % getattr(self, "vir_napaka", "?"))
        return self.predloga.replace("{z}", str(Z)).replace("{x}", str(x)).replace("{y}", str(y))

    def _prenesi(self, x, y, pot):
        try:
            b = self._beri_splet(self._naslov(x, y))
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                self.predloga_t = 0.0                               # predloga je morda zastarela (nova izdaja podatkov)
            raise
        os.makedirs(os.path.dirname(pot), exist_ok=True)
        with open(pot + ".del", "wb") as f:
            f.write(gzip.compress(b, 6) if b else b)                # na kartici stisnjeno (pribl. pol manj prostora)
        os.replace(pot + ".del", pot)

    def _delaj(self):
        self._pocisti()
        while True:
            _, _, (x, y, razberi_) = self.vrsta.get()
            k = (x, y)
            try:
                pot = self._pot(x, y)
                if not os.path.isfile(pot):
                    if not self.splet:
                        raise OSError("ni ploščice")
                    self._prenesi(x, y, pot)
                if razberi_ and k not in self.plo:
                    with open(pot, "rb") as f:
                        b = f.read()
                    try:
                        if b[:2] == b"\x1f\x8b":
                            b = gzip.decompress(b)
                        p = razberi(b, x, y)
                    except Exception:
                        os.remove(pot)                              # pokvarjena datoteka: naslednjič se prenese znova
                        raise
                    with self.z:
                        self.plo[k] = p
                        self.raba[k] = time.time()
                        if len(self.plo) > NAJVEC_V_POMNILNIKU:
                            for s in sorted(self.plo, key=lambda q: self.raba.get(q, 0))[:len(self.plo) - NAJVEC_V_POMNILNIKU]:
                                del self.plo[s]
                        self.verzija += 1
                self.napaka.pop(k, None)
            except Exception as e:
                self.napaka[k] = time.time() + (10 if self.splet and self.predloga else 5)
                self.zadnja_napaka = "%s: %s" % (type(e).__name__, str(e)[:140])
            finally:
                self.v_vrsti.discard((x, y, razberi_))

    def _zahtevaj(self, x, y, razberi_, prednost):
        k = (x, y, razberi_)
        if not (0 <= x < N and 0 <= y < N) or k in self.v_vrsti or self.napaka.get((x, y), 0) > time.time():
            return
        if not razberi_ and os.path.isfile(self._pot(x, y)):
            return
        self.v_vrsti.add(k)
        self.st += 1
        self.vrsta.put((prednost, self.st, k))
        if self.nit is None:
            self.nit = threading.Thread(target=self._delaj, daemon=True, name="zemljevid")
            self.nit.start()

    def vnaprej(self, ploscice):
        """Ploščice ob poti se samo prenesejo na kartico (da zemljevid dela tudi tam, kjer ni signala)."""
        if self.splet and ploscice and ploscice != getattr(self, "_vnaprej", None):
            self._vnaprej = ploscice
            for i, (x, y) in enumerate(ploscice):
                self._zahtevaj(x, y, False, 1000 + i)

    # ----- risanje -----
    def _megla_maska(self, W, H):
        if (W, H) not in self._megla:
            v = max(2, int(H * .30))
            m = Image.new("L", (1, H), 0)
            for y in range(v):
                m.putpixel((0, y), int(255 * (1 - y / v) ** 1.2))
            self._megla = {(W, H): m.resize((W, H))}
        return self._megla[(W, H)]

    def _zberi(self, xg, yg, mpe):
        """Vse, kar je dovolj blizu vozila. Izračuna se znova po 120 m ali ko pride nova ploščica."""
        kl, staro = self._bliznje
        if kl and kl[0] == self.verzija and abs(kl[1] - xg) * mpe < 120 and abs(kl[2] - yg) * mpe < 120:
            return staro
        r = (DALEC_NAJVEC + 320.0) / mpe
        x1, y1, x2, y2 = xg - r, yg - r, xg + r, yg + r
        out = {"voda": [], "zeleno": [], "stavbe": [], "ceste": []}
        with self.z:
            plo = [p for (tx, ty), p in self.plo.items() if tx + 1 >= x1 and tx <= x2 and ty + 1 >= y1 and ty <= y2]
        for p in plo:
            for vrsta, sez in p.items():
                cilj = out[vrsta]
                for z in sez:
                    o = z[0]
                    if o[2] >= x1 and o[0] <= x2 and o[3] >= y1 and o[1] <= y2:
                        cilj.append(((o[0] + o[2]) * .5, (o[1] + o[3]) * .5, math.hypot(o[2] - o[0], o[3] - o[1]) * .5 * mpe) + z[1:])
        self._bliznje = ((self.verzija, xg, yg), out)
        return out

    def tocka(self, x, y, z=0.0):
        """Kje na zadnji narisani sliki je točka x m desno, y m naprej, z m visoko (za preizkuse in napise)."""
        vx, vy, f, D, cf, sf, Hc, ss = self._kam
        k = f / ((y + D) * cf + (Hc - z) * sf)
        return (vx + x * k) / ss, (vy - ((y + D) * sf - (Hc - z) * cf) * k) / ss

    def narisi(self, w, h, lega, hdg, crta=None, hitrost=0.0, vozilo=None, sv=1.0, ss=2):
        """Slika zemljevida w×h. lega (lat, lon), hdg v stopinjah, crta = pot v metrih glede na vozilo (x desno, y naprej).
        vozilo = (x, y) vozila na sliki. Vrne (slika, stanje): "ok" | "nalagam" | "brez"."""
        t0 = time.time()
        W, H = w * ss, h * ss
        B = lambda c: (int(c[0] * sv), int(c[1] * sv), int(c[2] * sv))
        tla = B(BARVE["tla"])
        im = Image.new("RGB", (W, H), tla)
        d = ImageDraw.Draw(im)
        vx, vy = (vozilo[0] * ss, vozilo[1] * ss) if vozilo else (W * .5, H * .76)
        cilj = 260.0 if hitrost < 35 else 330.0 if hitrost < 70 else 420.0     # metrov čez sliko pri vozilu
        self.sirina = cilj if self.sirina is None else self.sirina + (cilj - self.sirina) * .12
        DALEC, BLIZU = self.sirina * 4.3, -self.sirina * .3
        # kamera: nad in za vozilom, gleda poševno naprej v točko vozila; obzorje je tik nad zgornjim robom slike
        fi = math.radians(33.0)
        sf, cf = math.sin(fi), math.cos(fi)
        f = (vy + H * .05) / math.tan(fi)
        Hc = f * sf * self.sirina / W
        D = Hc / math.tan(fi)
        Hs = Hc * sf
        Hcc = Hc * cf
        bok = W * .55 / f                                   # polovica vidne širine na enoto globine (z rezervo)
        self._kam = (vx, vy, f, D, cf, sf, Hc, ss)
        polygon, line, ellipse = d.polygon, d.line, d.ellipse
        stanje = "brez"
        zb = None
        if lega is not None:
            xg, yg = v_enote(lega[0], lega[1])
            mpe = OBSEG * math.cos(math.radians(lega[0])) / N
            r = (DALEC + 150.0) / mpe                       # ploščice samo za to, kar se zdaj vidi
            manjka = 0
            for tx in range(int(math.floor(xg - r)), int(math.floor(xg + r)) + 1):
                for ty in range(int(math.floor(yg - r)), int(math.floor(yg + r)) + 1):
                    if (tx, ty) in self.plo:
                        self.raba[(tx, ty)] = time.time()
                    else:
                        manjka += 1
                        self._zahtevaj(tx, ty, True, int(abs(tx + .5 - xg) + abs(ty + .5 - yg)))
            zb = self._zberi(xg, yg, mpe)
            ima = any(zb[k] for k in zb)
            caka = any(k[2] for k in tuple(self.v_vrsti))
            stanje = "nalagam" if caka else "ok" if ima else "brez"
            hr = math.radians(hdg or 0.0)
            ch, sh = math.cos(hr), math.sin(hr)
            a1, a2 = mpe * ch, mpe * sh

            def tla_xy(X, Y):                                  # enote ploščic -> metri glede na vozilo (smer vožnje gor)
                e, n = X - xg, yg - Y
                return e * a1 - n * a2, e * a2 + n * a1

            def vidno(z):                                      # hitra presoja po središču in polmeru
                x, y = tla_xy(z[0], z[1])
                rr = z[2]
                return BLIZU - rr < y < DALEC + rr and abs(x) < ((y + D + rr) * cf + Hs) * bok + rr

            def obroc(tocke):                                  # mnogokotnik: v metre, odrez za kamero, na sliko
                g = [tla_xy(X, Y) for X, Y in tocke]
                if min(p[1] for p in g) < BLIZU:
                    o, (x0, y0) = [], g[-1]
                    for x, y in g:
                        if (y >= BLIZU) != (y0 >= BLIZU):
                            t = (BLIZU - y0) / (y - y0)
                            o.append((x0 + (x - x0) * t, BLIZU))
                        if y >= BLIZU:
                            o.append((x, y))
                        x0, y0 = x, y
                    g = o
                if len(g) < 3:
                    return None
                o = []
                for x, y in g:
                    k = f / ((y + D) * cf + Hs)
                    o.append((vx + x * k, vy - ((y + D) * sf - Hcc) * k))
                return o

            zel, zel2 = B(BARVE["zeleno"]), B(BARVE["zeleno2"])
            for z in zb["zeleno"]:
                if vidno(z):
                    o = obroc(z[3])
                    if o:
                        polygon(o, fill=zel2 if z[4] else zel)
            for z in zb["voda"]:
                if vidno(z):
                    o = obroc(z[3])
                    if o:
                        polygon(o, fill=B(BARVE["voda"]))
                        for l in z[4]:
                            o = obroc(l)
                            if o:
                                polygon(o, fill=tla)
        else:
            def tla_xy(X, Y):
                return X, Y

        def trak(g, pol, barva, kroglice=True, najmanj=.4):
            """Črta v metrih (že glede na vozilo) kot trak s pravo širino na tleh."""
            x0, y0 = g[0]
            for x1, y1 in g[1:]:
                xa, ya, xb, yb = x0, y0, x1, y1
                x0, y0 = x1, y1
                if (ya < BLIZU and yb < BLIZU) or (ya > DALEC and yb > DALEC):
                    continue
                if ya < BLIZU:
                    t = (BLIZU - ya) / (yb - ya)
                    xa, ya = xa + (xb - xa) * t, BLIZU
                elif yb < BLIZU:
                    t = (BLIZU - yb) / (ya - yb)
                    xb, yb = xb + (xa - xb) * t, BLIZU
                dx, dy = xb - xa, yb - ya
                L = math.sqrt(dx * dx + dy * dy)
                if L < .05:
                    continue
                ka = f / ((ya + D) * cf + Hs)
                kb = f / ((yb + D) * cf + Hs)
                wp = pol * (ka + kb)
                if wp < 3.0:
                    line((vx + xa * ka, vy - ((ya + D) * sf - Hcc) * ka, vx + xb * kb, vy - ((yb + D) * sf - Hcc) * kb),
                         fill=barva, width=2 if wp >= 1.5 else 1)
                    continue
                nx, ny = -dy / L * pol, dx / L * pol
                o = []
                for x, y in ((xa + nx, ya + ny), (xb + nx, yb + ny), (xb - nx, yb - ny), (xa - nx, ya - ny)):
                    y = y if y > BLIZU - 12 else BLIZU - 12
                    k = f / ((y + D) * cf + Hs)
                    o.append((vx + x * k, vy - ((y + D) * sf - Hcc) * k))
                polygon(o, fill=barva)
                if abs(dx) > abs(dy):                              # prečna cesta je v globino stisnjena: da ne izgine, dobi najmanjšo debelino
                    line((vx + xa * ka, vy - ((ya + D) * sf - Hcc) * ka, vx + xb * kb, vy - ((yb + D) * sf - Hcc) * kb),
                         fill=barva, width=max(1, int(wp * najmanj)))
                if kroglice and wp >= 5.0:
                    rx = pol * kb
                    ry = rx * max(.25, Hc / math.hypot(yb + D, Hc))        # krog na tleh je v globino stisnjen
                    px, py = vx + xb * kb, vy - ((yb + D) * sf - Hcc) * kb
                    ellipse((px - rx, py - ry, px + rx, py + ry), fill=barva)

        if zb:
            for skupina, barva in ((1, B(BARVE["cesta"])), (0, B(BARVE["glavna"]))):
                for z in zb["ceste"]:
                    if z[3] == skupina and vidno(z):
                        trak([tla_xy(X, Y) for X, Y in z[5]], z[4] * .5, barva)
        if crta and len(crta) >= 2:
            pol = self.sirina * .011
            trak(crta, pol * 1.45, B(BARVE["pot_rob"]))
            trak(crta, pol, B(BARVE["pot"]))
            trak(crta, pol * .22, B(BARVE["pot_sred"]), kroglice=False, najmanj=.3)
        if zb:
            blizu = []
            for z in zb["stavbe"]:
                x, y = tla_xy(z[0], z[1])
                rr = z[2]
                if not (BLIZU + rr < y < STAVBE and abs(x) < ((y + D) * cf + Hs) * bok + rr):
                    continue
                g = [tla_xy(X, Y) for X, Y in z[3]]
                if min(p[1] for p in g) <= BLIZU:
                    continue
                if y > STAVBE_3D:
                    o = []
                    for x1, y1 in g:
                        k = f / ((y1 + D) * cf + Hs)
                        o.append((vx + x1 * k, vy - ((y1 + D) * sf - Hcc) * k))
                    polygon(o, fill=B(BARVE["stavba"]))
                else:
                    blizu.append((y, g, z[4]))
            blizu.sort(key=lambda s: -s[0])
            streha, st1, st2 = B(BARVE["streha"]), B(BARVE["stena"]), B(BARVE["stena2"])
            for _, g, vis in blizu[-260:]:
                spodaj, zgoraj = [], []
                Hv = (Hc - vis)
                for x, y in g:
                    k = f / ((y + D) * cf + Hs)
                    spodaj.append((vx + x * k, vy - ((y + D) * sf - Hcc) * k))
                    k = f / ((y + D) * cf + Hv * sf)
                    zgoraj.append((vx + x * k, vy - ((y + D) * sf - Hv * cf) * k))
                n = len(g)
                stene = []
                for i in range(n):
                    j = (i + 1) % n
                    dx, dy = g[j][0] - g[i][0], g[j][1] - g[i][1]
                    L = math.sqrt(dx * dx + dy * dy)
                    if L > .3:
                        stene.append((-(g[i][1] + g[j][1]), i, j, abs(dx) / L))
                stene.sort()
                for _, i, j, celno in stene:
                    polygon((spodaj[i], spodaj[j], zgoraj[j], zgoraj[i]), fill=st1 if celno > .5 else st2)
                polygon(zgoraj, fill=streha)
        im.paste(Image.new("RGB", (W, H), tla), (0, 0), self._megla_maska(W, H))
        im = im.reduce(ss) if ss > 1 else im
        self.stanje, ms = stanje, (time.time() - t0) * 1000.0
        self.ms = ms if self.ms is None else self.ms + (ms - self.ms) * .1
        return im, stanje
