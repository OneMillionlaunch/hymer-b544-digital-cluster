#!/usr/bin/env python3
"""Preizkus modula merilnik.py s simulirano vožnjo.  Zagon:  python3 pi/test_merilnik.py"""
import json, math, os, random, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merilnik as M

izidi = []
def preveri(ime, ok, info=""):
    izidi.append(ok)
    print(("OK      " if ok else "NAPAKA  ") + ime + (("  – " + str(info)) if info else ""))

class Ura:
    def __init__(self): self.t = 1_800_000_000.0
    def __call__(self): return self.t

def nov(mapa=None):
    u = Ura()
    return M.Merilnik(mapa or tempfile.mkdtemp(), ura=u), u

def premik(tocka, km, smer=90.0):
    """Nova točka km naprej v smeri (stopinje)."""
    lat, lon = tocka
    d = km / 6371.0088
    b = math.radians(smer); p1 = math.radians(lat); l1 = math.radians(lon)
    p2 = math.asin(math.sin(p1) * math.cos(d) + math.cos(p1) * math.sin(d) * math.cos(b))
    l2 = l1 + math.atan2(math.sin(b) * math.sin(d) * math.cos(p1), math.cos(d) - math.sin(p1) * math.sin(p2))
    return (math.degrees(p2), math.degrees(l2))

rnd = random.Random(7)

# 1. umeritev hitrosti pletenice po GPS: prava stalnica je 12 % drugačna od tiste v ESP32
m, u = nov()
m.ukaz("odoset", 150000)
prava, tocka, prev_km = 80.0, (45.55, 13.73), 0.0
for i in range(10 * 300):                       # 5 minut, ESP32 10x na sekundo, GPS 1x
    u.t += 0.1
    m.esp({"speed": round(prava / 1.12 + rnd.uniform(-0.3, 0.3), 1)}, u.t)
    if i % 10 == 9:
        tocka = premik(tocka, prava / 3600)
        m.gps({"lat": tocka[0], "lon": tocka[1], "spd": prava + rnd.uniform(-0.4, 0.4)}, u.t)
preveri("Faktor hitrosti se umeri po GPS", m.k_umerjen and abs(m.k - 1.12) < 0.01, "k=%.4f" % m.k)
p = m.esp({"speed": prava / 1.12}, u.t + 0.1); u.t += 0.1
preveri("Števec kaže pravo hitrost", abs(p["speed"] - 80) < 1.0, p["speed"])

# 2. kilometri s pletenice: 10 km pri 60 km/h
m, u = nov(); m.k, m.k_umerjen = 1.0, True
m.ukaz("odoset", 200000)
for i in range(6000):
    u.t += 0.1; p = m.esp({"speed": 60.0}, u.t)
preveri("10 minut pri 60 km/h = 10 km", abs(m.odo - 200010) < 0.05 and abs(p["odo"] - 200010) < 0.05, "%.3f" % m.odo)
preveri("Dnevni števec šteje enako", abs(m.trip - 10) < 0.05, "%.3f" % m.trip)

# 3. trajni zapis: po ponovnem zagonu so kilometri isti; pokvarjena glavna datoteka -> rezerva
mapa = m.mapa; m.shrani()
m2 = M.Merilnik(mapa, ura=u)
preveri("Kilometri preživijo ponovni zagon", abs(m2.odo - m.odo) < 0.001 and m2.odo_vnesen, m2.odo)
open(os.path.join(mapa, "meritve_stanje.json"), "w").write('{"podatki":{"odo":5,"odo_vnesen":true},"vsota":"x"}')
m3 = M.Merilnik(mapa, ura=u)
preveri("Pokvarjena glavna datoteka: velja rezerva", abs(m3.odo - m.odo) < 0.001, m3.odo)
open(os.path.join(mapa, "meritve_stanje.json"), "w").write("smeti")
open(os.path.join(mapa, "meritve_stanje.rezerva.json"), "w").write("")
m4 = M.Merilnik(mapa, ura=u)
preveri("Obe datoteki pokvarjeni: začne z 0 in zahteva vnos", m4.odo == 0 and not m4.odo_vnesen)

