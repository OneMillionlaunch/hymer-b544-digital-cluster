"""Preverbe za dodatki.py (pretvorbe za V5.6e in zadnjo enoto, vrtljivi gumb, izklop).  Zagon:  python3 test_dodatki.py"""
import dodatki as D
ok = [0, 0]
def preveri(ime, p, info=""):
    ok[0] += 1; ok[1] += bool(p)
    print(("OK      " if p else "NAPAKA  ") + ime + (("  – " + str(info)) if info != "" else ""))

# ---------- pretvorbe ----------
p = {"rpm": 2.0, "wHz": 500.0, "rpmVir": 1, "volt": 14.1, "v56": {"ot": 1500, "op": 1333, "t1": 900, "t2": 3290, "in1": 1, "in2": 0, "ow": [21.5, -3.2, -127]}}
r = D.pretvori(p, {})
preveri("Brez nastavitev: obrati ostanejo, surova polja se ne pošljejo naprej, nič izmišljenega", r == {"rpm": 2.0, "volt": 14.1}, r)
r = D.pretvori(p, {"wHzNaObrat": 0.2, "napHzNaObrat": 1.5})
preveri("Umeritev W na Pi-ju: 500 Hz / 0,2 = 2,5", r["rpm"] == 2.5, r)
r = D.pretvori(dict(p, rpmVir=2, wHz=1800.0), {"wHzNaObrat": 0.2, "napHzNaObrat": 1.5})
preveri("Umeritev valovitosti: 1800 Hz / 1,5 = 1,2", r["rpm"] == 1.2, r)
N = {"oljeTlak": {"v0": 0.5, "v1": 4.5, "bar": 10}, "oljeTemp": {"r25": 10000, "b": 3950}, "tipalaSpredaj": ["tOut", "tIn", "tFr"], "vhod1": "door", "vhod2": "step"}
r = D.pretvori(p, N)
preveri("Tlak olja: 1333 mV na nožici = 2,0 V na tipalu = 3,75 bar", abs(r["oilPressure"] - 3.75) < .02, r.get("oilPressure"))
preveri("Temperatura olja: 1500 mV pri NTC 10k = ~29 °C", 28 < r["oilTemp"] < 30, r.get("oilTemp"))
preveri("Tipala DS18B20 po vrsti; −127 (ni odziva) se izpusti", r["tOut"] == 21.5 and r["tIn"] == -3.2 and "tFr" not in r, r)
preveri("VHOD 1 in 2 po nastavitvi", r["door"] is True and r["step"] is False, r)
r = D.pretvori(dict(p, v56=dict(p["v56"], op=100, ot=3295)), N)
preveri("Tipalo olja ni priklopljeno (0,15 V oziroma odprto): podatka ni", "oilPressure" not in r and "oilTemp" not in r, r)
z = {"zadaj": {"rear": 1, "b1": 12.85, "b2": 12.6, "i": -5.0, "ah": -1.25, "wa": 2, "wb": 4, "r1": 45, "r2": -1, "in1": 0.0, "in2": 0, "t": [4.5, 22.0]}, "rssi": -61}
r = D.pretvori(z, {})
preveri("Zadnja enota: bivalni akumulator in voda iz stopenjskih sond", r == {"house": {"v": 12.85, "a": -5.0}, "water": {"fresh": 0.5, "grey": 1.0}}, r)
r = D.pretvori(z, {"voda": {"cista": "r1", "odpadna": "r2"}, "tipalaZadaj": ["tFr", "tIn"]})
preveri("Zadnja enota: radar za čisto vodo, manjkajoči radar (−1) se izpusti, temperature po vrsti", r == {"house": {"v": 12.85, "a": -5.0}, "water": {"fresh": 0.45}, "tFr": 4.5, "tIn": 22.0}, r)
r = D.pretvori({"zadaj": {"rear": 1, "b1": 0.0, "i": 0.0, "wa": -2, "wb": 9, "t": "x"}}, {})
preveri("Zadnja enota brez akumulatorja in z neuporabnimi stopnjami: nič", r == {}, r)
preveri("Paket, ki ni slovar, gre skozi nespremenjen", D.pretvori([1, 2], {}) == [1, 2])
r = D.pretvori({"wHz": float("nan"), "v56": "x", "zadaj": 5, "speed": 50}, {"wHzNaObrat": 0.25, "oljeTlak": {"v0": 1, "v1": 1, "bar": 5}})
preveri("Pokvarjene vrednosti in nastavitve ne podrejo ničesar", r == {"speed": 50}, r)

