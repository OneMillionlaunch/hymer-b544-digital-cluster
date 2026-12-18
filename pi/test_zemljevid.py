#!/usr/bin/env python3
"""Preizkus zemljevida: branje ploščic (MVT), zaloga na kartici, risanje v pogledu poševno naprej. Brez interneta."""
import math, os, struct, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zemljevid as Z

izidi = []
def preveri(ime, ok, info=""):
    izidi.append(bool(ok))
    print(("OK      " if ok else "NAPAKA  ") + ime + ("" if ok else "  – " + str(info)))

# ---- majhen zapisovalnik ploščic (samo za preizkus) ----
def vi(n):
    o = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        o.append(b | (0x80 if n else 0))
        if not n:
            return bytes(o)
zz = lambda n: (n << 1) ^ (n >> 63)
pol = lambda st, b: vi(st << 3 | 2) + vi(len(b)) + b
cel = lambda st, n: vi(st << 3) + vi(n)

def geom(deli, zapri):
    o, x0, y0 = [], 0, 0
    for d in deli:
        d = [(int(round(x)), int(round(y))) for x, y in d]
        o += [1 << 3 | 1, zz(d[0][0] - x0), zz(d[0][1] - y0)]
        o.append((len(d) - 1) << 3 | 2)
        x0, y0 = d[0]
        for x, y in d[1:]:
            o += [zz(x - x0), zz(y - y0)]
            x0, y0 = x, y
        if zapri:
            o.append(1 << 3 | 7)
    return b"".join(vi(v) for v in o)

def plast(ime, znacilnosti):
    """znacilnosti: [(vrsta, deli, {ključ: vrednost})]"""
    kljuci, vred, telo = [], [], b""
    for vrsta, deli, last in znacilnosti:
        oz = []
        for k, v in last.items():
            if k not in kljuci:
                kljuci.append(k)
            if v not in vred:
                vred.append(v)
            oz += [kljuci.index(k), vred.index(v)]
        telo += pol(2, pol(2, b"".join(vi(v) for v in oz)) + cel(3, vrsta) + pol(4, geom(deli, vrsta == 3)))
    b = cel(15, 2) + pol(1, ime.encode()) + telo
    for k in kljuci:
        b += pol(3, k.encode())
    for v in vred:
        b += pol(4, pol(1, v.encode()) if isinstance(v, str) else (vi(3 << 3 | 1) + struct.pack("<d", v)) if isinstance(v, float) else cel(4, v))
    return pol(3, b + cel(5, 4096))

# ---- prizor: vozilo sredi ploščice pri Kopru, gleda proti severu ----
TX, TY = 8816, 5855
u2 = lambda x, y: (math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / Z.N)))), x / Z.N * 360 - 180)
LEGA = u2(TX + .5, TY + .5)
MPE = Z.OBSEG * math.cos(math.radians(LEGA[0])) / Z.N
P = lambda x, y: (2048 + x / MPE * 4096, 2048 - y / MPE * 4096)          # metri (vzhod, sever) -> točke ploščice
kv = lambda x1, y1, x2, y2: [P(x1, y1), P(x2, y1), P(x2, y2), P(x1, y2)]
luknja = [P(-300, 300), P(-300, 380), P(-240, 380), P(-240, 300)]         # obratna smer = luknja
tile = (plast("water", [(3, [kv(-420, 150, -160, 560), luknja], {"class": "lake"})])
        + plast("landuse", [(3, [kv(140, 250, 380, 520)], {"class": "park"}), (3, [kv(-100, 600, 100, 700)], {"class": "residential"})])
        + plast("transportation", [(2, [[P(0, -300), P(0, 300), P(0, 800)]], {"class": "minor"}),
                                   (2, [[P(-600, 200), P(600, 200)]], {"class": "primary"}),
                                   (2, [[P(-50, 50), P(50, 50)]], {"class": "path"}),
                                   (3, [kv(10, 10, 20, 20)], {"class": "minor"})])
        + plast("building", [(3, [kv(25, 60, 55, 90)], {"render_height": 12}), (3, [kv(-70, 100, -30, 140)], {"render_height": 20.0}),
                             (3, [kv(30, 420, 70, 460)], {})])
        + plast("place", [(1, [[P(0, 0)]], {"name": "Koper"})]))

r = Z.razberi(tile, TX, TY)
preveri("Ploščica: ceste (pešpot in ploskev izpuščeni)", [(c[1], c[2], len(c[3])) for c in r["ceste"]] == [(1, 6.0, 3), (0, 11.0, 2)], r["ceste"])
preveri("Ploščica: voda z luknjo", len(r["voda"]) == 1 and len(r["voda"][0][2]) == 1 and len(r["voda"][0][1]) == 4, r["voda"])
preveri("Ploščica: zeleno samo park, ne naselje", len(r["zeleno"]) == 1)
preveri("Ploščica: stavbe z višino (privzeto 8 m)", [s[2] for s in r["stavbe"]] == [12.0, 20.0, 8.0], [s[2] for s in r["stavbe"]])
x, y = r["ceste"][0][3][1]
preveri("Ploščica: točke so v enotah ploščic", abs(x - (TX + .5 + 0)) < 1e-3 and abs(y - (TY + .5 - 300 / MPE)) < 1e-3, (x, y))
e = Z.v_enote(*LEGA)
preveri("Lega -> enote ploščic", abs(e[0] - TX - .5) < 1e-6 and abs(e[1] - TY - .5) < 1e-6, e)
def napaka(b):
    try:
        Z.razberi(b, 0, 0)
        return False
    except Exception:
        return True