# 4. prvi vnos, zaklep, popravek, dnevnik
m, u = nov()
preveri("Prvi vnos kilometrov uspe", m.ukaz("odoset", 187432) == (True, "ok") and m.odo == 187432)
preveri("Drugi vnos je zaklenjen", m.ukaz("odoset", 1000) == (False, "zaklenjeno") and m.odo == 187432)
preveri("Popravek brez pravega trenutnega stanja je zavrnjen", m.ukaz("odofix", {"zdaj": 1, "novo": 5}) == (False, "potrditev"))
preveri("Popravek s prepisanim trenutnim stanjem uspe", m.ukaz("odofix", {"zdaj": 187432, "novo": 187500})[0] and m.odo == 187500)
preveri("Neveljavne vrednosti so zavrnjene", not m.ukaz("odofix", {"zdaj": 187500, "novo": -3})[0] and not m.ukaz("odofix", {"zdaj": 187500, "novo": True})[0]
        and not nov()[0].ukaz("odoset", 1.5)[0] and not nov()[0].ukaz("odoset", 10**8)[0])
vrstice = open(os.path.join(m.mapa, "kilometri_dnevnik.csv")).read().strip().split("\n")
preveri("Dnevnik ima oba vnosa", len(vrstice) == 3 and "prvi vnos" in vrstice[1] and "popravek" in vrstice[2] and "187432" in vrstice[2], vrstice[1:])
m.esp({"speed": 50.0}, u.t); u.t += 0.1; m.esp({"speed": 50.0}, u.t)
preveri("Med vožnjo so ukazi zavrnjeni", m.ukaz("trip0", None) == (False, "vozi"))

# 5. samo GPS: 20 km pri 90 km/h, potem mirovanje s plešočim signalom
preveri("Milje: vsak vpis se pokaže enako, tudi po zaokrožitvi na 0,01 km", all(M.v_mi(round(M.v_km(v), 2)) == v for v in range(0, 1000000, 97)))
m = nov()[0]; preveri("Milje: prvi vnos in stanje", m.ukaz("odoset", {"mi": 116465}) == (True, "ok") and m.stanje()["odoMi"] == 116465 and abs(m.odo - 187432) < 2)
preveri("Milje: popravek s potrditvijo", m.ukaz("odofix", {"zdaj": 1, "novo": 5, "enota": "mi"}) == (False, "potrditev") and m.ukaz("odofix", {"zdaj": 116465, "novo": 116470, "enota": "mi"})[0] and m.stanje()["odoMi"] == 116470)
preveri("Milje: napačni vnosi so zavrnjeni", not nov()[0].ukaz("odoset", {"mi": 1.5})[0] and not nov()[0].ukaz("odoset", {"mi": True})[0] and not nov()[0].ukaz("odoset", {"km": 5})[0])
m, u = nov(); m.ukaz("odoset", 100000); m.ukaz("gpsonly", True)
tocka = (45.55, 13.73)
for i in range(800):
    u.t += 1; tocka = premik(tocka, 90 / 3600)
    m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 90 + rnd.uniform(-1, 1)}, u.t); p = m.tik(u.t)
preveri("Samo GPS: 800 s pri 90 km/h = 20 km", abs(m.odo - 100020) < 0.15, "%.3f" % m.odo)
preveri("Samo GPS: hitrost je zglajena in ni ocena", abs(p["speed"] - 90) < 1.5 and p["spdEst"] is False, p)
for i in range(6): u.t += 1; m.gps({"lat": tocka[0], "lon": tocka[1], "spd": max(0, 90 - 15 * (i + 1))}, u.t)
o0 = m.odo
for i in range(3600):                               # 1 ura stoji, signal pleše do 2,5 km/h in 3 m
    u.t += 1; t2 = premik(tocka, rnd.uniform(0, 0.003), rnd.uniform(0, 360))
    m.gps({"lat": t2[0], "lon": t2[1], "spd": rnd.uniform(0, 2.5)}, u.t); p = m.tik(u.t)
preveri("Mirovanje: stoječ avtodom ne nabira kilometrov", m.odo - o0 < 0.02 and p["speed"] == 0, "%.4f km" % (m.odo - o0))