# ---------- nagib ----------
import math
preveri("Nagib: plošča pokonci na ravnem = 0 / 0", D.nagib([0.0, 1.0, 0.0]) == (0.0, 0.0), D.nagib([0.0, 1.0, 0.0]))
s5, c5 = math.sin(math.radians(5)), math.cos(math.radians(5))
preveri("Nagib: 5° v stran in 5° naprej, vsak na svoji osi", D.nagib([-s5, c5, 0.0]) == (5.0, 0.0) and D.nagib([0.0, c5, s5]) == (0.0, 5.0), (D.nagib([-s5, c5, 0.0]), D.nagib([0.0, c5, s5])))
preveri("Nagib: druga lega čipa po nastavitvi in odštet odčitek na ravnem", D.nagib([0.0, s5, -c5], {"gor": "-z", "naprej": "+y", "desno": "+x", "pitch0": 2.0}) == (0.0, 3.0), D.nagib([0.0, s5, -c5], {"gor": "-z", "naprej": "+y", "desno": "+x", "pitch0": 2.0}))
preveri("Nagib: napačna nastavitev (dve smeri na isti osi) in tipalo brez težnosti ne dasta podatka", D.nagib([0, 1, 0], {"gor": "+y", "naprej": "-y"}) is None and D.nagib([0.0, 0.0, 0.0]) is None and D.nagib([1, 2]) is None)
r = D.pretvori({"v56": {"acc": [-s5, c5, 0.0], "ow": []}}, {})
preveri("Nagib pride v paket kot roll in pitch", r == {"roll": 5.0, "pitch": 0.0}, r)

# ---------- vrtljivi gumb ----------
def vrti(d, zaporedje):
    return [k for k in (d.spremeni(a, b) for a, b in zaporedje) if k]
NAPREJ = [(0, 1), (0, 0), (1, 0), (1, 1)]            # iz mirovne lege 1,1: en cel impulz = dva zaskoka
NAZAJ = [(1, 0), (0, 0), (0, 1), (1, 1)]
r1, r2 = vrti(D.Dajalnik(), NAPREJ * 3), vrti(D.Dajalnik(), NAZAJ * 3)
preveri("Gumb: trije impulzi v eno smer = 6 zaskokov, v drugo −6", len(r1) == 6 and len(r2) == 6 and set(r1) != set(r2) and len(set(r1)) == 1, (r1, r2))
preveri("Gumb: obrnjena smer", vrti(D.Dajalnik(obrni=True), NAPREJ) == [-x for x in vrti(D.Dajalnik(), NAPREJ)])
preveri("Gumb: odskakovanje kontakta (naprej–nazaj) ne da koraka", vrti(D.Dajalnik(), [(0, 1), (1, 1), (0, 1), (1, 1), (0, 1), (1, 1)]) == [])
d = D.Dajalnik()
preveri("Gumb: neveljaven skok obeh signalov se prezre, naslednji zasuk šteje pravilno", vrti(d, [(0, 0)]) == [] and len(vrti(d, [(1, 0), (1, 1)])) == 1)
preveri("Gumb: korak 4 (dajalniki z enim zaskokom na impulz)", len(vrti(D.Dajalnik(korak=4), NAPREJ * 3)) == 3)

# ---------- izklop ----------
i = D.Izklop(30, 1200)
preveri("Izklop: s kontaktom nič", i.korak(True, 0) == (None, 0))
preveri("Izklop: po odvzemu kontakta odšteva 30 s", i.korak(False, 100) == ("opozori", 30) and i.korak(False, 110) == ("opozori", 20))
preveri("Izklop: po 30 s ugasni", i.korak(False, 130.5) == ("ugasni", 0))
i = D.Izklop(30, 1200); i.korak(True, 0); i.korak(False, 100); i.dotik(115)
preveri("Izklop: dotik gumba med odštevanjem = kamp, 20 minut", i.korak(False, 116) == (None, 1199) and i.korak(False, 115 + 1139)[0] is None)
preveri("Izklop: v kampu zadnjo minuto opozarja, potem ugasni", i.korak(False, 115 + 1150) == ("opozori", 50) and i.korak(False, 115 + 1200)[0] == "ugasni")
i.dotik(115 + 1190)
preveri("Izklop: dotik v zadnji minuti čas podaljša", i.korak(False, 115 + 1200) == (None, 1190))
preveri("Izklop: kontakt nazaj vse počisti", i.korak(True, 2000) == (None, 0) and i.korak(False, 2010) == ("opozori", 30))
i = D.Izklop(30, 1200)
preveri("Izklop: zagon brez kontakta (tipka VKLOP) je takoj kamp", i.korak(False, 5) == (None, 1200) and i.korak(False, 1206)[0] == "ugasni")
i = D.Izklop(30, 1200); i.dotik(3)
preveri("Izklop: dotik s kontaktom ne naredi ničesar", i.korak(True, 4) == (None, 0) and i.od is None)
print("\n%d od %d preverb uspešnih" % (ok[1], ok[0]))
raise SystemExit(0 if ok[0] == ok[1] else 1)