preveri("Pokvarjena ploščica sproži napako", napaka(b"\x1a\x05abc") and napaka(tile[:len(tile) // 2]) and napaka(b"\xff" * 20))
preveri("Prazna ploščica je veljavna", Z.razberi(b"", 0, 0) == {"voda": [], "zeleno": [], "stavbe": [], "ceste": []})

# ---- zaloga na kartici in risanje ----
mapa = tempfile.mkdtemp()
z = Z.Zemljevid(mapa, splet=False)
os.makedirs(os.path.dirname(z._pot(TX, TY)))
import gzip
open(z._pot(TX, TY), "wb").write(gzip.compress(tile))
W, H = 640, 340
im, st = z.narisi(W, H, LEGA, 0.0)
preveri("Prva slika: ploščica se šele nalaga, slika je vseeno narisana", st == "nalagam" and im.size == (W, H), st)
t0 = time.time()
while (TX, TY) not in z.plo and time.time() - t0 < 5:
    time.sleep(.02)
time.sleep(.2)
crta = [(0.0, -100.0), (0.0, 200.0), (300.0, 200.0)]
t0 = time.time(); im, st = z.narisi(W, H, LEGA, 0.0, crta, 30); dt = time.time() - t0
preveri("Ploščica s kartice je naložena (stisnjena z gzip)", (TX, TY) in z.plo and st == "ok", st)
blizu = lambda a, b, d=26: all(abs(a[i] - b[i]) <= d for i in range(3))
pk = lambda x, y, zz_=0.0: im.getpixel(tuple(int(round(v)) for v in z.tocka(x, y, zz_)))
B = Z.BARVE
preveri("Vozilo je tam, kjer ga pričakuje stran", all(abs(a - b) < .6 for a, b in zip(z.tocka(0, 0), (W * .5, H * .76))), z.tocka(0, 0))
preveri("Pogled je poševen: 100 m naprej je na sliki bliže kot 100 m dalje", (z.tocka(0, 0)[1] - z.tocka(0, 100)[1]) > 1.6 * (z.tocka(0, 100)[1] - z.tocka(0, 200)[1]),
        (z.tocka(0, 0), z.tocka(0, 100), z.tocka(0, 200)))
preveri("Cesta se v daljavi oži", z.tocka(3, 20)[0] - z.tocka(-3, 20)[0] > 2 * (z.tocka(3, 300)[0] - z.tocka(-3, 300)[0]))
preveri("Pot je narisana čez cesto (oranžno), tudi po zavoju", blizu(pk(0, 80), B["pot_sred"], 60) or blizu(pk(0, 80), B["pot"], 40), pk(0, 80))
preveri("Pot po zavoju desno", blizu(pk(150, 200), B["pot"], 60) or blizu(pk(150, 200), B["pot_sred"], 60), pk(150, 200))
preveri("Stranska cesta naprej za zavojem", blizu(pk(0, 300), B["cesta"]), pk(0, 300))
preveri("Glavna cesta levo je rumena", blizu(pk(-130, 200), B["glavna"]), pk(-130, 200))
preveri("Voda in otok v njej", blizu(pk(-200, 260), B["voda"]) and blizu(pk(-270, 340), B["tla"]), (pk(-200, 260), pk(-270, 340)))
preveri("Park je zelen, naselje ne", blizu(pk(260, 300), B["zeleno"]) and blizu(pk(60, 650), B["tla"], 30), (pk(260, 300), pk(60, 650)))
preveri("Stavba v bližini ima streho na svoji višini in steno pod njo", blizu(pk(40, 75, 12), B["streha"]) and (blizu(pk(40, 60.5, 5), B["stena"]) or blizu(pk(40, 60.5, 5), B["stena2"])),
        (pk(40, 75, 12), pk(40, 60.5, 5)))
preveri("Tla ob cesti", blizu(pk(-20, 30), B["tla"]), pk(-20, 30))
preveri("Zgornji rob se zlije z ozadjem (megla)", blizu(im.getpixel((W // 2, 1)), B["tla"], 8), im.getpixel((W // 2, 1)))
im.save("/tmp/zemljevid_preizkus.png")
# obrnjen pogled: vozilo gleda proti vzhodu -> voda (zahodno) je za vozilom, park (vzhodno) spredaj
im, st = z.narisi(W, H, LEGA, 90.0)
preveri("Smer vožnje je gor: pri vožnji na vzhod je park spredaj levo", blizu(pk(-280, 350), B["zeleno"], 34) and blizu(pk(0, 60), B["tla"]), (pk(-280, 350), pk(0, 60)))
im, st = z.narisi(W, H, LEGA, 0.0, sv=.5)
preveri("Nočna svetlost zatemni tudi zemljevid", blizu(pk(-200, 260), tuple(v // 2 for v in B["voda"]), 8), pk(-200, 260))
casi = []
for i in range(6):
    t0 = time.time(); z.narisi(900, 480, (LEGA[0] + i * 1e-5, LEGA[1]), 3.0 * i, crta, 50); casi.append(time.time() - t0)
print("        risanje 900×480: %.0f ms (v tem okolju)" % (min(casi) * 1000))
preveri("Risanje je dovolj hitro za 5 slik na sekundo (tu pod 60 ms)", min(casi) < .06, casi)

# brez ploščic: isti pogled samo s potjo
z2 = Z.Zemljevid(tempfile.mkdtemp(), splet=False)
im, st = z2.narisi(W, H, LEGA, 0.0, crta)
time.sleep(.4); im, st = z2.narisi(W, H, LEGA, 0.0, crta)
z = z2
preveri("Brez ploščic: stanje »brez«, pot je vseeno narisana", st == "brez" and (blizu(pk(0, 80), B["pot_sred"], 60) or blizu(pk(0, 80), B["pot"], 40)), (st, pk(0, 80)))
im, st = z2.narisi(W, H, None, 0.0, crta)
preveri("Brez lege: samo pot", st == "brez" and im.size == (W, H))
preveri("Ploščice ob poti za prenos vnaprej", Z.ploscice_ob_poti([LEGA, LEGA, u2(TX + 1.5, TY + .5)]) == ((TX, TY), (TX + 1, TY)))
z2.vnaprej(((TX, TY),))
preveri("Brez povezave se vnaprej ne prenaša nič", not any(not k[2] for k in z2.v_vrsti))

# naslov ploščic: samo s prave strani
z3 = Z.Zemljevid(os.path.join(tempfile.mkdtemp(), "se_ne_obstaja", "zemljevid_cache"), splet=True)     # mape na začetku ni (tako je na Pi-ju)
z3._beri_splet = lambda url, casovna=8: b'{"tiles":["https://zlobna.stran/{z}/{x}/{y}.pbf"]}'
try:
    z3._naslov(1, 2); ok = False
except OSError:
    ok = True
preveri("Naslov ploščic z druge strani se zavrne", ok)
z3._beri_splet = lambda url, casovna=8: b'{"tiles":["https://tiles.openfreemap.org/planet/20261214_190122_pt/{z}/{x}/{y}.pbf"]}'
z3.predloga_t = 0
preveri("Naslov ploščice iz opisa vira", z3._naslov(8816, 5855) == "https://tiles.openfreemap.org/planet/20261214_190122_pt/14/8816/5855.pbf", z3.predloga)
prenosi = []
z3._beri_splet = lambda url, casovna=8: (prenosi.append(url), tile)[1]
im, st = z3.narisi(W, H, LEGA, 0.0)
t0 = time.time()
while (TX, TY) not in z3.plo and time.time() - t0 < 5:
    time.sleep(.02)
preveri("Ploščica se prenese, shrani na kartico in nariše", (TX, TY) in z3.plo and os.path.isfile(z3._pot(TX, TY)) and any(u.endswith("/14/8816/5855.pbf") for u in prenosi), prenosi[:3])

# Wi-Fi ob zagonu še ni povezan: prvi poskus pade, kasnejši uspe brez ponovnega zagona
z4 = Z.Zemljevid(tempfile.mkdtemp(), splet=True)
def ni_mreze(url, casovna=8):
    raise OSError("Temporary failure in name resolution")
z4._beri_splet = ni_mreze
z4.narisi(W, H, LEGA, 0.0); time.sleep(.5); im, st = z4.narisi(W, H, LEGA, 0.0)
prej = (st, z4.zadnja_napaka)
z4._beri_splet = lambda url, casovna=8: b'{"tiles":["https://tiles.openfreemap.org/planet/x/{z}/{x}/{y}.pbf"]}' if url == Z.VIR else tile
z4.predloga_t -= 9; z4.napaka = {k: 0 for k in z4.napaka}                # kot da je minilo 10 s
z4.narisi(W, H, LEGA, 0.0)
t0 = time.time()
while (TX, TY) not in z4.plo and time.time() - t0 < 5:
    time.sleep(.02)
time.sleep(.3); im, st = z4.narisi(W, H, LEGA, 0.0)
preveri("Brez mreže ob zagonu: najprej »brez«, po vzpostavitvi povezave se zemljevid naloži sam", prej[0] == "brez" and "ni naslova" in prej[1] and st == "ok", (prej, st, z4.zadnja_napaka))

print("\n%d od %d preverb uspešnih" % (sum(izidi), len(izidi)))
sys.exit(0 if all(izidi) else 1)