# 6. skok signala se zavrže
m, u = nov(); m.ukaz("gpsonly", True); tocka = (45.55, 13.73)
for i in range(30):
    u.t += 1; tocka = premik(tocka, 50 / 3600)
    m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 50.0}, u.t)
u.t += 1; m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 190.0}, u.t); p = m.tik(u.t)
preveri("Skok signala (50 -> 190 km/h v 1 s) se ne pokaže", abs(p["speed"] - 50) < 1, p["speed"])
for i in range(8): u.t += 1; m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 120.0}, u.t)
p = m.tik(u.t)
preveri("Resnična sprememba se po nekaj sekundah sprejme", p["speed"] > 100, p["speed"])

# 7. predor: 3 km brez signala pri 80 km/h
m, u = nov(); m.ukaz("odoset", 50000); m.ukaz("gpsonly", True); tocka = (46.44, 14.0)
for i in range(120):
    u.t += 1; tocka = premik(tocka, 80 / 3600, 0)
    m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 80.0}, u.t); m.tik(u.t)
pred = m.odo
u.t += 10; p10 = m.tik(u.t)
preveri("Predor: po 10 s kaže zadnjo hitrost kot oceno", abs(p10["speed"] - 80) < 1.5 and p10["spdEst"] is True, p10)
u.t += 60; p70 = m.tik(u.t)
preveri("Predor: po 60 s hitrost ni več prikazana (0, ocena)", p70["speed"] == 0 and p70["spdEst"] is True, p70)
preveri("Predor: med izpadom se kilometri ne ugibajo", m.odo == pred)
u.t += 65; tocka = premik(tocka, 3.0, 0)          # skupaj 135 s = 3 km
m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 80.0}, u.t); p = m.tik(u.t)
preveri("Predor: ob izhodu se prišteje manjkajoča pot", abs(m.odo - pred - 3.0) < 0.02, "%.3f km" % (m.odo - pred))
preveri("Predor: po izhodu hitrost spet meri", abs(p["speed"] - 80) < 1.5 and p["spdEst"] is False, p)

# 8. vrzeli, ki se NE dopolnijo: trajekt / vleka (prehitro ali predolgo) in izpad med mirovanjem
m, u = nov(); m.ukaz("gpsonly", True); tocka = (45.0, 13.0)
for i in range(20):
    u.t += 1; tocka = premik(tocka, 60 / 3600)
    m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 60.0}, u.t)
o0 = m.odo; u.t += 60; tocka = premik(tocka, 20.0)
m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 60.0}, u.t)
preveri("Nemogoča vrzel (20 km v 60 s) se ne prišteje", m.odo - o0 < 0.01, "%.3f" % (m.odo - o0))
o0 = m.odo; u.t += 3600; tocka = premik(tocka, 30.0)
m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 60.0}, u.t)
preveri("Predolga vrzel (1 ura) se ne prišteje", m.odo - o0 < 0.01)
m, u = nov(); m.ukaz("gpsonly", True); tocka = (45.0, 13.0)
for i in range(20): u.t += 1; m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 0.4}, u.t); m.tik(u.t)
o0 = m.odo; u.t += 300; tocka = premik(tocka, 0.5)
m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 0.0}, u.t)
preveri("Izpad med mirovanjem (garaža) se ne prišteje", m.odo - o0 < 0.001)

# 9. pletenica ima prednost: GPS ne šteje dvakrat; brez načina samo GPS modul ne pošilja hitrosti
m, u = nov(); m.k_umerjen = True; tocka = (45.0, 13.0)
for i in range(600):
    u.t += 0.1; m.esp({"speed": 72.0}, u.t)
    if i % 10 == 9:
        tocka = premik(tocka, 72 / 3600); m.gps({"lat": tocka[0], "lon": tocka[1], "spd": 72.0}, u.t)
preveri("S pletenico GPS ne šteje poti dvakrat", abs(m.odo - 1.2) < 0.01, "%.3f" % m.odo)
preveri("S pletenico modul ne pošilja svojega paketa", m.tik(u.t) is None)
m, u = nov(); u.t += 1; m.gps({"lat": 45.0, "lon": 13.0, "spd": 40.0}, u.t)
preveri("Brez pletenice in brez načina samo GPS ni paketa (demo na mizi ostane)", m.tik(u.t) is None and m.odo == 0)

# 10. gorivo in temperatura
m, u = nov()
p = m.esp({"fuel": 0.62, "temp": 0.5}, u.t)
preveri("Brez umeritve se gorivo in temperatura ne spremenita", p["fuel"] == 0.62 and p["temp"] == 0.5, p)
m.esp({"fuel": 0.83}, u.t); m.ukaz("fuelcal", "full")
m.esp({"fuel": 0.18}, u.t); m.ukaz("fuelcal", "res")
f = lambda x: m.esp({"fuel": x}, u.t)["fuel"]
preveri("Gorivo: poln = 100 %, rezerva = 10 %", f(0.83) == 1.0 and abs(f(0.18) - 0.10) < 0.001 and f(0.95) == 1.0 and f(0.0) == 0.0, (f(0.83), f(0.18)))
preveri("Gorivo: vmes narašča enakomerno", 0.5 < f(0.505) < 0.6 and f(0.3) < f(0.4) < f(0.6), (f(0.3), f(0.505)))
m.esp({"temp": 0.40}, u.t); m.ukaz("tempcal", 85)
preveri("Temperatura: pri isti meritvi kaže vneseno vrednost", abs(40 + m.esp({"temp": 0.40}, u.t)["temp"] * 100 - 85) < 0.2)
preveri("Umeritev brez meritve je zavrnjena", nov()[0].ukaz("fuelcal", "full") == (False, "ni meritve"))
m.shrani(); m5 = M.Merilnik(m.mapa, ura=u)
preveri("Umeritve preživijo ponovni zagon", abs(m5.gorivo(0.18) - 0.10) < 0.001 and len(m5.temp.tocke) == 1)

# 11. čudni paketi ne sesujejo modula
m, u = nov()
for o in ({"speed": "x"}, {"speed": True}, {"fuel": None}, {}, {"speed": -5}, {"speed": 1e9}):
    try: m.esp(dict(o), u.t); ok = True
    except Exception as e: ok = False; print(e)
    if not ok: break
preveri("Napačni paketi ne povzročijo napake", ok and m.odo < 1e-6, m.odo)

# 12. umeritev goriva ob točenju: nelinearen plovec, pljuskanje, plovec pride do vrha pred koncem točenja
def plovec(f):                       # pravi delež rezervoarja -> kar kaže plovec (ukrivljeno, nad 93 % se ne premakne več)
    return 0.05 + 0.9 * min(f, 0.93) ** 1.7 / 0.93 ** 1.7

def toci(m, u, f0, sek, premor=None, sum_=0.006):
    for i in range(int(sek * 5) + 1):
        c = i / 5.0
        if premor and abs(c - premor[0]) < 0.11:
            m.ukaz("fuelrec", "pause"); u.t += premor[1]; m.esp({"fuel": plovec(f0 + (1 - f0) * c / sek)}, u.t); m.ukaz("fuelrec", "resume")
        m.esp({"fuel": plovec(f0 + (1 - f0) * c / sek) + rnd.uniform(-sum_, sum_)}, u.t)
        u.t += 0.2

m, u = nov()
preveri("Točenje: brez meritve plovca se snemanje ne začne", m.ukaz("fuelrec", "start") == (False, "ni meritve") and m.ukaz("fuelrec", {"stop": None}) == (False, "ni snemanja"))
m.esp({"fuel": plovec(0.10)}, u.t)
preveri("Točenje: začetek snemanja", m.ukaz("fuelrec", "start") == (True, "ok") and m.stanje()["toc"]["s"] == 0)
toci(m, u, 0.10, 10)
preveri("Točenje: prekratko snemanje se ne shrani, snemanje teče naprej", m.ukaz("fuelrec", {"stop": None}) == (False, "prekratko") and m.toc is not None and m.gorivo.tocke == [])
m.ukaz("fuelrec", "cancel")
m.esp({"fuel": plovec(0.10)}, u.t); m.ukaz("fuelrec", "start")
toci(m, u, 0.10, 140)
ok_, kaj = m.ukaz("fuelrec", {"stop": None})
nap = max(abs(m.gorivo(plovec(f)) - f) for f in (0.10, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8))
nap9 = abs(m.gorivo(plovec(0.9)) - 0.9)             # tik pod vrhom kaže nekaj več, ker plovec na vrhu velja za poln
preveri("Točenje od rezerve do vrha: od 10 do 80 % na 3 % natančno, pri 90 % na 7 %", ok_ and kaj == "ok" and nap < 0.03 and nap9 < 0.07 and 6 <= len(m.gorivo.tocke) <= 8 and m.toc is None, (round(nap, 3), round(nap9, 3)))
preveri("Točenje: plovec na vrhu pomeni poln, pod rezervo gre proti nič", m.gorivo(plovec(1.0)) > 0.995 and m.gorivo(plovec(0.05)) < 0.10 and m.gorivo(0.0) == 0.0, (m.gorivo(plovec(1.0)), m.gorivo(plovec(0.05))))
m2 = M.Merilnik(m.mapa, ura=u)
preveri("Točenje: krivulja preživi ponovni zagon in je v dnevniku", m2.gorivo.tocke == m.gorivo.tocke and "umeritev ob točenju" in open(m.f_dnevnik, encoding="utf-8").read())
# premor med točenjem (ročica spuščena 40 s) ne pokvari krivulje
m, u = nov(); m.esp({"fuel": plovec(0.10)}, u.t); m.ukaz("fuelrec", "start")
toci(m, u, 0.10, 120, premor=(50.0, 40.0))
ok_, kaj = m.ukaz("fuelrec", {"stop": None})
nap = max(abs(m.gorivo(plovec(f)) - f) for f in (0.2, 0.4, 0.6, 0.8))
preveri("Točenje s premorom: čas premora se ne šteje", ok_ and nap < 0.04, round(nap, 3))
# z litri in prostornino: točenje se lahko začne kjerkoli (tu pri 35 %)
m, u = nov()
preveri("Rezervoar: prostornina se shrani, nesmiselna se zavrne", m.ukaz("tank", 80) == (True, "ok") and m.ukaz("tank", 5)[0] is False and m.stanje()["rezervoar"] == 80)
m.esp({"fuel": plovec(0.35)}, u.t); m.ukaz("fuelrec", "start")
toci(m, u, 0.35, 100)
ok_, kaj = m.ukaz("fuelrec", {"stop": 52})          # 65 % od 80 l
nap = max(abs(m.gorivo(plovec(f)) - f) for f in (0.35, 0.5, 0.65, 0.8, 0.9))
preveri("Točenje z litri: začetek ni pri rezervi, krivulja vseeno prava", ok_ and nap < 0.04 and abs(m.gorivo.tocke[0][1] - 0.35) < 0.001, round(nap, 3))
# plovec se ne premakne (pokvarjen ali kontakt ugasnjen): nič se ne shrani
m, u = nov(); m.esp({"fuel": 0.3}, u.t); m.ukaz("fuelrec", "start")
for i in range(300): m.esp({"fuel": 0.3 + rnd.uniform(-.004, .004)}, u.t); u.t += 0.2
preveri("Točenje: brez dviga plovca se umeritev zavrne", m.ukaz("fuelrec", {"stop": None}) == (False, "ni dviga") and m.gorivo.tocke == [])
m.v = 30.0
preveri("Točenje: med vožnjo ukazi niso dovoljeni", m.ukaz("fuelrec", "cancel") == (False, "vozi"))
m.v = 0.0; u.t += 3000; m.esp({"fuel": 0.3}, u.t); u.t += 1; m.esp({"fuel": 0.3}, u.t)
for i in range(1600): m.esp({"fuel": 0.3}, u.t); u.t += 1.0
preveri("Točenje: pozabljeno snemanje se po 25 minutah samo prekliče", m.toc is None)
preveri("Točenje: napačni ukazi", m.ukaz("fuelrec", "x")[0] is False and m.ukaz("fuelrec", {"stop": "a"})[0] is False and m.ukaz("tank", True)[0] is False)

print("\n%d od %d preverb uspešnih" % (sum(izidi), len(izidi)))
sys.exit(0 if all(izidi) else 1)
