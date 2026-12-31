#!/usr/bin/env python3
"""Preizkus samostojne aplikacije števca (stevec_app.py) brez zaslona.
Zaslonski del teče z nadomestkom knjižnice pygame, ki preveri samo pravilnost klicev.
Zagon:  python3 pi/test_stevec_app.py"""
import json, os, queue, sys, tempfile, threading, time, types
TU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TU)
os.chdir(tempfile.mkdtemp())

# ---- nadomestek pygame ----
pg = types.ModuleType("pygame")
pg.FULLSCREEN, pg.NOFRAME, pg.QUIT, pg.KEYDOWN, pg.K_ESCAPE, pg.K_q = 1, 2, 256, 768, 27, 113
LOG = {"blits": 0, "updates": 0, "flips": 0, "frames": 0, "konec": 60}
class _Surf:
    def __init__(s, size): s.size = size
    def get_size(s): return s.size
    def fill(s, c): assert len(c) == 3
    def blit(s, src, pos):
        assert isinstance(src, _Surf) and pos[0] >= 0 and pos[1] >= 0
        assert pos[0] + src.size[0] <= s.size[0] and pos[1] + src.size[1] <= s.size[1], (pos, src.size)
        LOG["blits"] += 1
class _Info: current_w, current_h = 1920, 720
pg.display = types.SimpleNamespace(init=lambda: None, Info=lambda: _Info(), set_mode=lambda size, flags=0: _Surf(size),
    get_driver=lambda: "nadomestek", flip=lambda: LOG.__setitem__("flips", LOG["flips"] + 1),
    update=lambda r: (LOG.__setitem__("updates", LOG["updates"] + 1), [1 for x in r if len(x) != 4 and 1 / 0]))
pg.mouse = types.SimpleNamespace(set_visible=lambda v: None)
def _fb(b, size, fmt):
    assert fmt == "RGB" and len(b) == size[0] * size[1] * 3; return _Surf(size)
pg.image = types.SimpleNamespace(frombuffer=_fb)
class _Ev:
    def __init__(s, t, key=0): s.type, s.key = t, key
def _get():
    LOG["frames"] += 1
    return [_Ev(pg.KEYDOWN, pg.K_q)] if LOG["frames"] > LOG["konec"] else []
pg.event = types.SimpleNamespace(get=_get)
class _Clock:
    def tick(s, fps): time.sleep(.002)
pg.time = types.SimpleNamespace(Clock=_Clock)
pg.quit = lambda: None
sys.modules["pygame"] = pg

import stevec_app as A
import tempfile as _tf
A._ZEM.append(A.zemljevid.Zemljevid(_tf.mkdtemp(), splet=False))      # zemljevid brez interneta: ploščice samo iz (prazne) mape
from PIL import ImageChops, ImageStat
izidi = []
def preveri(ime, ok, info=""):
    izidi.append(bool(ok)); print(("OK      " if ok else "NAPAKA  ") + ime + (("  – " + str(info)) if info != "" else ""))

# 1. stanje in glajenje
s = A.Stanje(); t = 5000.0
s.sprejmi({"speed": 90, "rpm": 3.0, "fuel": .6, "temp": .5, "odo": 187432.4, "trip": 3.2, "volt": 14.1,
           "lamps": {"olje": True, "poz": True, "neznana": True}, "speed2": 1}, t)
for i in range(120):
    t += 1 / 30; s.sprejmi({"speed": 90, "rpm": 3.0, "lamps": {"olje": True, "poz": True}}, t); d = s.korak(1 / 30, t)
preveri("Kazalca prideta na izmerjeno vrednost", abs(d["speed"] - 90) < .3 and abs(d["rpm"] - 3) < .02)
preveri("Gorivo in temperatura takoj na mestu", abs(d["fuel"] - .6) < .01 and abs(d["temp"] - .5) < .01)
preveri("Neznani podatki so preskočeni", set(d["lamps"]) == {"olje", "poz"})
s2 = A.Stanje(); t2 = 0.0; mx = 0
for i in range(300):
    t2 += 1 / 30; s2.sprejmi({"speed": 180, "rpm": 5}, t2); mx = max(mx, s2.korak(1 / 30, t2)["speed"])
preveri("Skok na 180 km/h ne preseže skale", mx <= 186.0, round(mx, 1))
for bad in ({"speed": "90"}, {"speed": True}, {"speed": float("nan")}, {"speed": 999}, {"lamps": {"olje": "da"}}, {"lamps": [1]},
            {"house": {"v": 99}}, {"tpms": [1, 2]}, {"remote": "x"}, {"remote": {"cmd": 5}}, "niz", None, [1, 2]):
    s.sprejmi(bad, t)
d = s.korak(1 / 30, t)
preveri("Napačni paketi ne spremenijo stanja", abs(d["speed"] - 90) < .5 and d["lamps"].get("olje") is True and not s.ukazi and "house" not in s.O)
t += 2.5; d = s.korak(.03, t); preveri("Lučka brez svežega podatka po 2 s ugasne", d["lamps"]["olje"] is False)
for i in range(120): t += 1 / 30; d = s.korak(1 / 30, t)
preveri("Brez podatkov: opomba in kazalec proti nič", d["opomba"] == "NI PODATKOV SENZORJEV" and d["speed"] < 5)

# 2. zagonski preizkus
s = A.Stanje(); t = 100.0; s.zagon_t = t; mx = 0; luci = 0
for i in range(90):
    t += 1 / 30; s.sprejmi({"speed": 0.0, "rpm": 0.0, "lamps": {"olje": True}}, t); d = s.korak(1 / 30, t)
    mx = max(mx, d["speed"]); luci = max(luci, sum(d["lamps"].values()))
preveri("Zagon: kazalec pomete skalo in se vrne, vse lučke zasvetijo", mx > 150 and d["speed"] < 3 and luci == len(A.LUCKE), (round(mx), round(d["speed"], 1), luci))
preveri("Zagon ne spremeni izmerjene hitrosti", s.S["speed"] == 0.0)
s = A.Stanje(); t = 100.0; s.zagon_t = t; mx = 0
for i in range(60):
    t += 1 / 30; s.sprejmi({"speed": 50.0, "rpm": 2.0}, t); mx = max(mx, s.korak(1 / 30, t)["speed"])
preveri("Med vožnjo zagonskega pometa ni", mx <= 51, round(mx, 1))

# 3. ukazi z daljinca, jezik, nočni način, servis
mapa = tempfile.mkdtemp(); n = A.AppNast(mapa); s = A.Stanje(n); t = 200.0
s.sprejmi({"speed": 0.0, "odo": 150000, "trip": 0, "fuel": .5, "temp": .4, "volt": 12.6}, t)
s.sprejmi({"remoteInfo": {"pin": "4821", "url": "192.168.1.20:8080", "host": "hymer.local:8080"}}, t)
d = s.korak(.03, t)
preveri("PIN daljinca je na vrhu, dokler se telefon ne poveže", "PIN 4821" in d["vrh"] and "192.168.1.20:8080" in d["vrh"], d["vrh"])
s.sprejmi({"remoteHello": True}, t); s.sprejmi({"remote": {"cmd": "night", "arg": True}}, t)
preveri("Ukaz pride v čakalno vrsto", [u[0] for u in s.ukazi] == ["_stanje", "night"])
nov = [s.ukaz(c, a, t) for c, a in s.ukazi]; s.ukazi = []
preveri("Nočni način zahteva novo podobo in se shrani", nov == [False, True] and n["night"] is True and A.AppNast(mapa)["night"] is True)
preveri("Po povezavi telefona PIN izgine", s.korak(.03, t)["vrh"] == "")
s.ukaz("lang", "en", t); d = s.korak(.03, t)
preveri("Angleščina: dnevni -> trip", d["dnevni"] == "trip" and A.AppNast(mapa)["lang"] == "en")
s.ukaz("lang", "xx", t); preveri("Neznan jezik je zavrnjen", n["lang"] == "en")
s.ukaz("lang", "sl", t)
s.ukaz("service", "olje", t); d = s.korak(.03, t)
preveri("Servis se zabeleži pri trenutnih kilometrih", n["servis"] == {"olje": 150000} and "Servis zabeležen" in d["opomba"], d["opomba"])
s.sprejmi({"speed": 0.0, "odo": 159500}, t + 10); vse = {s._info(t + 10 + 6 * i) for i in range(12)}
preveri("Opomnik za servis se pokaže med podatki", any("Olje in filter: čez 500 km" in x for x in vse), sorted(vse))
st = s.za_daljinec(t)
preveri("Stanje za daljinec ima vsa polja", all(k in st for k in ("theme", "page", "sentry", "voice", "auto", "night", "ver", "speed", "demo", "moving", "lang", "side", "radio", "themes", "sideL", "serv", "rej"))
        and st["night"] is True and st["serv"][0] == ["olje", "Olje in filter"] and json.dumps(st))
s.sprejmi({"speed": 60.0}, t + 20)
s.ukaz("page", "service", t + 20); preveri("Med vožnjo je prepovedan ukaz zavrnjen", s.zavrnjen == "page:service" and "ni dovoljeno" in s.korak(.03, t + 20)["opomba"])
s.ukaz("night", False, t + 20); preveri("Nočni način je med vožnjo dovoljen", n["night"] is False)
open(os.path.join(mapa, "app_stanje.json"), "w").write("{pokvarjeno")
preveri("Pokvarjena datoteka nastavitev: privzete vrednosti", A.AppNast(mapa)["lang"] == "sl")

# 4. dnevni računalnik
s = A.Stanje(); t = 300.0; s.sprejmi({"speed": 80.0, "odo": 1000.0, "trip": 0.0, "fuel": .8}, t)
for i in range(30 * 120):
    t += 1 / 30; s.sprejmi({"speed": 80.0, "odo": 1000.0 + i / 30 * 80 / 3600, "trip": i / 30 * 80 / 3600, "fuel": .8 - i * 1e-6}, t); s.korak(1 / 30, t)
vse = {s._info(t + 6 * i) for i in range(12)}
preveri("Dnevni računalnik: največja hitrost in čas", any("max 80 km/h · 0:0" in x for x in vse), [x for x in vse if "Vožnja" in x])

# 4b. opozorila, zgodovina, glas
mapa = tempfile.mkdtemp(); n = A.AppNast(mapa); s = A.Stanje(n); izreceno = []; s.govor = lambda b, j: izreceno.append((b, j)); t = 1000.0
def tek(sek, pkt, korak=.1):
    global t, d
    for i in range(int(sek / korak)):
        t += korak; s.sprejmi(pkt, t); d = s.korak(korak, t)
tek(8, {"speed": 60.0, "rpm": 2.5, "fuel": .5, "temp": .45, "volt": 14.1, "engine": True, "lamps": {"olje": False, "temp": False, "voda": False, "bat": False}})
preveri("Brez napak ni opozoril", d["alarm"] == "" and s.zgod.v == [])
tek(1, {"speed": 60.0, "rpm": 2.5, "fuel": .5, "temp": .45, "volt": 14.1, "engine": True, "lamps": {"olje": True}})
preveri("Lučka olja med tekom motorja: samo lučka, brez napisa čez števec", "NIZEK TLAK OLJA" not in d["alarm"], d["alarm"])
preveri("Opozorilo gre v zgodovino s kilometri in v dnevnik", len(s.zgod.v) == 1 and "Tlak olja" in s.zgod.v[0] and A.Zgodovina(mapa).v == s.zgod.v, s.zgod.v)
preveri("Glas je izklopljen, dokler ga ne vklopiš", izreceno == [])
tek(.5, {"speed": 60.0, "rpm": 2.5, "fuel": .5, "temp": .45, "engine": True, "lamps": {"olje": False}})
n.nastavi("voice", True)
tek(1, {"speed": 60.0, "rpm": 2.5, "fuel": .5, "temp": .45, "engine": True, "lamps": {"temp": True}})
preveri("Glasovno opozorilo se izreče enkrat", len(izreceno) == 1 and "PREGREVANJE" in izreceno[0][0] and izreceno[0][1] == "sl", izreceno)
tek(.5, {"speed": 0.0, "rpm": 0.0, "fuel": .5, "temp": .45, "engine": False, "lamps": {"olje": True, "temp": False}})
preveri("Lučka olja ob ugasnjenem motorju ni opozorilo", "NIZEK TLAK OLJA" not in d["alarm"], d["alarm"])
tek(1, {"speed": 0.0, "rpm": .8, "fuel": .5, "temp": .45, "engine": True, "oilPressure": .3, "cool": {"c": 92, "h": 121, "lvl": 0, "f1": 1, "fu1": 0, "ok": 1}, "door": True, "piTemp": 85.0})
al = " | ".join(s.alarmi_zdaj)
preveri("Meje: tlak olja, glava motorja, nivo, varovalka, vrata, Pi", all(x in al for x in ("TLAK OLJA 0,3 bar pod mejo 0,5 bar", "GLAVA MOTORJA 121 °C", "NIZEK NIVO HLADILNE", "VAROVALKA VENTILATORJA 1", "Odprta bivalna vrata", "Raspberry Pi se pregreva (85 °C)")), al)
preveri("Veliko opozoril: v vrstici se menjajo", ("/%d)" % len(s.alarmi_zdaj)) in d["alarm"] and len(s.alarmi_zdaj) >= 6, d["alarm"])
def tek2(pkt):
    st = A.Stanje(A.AppNast(tempfile.mkdtemp())); st.govor = lambda b, j: None; tt = 5000.0
    for i in range(80):
        tt += .1; st.sprejmi(pkt, tt); st.korak(.1, tt)
    return st
s2 = tek2({"speed": 0.0, "rpm": .8, "engine": True, "volt": 14.1, "lamps": {"voda": True}})
preveri("Lučka K1/4: opozorilo je voda v filtru goriva, ne nivo hladilne", any("VODA V FILTRU GORIVA" in x for x in s2.alarmi_zdaj) and not any("HLADILNE" in x for x in s2.alarmi_zdaj), s2.alarmi_zdaj)
s3 = tek2({"speed": 0.0, "rpm": .8, "engine": True, "volt": 14.1, "lamps": {"nivo": True}})
preveri("Staro ime lučke (nivo) iz starejšega ESP32 prižge isto lučko", s3.lamps.get("voda") is True and any("VODA V FILTRU GORIVA" in x for x in s3.alarmi_zdaj), s3.lamps)
# --- nočni način po soncu (Koper 45,55 N, 13,73 E; 21. 12. 2026: sonce vzide okoli 7.40, zaide okoli 16.25 po našem času)
import calendar
_u = lambda h, m=0, dan=(2026, 12, 21): calendar.timegm(dan + (h - 1, m, 0))          # naš zimski čas -> UTC
preveri("Sonce: opoldne visoko, ob polnoči globoko pod obzorjem", 20 < A.visina_sonca(45.55, 13.73, _u(12)) < 22 and A.visina_sonca(45.55, 13.73, _u(0)) < -60, A.visina_sonca(45.55, 13.73, _u(12)))
preveri("Sonce: vzhod in zahod na pravi uri (Koper, 21. 12.)", A.visina_sonca(45.55, 13.73, _u(7, 20)) < -1 < 1 < A.visina_sonca(45.55, 13.73, _u(8, 5)) and A.visina_sonca(45.55, 13.73, _u(16, 0)) > 1 > -1 > A.visina_sonca(45.55, 13.73, _u(16, 50)), [round(A.visina_sonca(45.55, 13.73, _u(*x)), 1) for x in ((7, 20), (8, 5), (16, 0), (16, 50))])
preveri("Sonce: poleti ob 20h še dan (21. 6., poletni čas)", A.visina_sonca(45.55, 13.73, calendar.timegm((2026, 6, 21, 18, 0, 0))) > 5)
def dn(st, ura, tt, gps=True):
    for i in range(5):
        tt += .1; st.sprejmi({"speed": 50.0, "rpm": 2.0, "engine": True, "gps": {"lat": 45.55, "lon": 13.73, "t": ura * 1000.0}} if gps else {"speed": 50.0, "rpm": 2.0, "engine": True}, tt); st.korak(.1, tt)
    for c, a_ in st.ukazi:
        st.ukaz(c, a_, tt)
    st.ukazi = []
    return tt
sd = A.Stanje(A.AppNast(tempfile.mkdtemp())); sd.govor = lambda b, j: None
td = dn(sd, 0, 7000.0, gps=False)
preveri("Dan/noč: brez GPS-a se ne zgodi nič", sd.nast["night"] is False and sd.sonce_noc is None)
td = dn(sd, _u(22), td)
preveri("Dan/noč: prva lega ponoči vklopi nočni način (tudi med vožnjo)", sd.nast["night"] is True, sd.sonce_noc)
sd.ukaz("night", False, td); td = dn(sd, _u(23), td)
preveri("Dan/noč: ročni izklop ponoči ostane", sd.nast["night"] is False)
td = dn(sd, _u(9, 0, (2026, 12, 22)), td)
sd.ukaz("night", True, td); td = dn(sd, _u(12, 0, (2026, 12, 22)), td)
preveri("Dan/noč: ročni vklop podnevi ostane (predor)", sd.nast["night"] is True)
td = dn(sd, _u(18, 0, (2026, 12, 22)), td); td = dn(sd, _u(9, 0, (2026, 12, 23)), td)
preveri("Dan/noč: ob zori se izklopi", sd.nast["night"] is False)
td = dn(sd, _u(16, 21, (2026, 12, 23)), td)
preveri("Dan/noč: tik ob zahodu (med -1 in +1 stopinjo) še ne preklaplja", sd.nast["night"] is False, A.visina_sonca(45.55, 13.73, _u(16, 21, (2026, 12, 23))))
td = dn(sd, _u(17, 0, (2026, 12, 23)), td)
preveri("Dan/noč: po mraku se vklopi", sd.nast["night"] is True)
# --- vrtljivi gumb plošče 1DIN
sg = A.Stanje(A.AppNast(tempfile.mkdtemp())); sg.govor = lambda b, j: None; tg = 9000.0
preveri("Gumb: privzeta svetlost podnevi 100 %, ponoči 55 %", sg.svetlost() == 1.0 and (sg.nast.nastavi("night", True), sg.svetlost())[1] == .55 and (sg.nast.nastavi("night", False), 1)[1])
r_ = [sg.ukaz("knob", -1, tg + i * .05) for i in range(4)]
preveri("Gumb: štirje zaskoki levo = 80 %, podoba se ne sestavlja ob vsakem zaskoku", sg.svetlost() == .8 and r_ == [False] * 4 and "80 %" in sg.sporocilo, (sg.svetlost(), sg.sporocilo))
preveri("Gumb: podoba se sestavi enkrat, 0,3 s po zadnjem zasuku", not sg.svetlost_zrela(tg + .3) and sg.svetlost_zrela(tg + .46) and not sg.svetlost_zrela(tg + 1))
for i in range(30): sg.ukaz("knob", -1, tg + 2)
preveri("Gumb: svetlost ne gre pod 15 %", sg.svetlost() == .15, sg.svetlost())
for i in range(30): sg.ukaz("knob", 1, tg + 3)
preveri("Gumb: in ne nad 100 %", sg.svetlost() == 1.0 and sg.nast["svD"] == 1.0)
preveri("Gumb: držanje odpre meni", sg.ukaz("knob", "hold", tg + 4) is False and sg.meni.odprt)
sg.ukaz("knob", 1, tg + 4); sg.ukaz("knob", 1, tg + 4)
preveri("Meni: vrtenje izbira in ne spreminja svetlosti", sg.meni.pot[-1]["i"] == 2 and sg.svetlost() == 1.0)
preveri("Meni: pritisk na Nočni način preklopi noč (podoba se sestavi takoj) in nočna svetlost je svoja", sg.ukaz("knob", "press", tg + 4) is True and sg.nast["night"] is True and sg.svetlost() == .55)
sg.ukaz("knob", "hold", tg + 4)
preveri("Meni: držanje na prvi ravni zapre meni", not sg.meni.odprt)
sg.ukaz("knob", 1, tg + 5)
preveri("Gumb: ponoči se nastavlja nočna svetlost, dnevna ostane", sg.nast["svN"] == .6 and sg.nast["svD"] == 1.0)
sn_ = A.AppNast(sg.nast.pot[:-len("app_stanje.json")])
preveri("Gumb: svetlosti preživita ponovni zagon", sn_["svN"] == .6 and sn_["svD"] == 1.0 and sn_["night"] is True)
sg.stran = "drive"; pp = []
for i in range(7): sg.ukaz("knob", "press", tg + 6); pp.append(sg.stran)
preveri("Gumb: pritisk na mestu kroži po pogledih", pp == ["nav", "park", "cool", "service", "settings", "drive", "nav"], pp)
for i in range(30):
    tg += .1; sg.sprejmi({"speed": 60.0, "rpm": 2.0, "engine": True}, tg); sg.korak(.1, tg)
sg.stran = "drive"; pp = []
for i in range(3): sg.ukaz("knob", "press", tg); pp.append(sg.stran)
preveri("Gumb: med vožnjo samo Vožnja in Navigacija", pp == ["nav", "drive", "nav"], pp)
preveri("Gumb: med vožnjo svetlost dela", sg.ukaz("knob", -1, tg) is False and sg.zavrnjen != "knob")
# --- meni med vožnjo
sg.ukaz("knob", "hold", tg)
preveri("Meni: med vožnjo samo radio, dan/noč in Zapri; hitrost je izpisana", [v[0] for v in sg.meni.vrstice(tg)] == ["Glasnost", "Radio", "Nočni način", "Zapri"] and sg.meni.podatki(tg)["hitrost"].endswith("km/h"), sg.meni.podatki(tg))
sg.ukaz("knob", "press", tg); sg.ukaz("knob", 1, tg); sg.ukaz("knob", 1, tg); sg.ukaz("knob", -1, tg); sg.korak(.03, tg)
preveri("Meni: glasnost se med vožnjo nastavlja takoj ob vrtenju in ostane shranjena", sg.radio.glasnost == 75 and sg.nast["glasn"] == 75 and sg.meni.podatki(tg)["stevilo"] == "75 %" and A.AppNast(sg.nast.pot[:-len("app_stanje.json")])["glasn"] == 75)
for _ in range(30): sg.ukaz("knob", -1, tg)
preveri("Meni: glasnost ne gre pod 0", sg.radio.glasnost == 0); sg.ukaz("knob", "press", tg)
preveri("Meni: pritisk se vrne v meni", sg.meni.pot[-1]["k"] == "koren"); sg.meni.zapri()
import socket as _so
_ra = A.Radio(tempfile.mkdtemp()); _ra.vtic = os.path.join(tempfile.mkdtemp(), "v"); _ra.p = object()
preveri("Radio: glasnost brez predvajalnika ne ustavi števca", _ra.glasno(30) is False and _ra.glasnost == 30)
_sv = _so.socket(_so.AF_UNIX); _sv.bind(_ra.vtic); _sv.listen(1); _ra.glasno(45); _c = _sv.accept()[0].recv(200)
preveri("Radio: predvajalniku mpv pošlje novo glasnost", json.loads(_c) == {"command": ["set_property", "volume", 45]}, _c)
# --- meni med mirovanjem
def _izb(m, ime, t):
    """Zavrti do vrstice z imenom in pritisne – samo z ukazi gumba."""
    v = [x[0] for x in m.vrstice(t)]; j = v.index(ime)
    while m.pot[-1]["i"] != j: m.s.ukaz("knob", 1 if j > m.pot[-1]["i"] else -1, t)
    return m.s.ukaz("knob", "press", t)
sm = A.Stanje(A.AppNast(tempfile.mkdtemp())); sm.govor = lambda b, j: None; sm.obvesti = lambda *a, **k: None; tm = 9000.0; mm = sm.meni
sm.radio.zazeni = lambda u: types.SimpleNamespace(poll=lambda: None, terminate=lambda: None, wait=lambda timeout=0: 0, kill=lambda: None)
def _miruj(n=1):
    global tm
    for _ in range(n): tm += .1; sm.sprejmi({"speed": 0.0, "rpm": 0.0, "odo": 187432.0, "trip": 12.0}, tm); sm.korak(.1, tm)
_miruj(3); sm.ukaz("knob", "hold", tm)
preveri("Meni: ob odprtju vpraša most za kilometre", sm.za_most == [{"meril": None}], sm.za_most); sm.za_most.clear()
_st = {"odo": 187432, "vnesen": True, "trip": 12.0, "samoGps": False, "rezervoar": None, "gorivo": .5, "temp": 88}
sm.sprejmi({"merilo": {"stanje": _st}}, tm)
_izb(mm, "Dnevni kilometri na 0", tm)
preveri("Meni: ponastavitev najprej vpraša, izbrano je Ne", mm.pot[-1]["k"] == "res" and mm.vrstice(tm)[mm.pot[-1]["i"]][0] == "Ne" and not sm.za_most)
sm.ukaz("knob", "press", tm)
preveri("Meni: Ne ne pošlje ničesar", not sm.za_most and mm.pot[-1]["k"] == "koren")
_izb(mm, "Dnevni kilometri na 0", tm); _izb(mm, "Da", tm)
preveri("Meni: Da pošlje mostu trip0", sm.za_most == [{"meril": {"cmd": "trip0", "arg": None}}], sm.za_most); sm.za_most.clear()
sm.sprejmi({"merilo": {"cmd": "trip0", "ok": True, "kaj": "ok", "stanje": dict(_st, trip=0.0)}}, tm)
preveri("Meni: uspeh pokaže šele po odgovoru mostu", mm.podatki(tm)["obv"] == "Dnevni kilometri so na 0", mm.podatki(tm)["obv"])
_izb(mm, "Umerjanje", tm); _izb(mm, "Kilometri", tm)
preveri("Meni: vnos kilometrov začne pri trenutni vrednosti", mm.pot[-1]["st"] == [0, 1, 8, 7, 4, 3, 2])
for _ in range(6): sm.ukaz("knob", "press", tm)
sm.ukaz("knob", 1, tm); sm.ukaz("knob", "press", tm); _izb(mm, "Da", tm)
preveri("Meni: popravek kilometrov gre na most s potrditvijo stare vrednosti", sm.za_most == [{"meril": {"cmd": "odofix", "arg": {"zdaj": 187432, "novo": 187433}}}] and mm.pot[-1]["k"] == "umeri", (sm.za_most, mm.pot[-1]["k"])); sm.za_most.clear()
sm.sprejmi({"merilo": {"cmd": "odofix", "ok": False, "kaj": "potrditev"}}, tm)
preveri("Meni: zavrnitev mostu se pokaže", "vmes" in mm.podatki(tm)["obv"])
_izb(mm, "Temperatura motorja", tm); sm.ukaz("knob", 1, tm); sm.ukaz("knob", 1, tm); sm.ukaz("knob", "press", tm)
preveri("Meni: temperatura se nastavi z vrtenjem", sm.za_most == [{"meril": {"cmd": "tempcal", "arg": 90}}], sm.za_most); sm.za_most.clear()
_miruj(35)
preveri("Meni: brez odgovora mostu to pove", mm.caka is None and mm.podatki(tm)["obv"] == "Ni odgovora", mm.podatki(tm))
sm.ukaz("knob", "hold", tm); _izb(mm, "Servis opravljen", tm); _izb(mm, "Zračni filter", tm); _izb(mm, "Da", tm)
preveri("Meni: servis se zabeleži pri trenutnih kilometrih", sm.nast["servis"] == {"zrak": 187432}, sm.nast["servis"])
sm.ukaz("knob", "hold", tm); _izb(mm, "Radio", tm); _izb(mm, "Predvajaj", tm)
preveri("Meni: radio se vklopi", sm.radio.on and sm.radio.ime() in mm.podatki(tm)["obv"], mm.podatki(tm)["obv"])
_izb(mm, "Ustavi", tm); sm.ukaz("knob", "hold", tm)
_izb(mm, "Tema", tm); _r = _izb(mm, "Avtodom", tm)
preveri("Meni: tema se zamenja in podoba sestavi znova", _r is True and sm.nast["tema"] == "kamper"); sm.ukaz("knob", "hold", tm)
_izb(mm, "Jezik", tm); _r = _izb(mm, "English", tm)
preveri("Meni: jezik se izbere s seznama", _r is True and sm.nast["lang"] == "en" and [x[0] for x in mm.vrstice(tm)[:3]] == ["Slovenščina", "English", "Italiano"] and mm.vrstice(tm)[1][1] == "●")
sm.ukaz("knob", "hold", tm)
def _vse(m, t):
    """Vse vrstice vseh podmenijev."""
    r = []
    def hodi(pot, g):
        m.pot = [dict(p) for p in pot]; r.append(m.podatki(t))
        for i, (a, b, f) in enumerate(m.vrstice(t) if "vrstice" in r[-1] else []):
            m.pot = [dict(p) for p in pot]
            if g < 4 and f.__qualname__.startswith("Meni.vrstice.<locals>.<lambda>.<locals>"):
                n = len(m.pot); f(t)
                if len(m.pot) > n and m.pot[-1]["k"] != "res": hodi(m.pot, g + 1)
                elif len(m.pot) > n: r.append(m.podatki(t))
    hodi([{"k": "koren", "i": 0}], 0); return r
_v = _vse(mm, tm); _sl = [b for p in _v for b in [p["naslov"], p["noga"]] + [x for v in p.get("vrstice", []) for x in v] if any(c in b for c in "čšžČŠŽ") and b != "Slovenščina"]
preveri("Meni: vsi podmeniji se izrišejo, v angleščini ni slovenskih besed", len(_v) >= 15 and not _sl, (len(_v), _sl))
import ast as _ast
_src = open(os.path.join(TU, "stevec_app.py"), encoding="utf-8").read(); _src = _src[_src.index("class Meni:"):_src.index("class MeniOkno")]
_br = sorted({n.args[0].value for n in _ast.walk(_ast.parse(_src)) if isinstance(n, _ast.Call) and getattr(n.func, "attr", "") in ("T", "_povej") and n.args and isinstance(n.args[0], _ast.Constant)} - set(A.EN))
_br += sorted((set(A.Meni.NASLOVI.values()) | set(A.Meni.NAPAKE.values()) | {x[1] for x in A.SERV}) - set(A.EN))
_br += [x for p in _v for v in p.get("vrstice", []) for x in v if x in A.EN and A.EN[x] != x]
preveri("Meni: vsak napis ima angleški prevod", not _br, _br)
_ok = A.MeniOkno(); _im = [_ok.slika(p, 1920, 557, 1.0) for p in _v]
# --- drugi jeziki
for _j, _P in A.PREVODI.items():
    sm.ukaz("lang", _j, tm); _vi = _vse(mm, tm); _bi = [b for p in _vi for b in [p["naslov"], p["noga"]] + [x for v in p.get("vrstice", []) for x in v]]
    preveri("Jezik %s: vsi podmeniji brez slovenskih besed" % _j, len(_vi) == len(_v) and not [b for b in _bi if any(c in b for c in "čšžČŠŽ") and b != "Slovenščina"], _bi[:9])
    [_ok.slika(p, 1920, 557, 1.0) for p in _vi]
    preveri("Jezik %s: ima iste ključe kot angleščina, nič ni prazno" % _j, set(_P) == set(A.EN) and all(x.strip() for x in _P.values()), set(_P) ^ set(A.EN))
    preveri("Jezik %s: presledki na robovih ostanejo" % _j, not [k for k in _P if (k[:1] == " ", k[-1:] == " ") != (_P[k][:1] == " ", _P[k][-1:] == " ")])
    A.nastavi_jezik(_j); preveri("Jezik %s: neznano besedilo pade na izvirnik, decimalna vejica" % _j, A.tr(_j, "xyz") == "xyz" and A.DEC == ","); A.nastavi_jezik("en")
    for _t in ("center", "arcs", "globina"):
        preveri("Jezik %s: tema %s ima svoje napise" % (_j, _t), os.path.isfile(os.path.join(TU, "teme", _t, "ozadje_%s.png" % _j)))
sm.ukaz("lang", "en", tm)
mm.pot = [{"k": "koren", "i": 0}]; mm._dotik(tm); _miruj(99)
preveri("Meni: po 10 s brez dotika je še odprt do roka", mm.odprt); _miruj(3)
preveri("Meni: potem se zapre sam", not mm.odprt)
sm.ukaz("knob", "hold", tm); _izb(mm, "Theme", tm)
for _ in range(5): tm += .1; sm.sprejmi({"speed": 20.0, "rpm": 2.0}, tm); sm.korak(.1, tm)
preveri("Meni: ob speljevanju se zaklenjeni del zapre", len(mm.pot) == 1 and mm.pot[0]["k"] == "koren", mm.pot)
for _ in range(20): tm += .1; sm.sprejmi({"speed": 20.0, "rpm": 2.0, "engine": True, "lamps": {"olje": True}}, tm); sm.korak(.1, tm)
preveri("Meni: rdeča lučka (olje nima napisa) zapre meni", sm._luc("olje", tm) and not mm.odprt)
sm.ukaz("knob", "hold", tm); sm.ukaz("knob", 1, tm)
for _ in range(3): tm += .1; sm.sprejmi({"speed": 20.0, "engine": True, "egt": 700.0}, tm); sm.korak(.1, tm)
preveri("Meni: novo opozorilo z napisom zapre meni", bool(sm.alarmi_zdaj) and not mm.odprt, sm.alarmi_zdaj)
sm.ukaz("knob", "hold", tm); _a1 = list(sm.alarmi_zdaj)
for i in range(20): tm += .1; sm.sprejmi({"speed": 20.0, "rpm": 2.0, "engine": True, "egt": 701.0 + i, "lamps": {"olje": True}}, tm); sm.korak(.1, tm)
preveri("Meni: isto opozorilo z drugo številko menija ne zapre", mm.odprt and sm.alarmi_zdaj != _a1, (_a1, sm.alarmi_zdaj)); mm.zapri()
# --- meni čez podobo
from PIL import Image as _I
_p = {"naslov": "MENI", "hitrost": "", "obv": "", "noga": "x", "vrstice": [("a", ""), ("b", "c")], "i": 0}; _o = A.MeniOkno()
_cela = _I.new("RGB", (1000, 300), (9, 9, 9)); _k = _o.cez([(0, 0, _cela)], _p, 1000, 300, 1.0)
preveri("Meni: okno se nariše v celo sliko, izvirnik ostane nespremenjen", _k[0][2].getpixel((405, 15)) != (9, 9, 9) and _cela.getpixel((405, 15)) == (9, 9, 9))
preveri("Meni: nespremenjen meni ne riše ničesar", _o.cez([], _p, 1000, 300, 1.0) == [])
preveri("Meni: košček v celoti pod menijem odpade, košček ob strani ostane", [x[0] for x in _o.cez([(500, 100, _I.new("RGB", (20, 20))), (10, 10, _I.new("RGB", (20, 20)))], _p, 1000, 300, 1.0)] == [10])
_z2 = _I.new("RGB", (60, 20), (9, 9, 9)); _kk = _o.cez([(380, 100, _z2)], _p, 1000, 300, 1.0)[0][2]
preveri("Meni: košček, ki sega pod meni, ga ne prekrije", _kk.getpixel((0, 5)) == (9, 9, 9) and _kk.getpixel((55, 5)) == _o.im.getpixel((380 + 55 - 405, 100 + 5 - 15)))
preveri("Gumb: neveljaven ukaz ne naredi ničesar", sg.ukaz("knob", 5, tg) is False and sg.ukaz("knob", "x", tg) is False and sg.ukaz("knob", True, tg) is False)
sg.sprejmi({"izklop": 27}, tg)
preveri("Odštevanje do izklopa se pokaže na zaslonu", "27 s" in sg.sporocilo and sg.sporocilo_do > tg, sg.sporocilo)
sg.sprejmi({"house": {"v": 12.85, "a": -5.0}, "water": {"fresh": .5, "grey": 1.0}, "tFr": 4.5}, tg)
preveri("Podatki zadnje enote (po pretvorbi na mostu) pridejo v Kamp", sg.O["house"] == {"v": 12.85, "a": -5.0} and sg.O["water"] == {"fresh": .5, "grey": 1.0} and sg.S["tFr"] == 4.5)
s = A.Stanje(A.AppNast(tempfile.mkdtemp())); s.govor = lambda b, j: None; t = 2000.0
tek(20, {"speed": 60.0, "rpm": 2.5, "fuel": .5, "temp": .45, "volt": 12.4, "engine": True})
preveri("Alternator ne polni po 15 s nizke napetosti", any("ALTERNATOR NE POLNI (12,4 V)" in x for x in s.alarmi_zdaj), s.alarmi_zdaj)
s = A.Stanje(A.AppNast(tempfile.mkdtemp())); t = 3000.0
for i in range(120):
    t += .1; s.sprejmi({"speed": 60.0, "rpm": 2.5, "fuel": .5, "temp": .40 + i * .0012, "engine": True}, t); d = s.korak(.1, t)
preveri("Hitro naraščanje temperature", any("TEMPERATURA HITRO NARAŠČA" in x for x in s.alarmi_zdaj), s.alarmi_zdaj)
s = A.Stanje(A.AppNast(tempfile.mkdtemp())); t = 4000.0
tek(3, {"speed": 0.0, "rpm": .8, "engine": True, "lamps": {"olje": False}})
preveri("Manjkajoč podatek goriva/temperature se pokaže na vrhu", "NI PODATKA: temperatura, gorivo" in d["vrh"], d["vrh"])
s.nast.d["lang"] = "en"; tek(1, {"speed": 0.0, "rpm": .8, "engine": True, "lamps": {"olje": True, "temp": True}})
preveri("Opozorila v angleščini", d["alarm"] == A.tr("en", "PREGREVANJE – varno ustavite") != "PREGREVANJE – varno ustavite" and "NO DATA: temperature, fuel" in d["vrh"], (d["alarm"], d["vrh"]))
r = A.Risar(1920, 720, {}); im = r.narisi({"speed": 0, "rpm": 0, "fuel": 0, "temp": 0, "odo": 0, "trip": 0, "lamps": {}, "alarm": "A · " * 60}, 0.0)
preveri("Zelo dolgo opozorilo ne podre izrisa", im.size == (r.w, r.h))
preveri("Brez espeak-ng glas tiho odpove", A.povej_glasno("preizkus") in (True, False))

# 4c. strani SERVIS, HLAJENJE, KAMP, NASTAVITVE
s = A.Stanje(A.AppNast(tempfile.mkdtemp())); t = 6000.0
poln = {"speed": 0.0, "rpm": .85, "fuel": .5, "temp": .52, "volt": 14.1, "engine": True, "odo": 187432.0, "tpms": [3.4, 3.5, 4.1, 4.0],
        "house": {"soc": .72, "v": 12.9, "a": -6.5, "solar": 40}, "water": {"fresh": .6, "grey": .9}, "gas": .1, "roll": 1.4, "pitch": -.8,
        "cool": {"c": 91, "h": 97, "lvl": 0, "f1": 1, "f2": 0, "m1": 0, "m2": 1, "fu1": 1, "fu2": 0, "r1": 840, "r2": 0, "ok": 1}}
tek(1, poln)
preveri("Na števcu ni strani", d["stran"] is None)
r = A.Risar(1920, 720, {}); r.kosi(d)
for ime, iskano in (("service", ("850 /min", "72 % · 12,9 V", "3,4 / 3,5 / 4,1 / 4,0 bar")), ("cool", ("91 °C", "NIZEK!", "VRTI SE · AUTO", "PREGORELA / ni napetosti", "14 min / 0 min")),
                    ("park", ("72 %", "−6,5 A", "Zdrži še ~1 dni", "levo–desno 1,4° · spredaj–zadaj 0,8°", "Podloži označena kolesa", "+9 cm")), ("settings", ("slovenščina", "650 °C", A.APPV))):
    s.ukaz("page", ime, t); tek(.6, poln)
    vse = repr(d["stran"])
    preveri("Stran %s ima prave podatke" % ime, d["stran"] is not None and all(x in vse for x in iskano), [x for x in iskano if x not in vse])
    k = r.kosi(d)
    preveri("Stran %s se nariše čez celo podobo" % ime, len(k) == 1 and k[0][2].size == (r.w, r.h))
preveri("Nespremenjena stran se ne riše znova", r.kosi(d) == [])
preveri("Daljinec vidi izbrano stran", s.za_daljinec(t)["page"] == "settings")
tek(.6, dict(poln, speed=30.0))
preveri("Ob speljevanju se sam vrne števec", d["stran"] is None and s.stran == "drive")
k = r.kosi(d)
preveri("Po vrnitvi se števec nariše cel", len(k) == 1 and k[0][2].size == (r.w, r.h) and r.kosi(d) != None)
s.ukaz("page", "service", t)
preveri("Med vožnjo se stran ne odpre", s.stran == "drive" and s.zavrnjen == "page:service")
s = A.Stanje(A.AppNast(tempfile.mkdtemp())); t = 7000.0
for ime in ("service", "cool", "park", "settings"):
    s.ukaz("page", ime, t); d = s.korak(.1, t)
    preveri("Stran %s brez podatkov ne pade" % ime, d["stran"] is not None and r.stran_slika(d["stran"], "A" * 300, "x").size == (r.w, r.h))
s.nast.d["lang"] = "en"; s.ukaz("page", "park", t); d = s.korak(.1, t)
preveri("Strani v angleščini", d["stran"]["naslov"] == "CAMP" and "Leisure battery" in repr(d["stran"]))
r2 = A.Risar(800, 480, {}); preveri("Stran na majhnem zaslonu", r2.stran_slika(d["stran"]).size == (r2.w, r2.h))
_sk = A.Stanje(A.AppNast(tempfile.mkdtemp())); _sk.sprejmi({"speed": 0.0, "roll": .2, "pitch": -.1, "tOut": 1.5, "water": {"fresh": .1}}, 50.0); _sk.ukaz("page", "park", 50.0); _dk = _sk.korak(.1, 50.1)
_K = _dk["stran"]["kamp"]
preveri("Kamp: ravno vozilo je označeno kot ravno, vsa kolesa s kljukico", _K["libela"]["ravno"] and _K["libela"]["nasvet"] == "Vozilo je ravno" and all(v[0] == "ok" for v in _K["libela"]["kolesa"].values()))
preveri("Kamp: zmrzal pod 3 °C, skoraj prazna čista voda je označena, manjkajoč podatek je črtica", _K["zmrzal"] == "Nevarnost zmrzali" and _K["voda"][0][4] is True and _K["voda"][1][2] == "—" and _K["soc"] is None)
_sk2 = A.Stanje(A.AppNast(tempfile.mkdtemp())); _sk2.ukaz("page", "park", 1.0); _dk2 = _sk2.korak(.1, 1.0)
preveri("Kamp: brez tipala nagiba to piše, stran se vseeno nariše", _dk2["stran"]["kamp"]["libela"] is None and r.stran_slika(_dk2["stran"]).size == (r.w, r.h) and r.stran_slika(_dk["stran"], "", "opomba").size == (r.w, r.h))

# 4d. radio
class LazniP:
    def __init__(self): self.konec = None; self.ustavljen = False
    def poll(self): return self.konec
    def terminate(self): self.ustavljen = True; self.konec = 0
    def wait(self, timeout=None): return 0
    def kill(self): self.konec = 0
mapa = tempfile.mkdtemp(); n = A.AppNast(mapa); s = A.Stanje(n); t = 8000.0; zagnani = []
def lazni(naslov):
    p = LazniP(); zagnani.append((naslov, p)); return p
s.radio.zazeni = lazni
preveri("Radio: privzete tri postaje, ustavljen", s.za_daljinec(t)["radio"] == {"on": False, "i": 0, "list": ["Val 202", "Radio Koper", "Prvi"]})
s.ukaz("radio", "play", t)
preveri("Radio: predvajaj zažene prvo postajo", s.radio.on and zagnani[-1][0] == "https://mp3.rtvslo.si/val202" and s.za_daljinec(t)["radio"]["on"])
s.ukaz("radio", "next", t)
preveri("Radio: naslednja ustavi staro in zažene novo", zagnani[0][1].ustavljen and zagnani[-1][0].endswith("rakp") and s.radio.i == 1)
preveri("Radio: izbrana postaja se shrani", A.AppNast(mapa)["radioI"] == 1 and A.Stanje(A.AppNast(mapa)).radio.i == 1)
s.ukaz("radio", 2, t)
preveri("Radio: izbira po številki", s.radio.i == 2 and zagnani[-1][0].endswith("ra1"))
s.ukaz("radio", 7, t); s.ukaz("radio", True, t)
preveri("Radio: napačna izbira se prezre", s.radio.i == 2 and len(zagnani) == 3)
zagnani[-1][1].konec = 1; d = s.korak(.1, t + 1)
preveri("Radio: izpad postaje se pokaže", s.radio.napaka == "ni povezave s postajo" and s.radio.on)
d = s.korak(.1, t + 20)
preveri("Radio: po 15 s poskusi znova", len(zagnani) == 4 and s.radio.p is zagnani[-1][1])
s.sprejmi({"speed": 80.0, "rpm": 2.5}, t + 21); s.ukaz("radio", "stop", t + 21)
preveri("Radio: ustavi deluje tudi med vožnjo", not s.radio.on and zagnani[-1][1].ustavljen)
s.radio.zazeni = lambda u: None; s.ukaz("radio", "play", t + 22)
preveri("Radio: brez predvajalnika javi in ostane ustavljen", not s.radio.on and "mpv" in s.sporocilo, s.sporocilo)
with open(os.path.join(mapa, "radio.json"), "w") as f:
    json.dump([{"n": "Moja", "u": "http://primer.si/tok"}, {"n": "Slaba", "u": "file:///etc/passwd"}, 5], f)
preveri("Radio: lastne postaje iz radio.json, samo http(s)", [x["n"] for x in A.Radio(mapa).postaje] == ["Moja"])

# 4e. varovanje ob parkiranju
mapa = tempfile.mkdtemp(); n = A.AppNast(mapa); s = A.Stanje(n); t = 9000.0; poslano = []; s.govor = lambda b, j: None
s.obvesti = lambda naslov, kljuc, b: (poslano.append((naslov, kljuc, b)) or bool(naslov and kljuc))
park = {"speed": 0.0, "rpm": 0.0, "engine": False, "handbrake": True, "odo": 187432.0}
tek(12, dict(park, motion=True))
preveri("Varovanje izklopljeno: gibanje se prezre", not s.varuje and poslano == [] and s.zgod.v == [])
n.nastavi("sentry", True); s.S["motion"] = False
tek(5, park)
preveri("Varovanje se vklopi po 10 s mirovanja z ročno zavoro in ugasnjenim motorjem", s.varuje)
tek(.3, dict(park, motion=True))
preveri("Gibanje: zgodovina, sporočilo, klic obvestila", len(s.zgod.v) == 1 and "zaznano gibanje" in s.zgod.v[0] and len(poslano) == 1 and "Smer" in s.sporocilo, (s.zgod.v, s.sporocilo))
tek(5, dict(park, motion=True))
preveri("Največ eno obvestilo na minuto", len(poslano) == 1)
tek(60, park); n.nastavi("ckey", "abc"); s.smer = "https://primer.si"; tek(.3, dict(park, motion=True))
preveri("Povezan telefon: obvestilo gre na Smer", len(poslano) == 2 and poslano[-1][:2] == ("https://primer.si", "abc") and "Smer" not in s.sporocilo, s.sporocilo)
tek(2, dict(park, engine=True))
preveri("Motor teče: varovanje ni vklopljeno", not s.varuje)
tek(2, dict(park, handbrake=False)); a1 = s.varuje; tek(12, dict(park, speed=20.0)); tek(3, park)
preveri("Brez ročne zavore ali takoj po vožnji ni vklopljeno", not a1 and not s.varuje)
s.varovanje_t = -1e9; s.ukaz("sentrytest", None, t)
preveri("Preizkus varovanja z daljinca", len(poslano) == 3 and "preizkus" in s.zgod.v[0])
preveri("Obvestilo brez naslova ali ključa se ne pošlje", A.poslji_obvestilo("", "x", "a") is False and A.poslji_obvestilo("http://x", "", "a") is False)

# 4f. samodejna posodobitev
mapa = tempfile.mkdtemp(); idx = os.path.join(mapa, "index.html"); py = os.path.join(mapa, "stevec_app.py")
stara_html = b"<html><script>const APPV='10.5';</script>" + b'<svg id="skinBack"></svg>' + b" " * 60000 + b"</html>"
nova_html = stara_html.replace(b"10.5", b"10.6")
stara_py = ('APPV = "%s"\n' % A.APPV).encode() + b"# stara\n" * 5000
nova_py = b'APPV = "A9.9"\nimport sys\n' + b"# nova\n" * 5000
open(idx, "wb").write(stara_html); open(py, "wb").write(stara_py)
streznik = {"/cluster/ver": b'{"ver":"10.5"}', "/cluster/app": stara_html}
P = A.Posodobitev("https://primer.si/", mapa, idx); klici = []
def prenesi(pot, cas=120):
    klici.append(pot)
    if pot not in streznik: raise OSError("404")
    return streznik[pot]
P.prenesi = prenesi; P.preizkus = lambda pot: True
preveri("Posodobitev: ista različica, nič se ne prenese", P.preveri(1000.0) is False and "/cluster/app" not in klici and open(idx, "rb").read() == stara_html)
preveri("Posodobitev: ne sprašuje pogosteje kot na 5 minut", P.preveri(1100.0) is False and klici.count("/cluster/ver") == 1)
streznik.update({"/cluster/ver": b'{"ver":"10.6"}', "/cluster/app": nova_html[:30000]})
preveri("Posodobitev: nepopolna podoba se zavrne", P.preveri(2000.0) is False and open(idx, "rb").read() == stara_html)
streznik["/cluster/app"] = nova_html
preveri("Posodobitev: nova podoba se zamenja, stara ostane kot rezerva", P.preveri(3000.0) is True and open(idx, "rb").read() == nova_html and open(idx + ".prejsnja", "rb").read() == stara_html)
P = A.Posodobitev("https://primer.si", mapa, idx); P.prenesi = prenesi; P.preizkus = lambda pot: False
streznik.update({"/cluster/appver": b'{"ver":"A9.9"}', "/cluster/apppy": nova_py})
preveri("Posodobitev: aplikacija, ki ne prestane poskusnega izrisa, se zavrne", P.preveri(1000.0) is False and open(py, "rb").read() == stara_py and not os.path.exists(os.path.join(mapa, "stevec_app_nova.py")))
P.preizkus = lambda pot: True; streznik["/cluster/apppy"] = b'APPV = "A9.9"\ndef (:\n' + b"#\n" * 20000
preveri("Posodobitev: aplikacija z napako v kodi se zavrne", P.preveri(2000.0) is False and open(py, "rb").read() == stara_py)
streznik["/cluster/apppy"] = nova_py.replace(b"A9.9", b"A9.8")
preveri("Posodobitev: napačna različica v datoteki se zavrne", P.preveri(3000.0) is False and open(py, "rb").read() == stara_py)
streznik["/cluster/apppy"] = nova_py
preveri("Posodobitev: veljavna aplikacija se zamenja, stara ostane", P.preveri(4000.0) is True and P.pripravljena == "A9.9" and open(py, "rb").read() == nova_py and open(py + ".prejsnja", "rb").read() == stara_py)
preveri("Posodobitev: brez naslova strežnika ne dela nič", A.Posodobitev("", mapa, idx).preveri(1e6) is False)
s = A.Stanje(A.AppNast(tempfile.mkdtemp())); s.posod = P; t = 10000.0
tek(5, {"speed": 70.0, "rpm": 2.5, "engine": True})
preveri("Posodobitev: med vožnjo se ne namesti, pokaže obvestilo", s.cas_za_posodobitev(t) is False and "A9.9" in s.sporocilo and len(s.zgod.v) == 1)
tek(20, {"speed": 0.0, "rpm": .8, "engine": True})
preveri("Posodobitev: 20 s mirovanja je premalo", s.cas_za_posodobitev(t) is False)
tek(15, {"speed": 0.0, "rpm": .8, "engine": True}); s.stran = "park"
preveri("Posodobitev: na odprti strani počaka", s.cas_za_posodobitev(t) is False)
s.stran = "drive"
preveri("Posodobitev: po 30 s mirovanja na števcu se namesti", s.cas_za_posodobitev(t) is True and len(s.zgod.v) == 1)
import subprocess
pr = A.Posodobitev("x", tempfile.mkdtemp())
preveri("Posodobitev: poskusni izris zavrne program, ki ne nariše slike", pr._preizkus(py) is False)

# 4g. navigacija in povezava s Smer
import math
lat0, lon0 = 45.5480, 13.7300; kk = math.cos(math.radians(lat0))
tk = lambda x, y: [lat0 + y / 110540.0, lon0 + x / (111320.0 * kk)]
pts = [(0, i * 50) for i in range(13)] + [(i * 50, 600) for i in range(1, 11)] + [(500, 600 + i * 50) for i in range(1, 9)]
pot = {"t": int(time.time() * 1000), "u": 1, "name": "Vanganel", "coords": [tk(x, y) for x, y in pts], "duration": 180,
       "steps": [{"at": 0, "t": "depart", "m": "", "txt": "Start"}, {"at": 600, "t": "turn", "m": "right", "txt": "Desno na Šmarsko"},
                 {"at": 1100, "t": "turn", "m": "slight left", "txt": "Levo"}, {"at": 1500, "t": "arrive", "m": "", "txt": "Cilj"}],
       "lim": [[0, 700, 50, 1], [0, 700, 30, 2], [700, 1500, 90, 1]], "cams": [[900, 90]]}
N = A.Navigacija()
preveri("Navigacija: napačna pot se zavrne", not N.nalozi({"coords": [[1, 2]]}) and not N.nalozi({"coords": [[1, "a"], [2, 3]]}) and not N.nalozi({"coords": [[95, 0], [0, 0]]}) and not N.nalozi([]))
preveri("Navigacija: pot se naloži, dolžina 1500 m", N.nalozi(pot) and abs(N.pot["cum"][-1] - 1500) < 8, N.pot and N.pot["cum"][-1])
g = lambda x, y, h=None: dict({"lat": tk(x, y)[0], "lon": tk(x, y)[1]}, **({"hdg": h} if h is not None else {}))
N.korak(.1, g(3, 380, 0), 48); d = N.podatki(1e9, 48, True)
preveri("Navigacija: lega na poti in naslednji zavoj", abs(N.rs - 380) < 3 and d["puscica"] == "desno" and d["do"] == "220 m" and d["ulica"] == "Desno na Šmarsko", (N.rs, d["puscica"], d["do"]))
preveri("Navigacija: velja omejitev z višjo prednostjo, radar v dosegu", d["omejitev"] == 30 and d["radar"] == (500, 90), (d["omejitev"], d["radar"]))
preveri("Navigacija: črta poti je obrnjena v smer vožnje", any(abs(x) < 6 and 200 < y < 240 for x, y in d["crta"]) and any(x > 100 and 200 < y < 240 for x, y in d["crta"]), d["crta"][:8])
N.korak(1.0, g(300, 602, 90), 62); d = N.podatki(1e9, 62, True)     # smer za prikaz se obrača mehko: po 1 s je že nova
preveri("Navigacija: po zavoju naslednji levo, omejitev 90", d["puscica"] == "levo" and d["do"] == "200 m" and d["omejitev"] == 90 and any(abs(x) < 4 and 180 < y < 220 for x, y in d["crta"]), (d["puscica"], d["do"], d["omejitev"]))
N.korak(.1, g(300, 760, 90), 62); d = N.podatki(1e9, 62, True)
preveri("Navigacija: 150 m od poti javi izven poti", d["izven"] is True)
N.korak(.1, g(300, 602, 90), 62); rs0 = N.rs
for i in range(10):
    N.korak(.1, None, 72.0)
d = N.podatki(1e9, 72, False)
preveri("Navigacija: brez GPS se lega oceni iz hitrosti (20 m v 1 s)", abs(N.rs - rs0 - 20) < 1 and d["ocena"] is True, N.rs - rs0)
N.korak(.1, g(500, 995, 0), 20); d = N.podatki(1e9, 20, True)
preveri("Navigacija: pred ciljem kaže cilj", d["puscica"] == "cilj" and d["ostanek"] == "0,0 km", (d["puscica"], d["ostanek"]))
preveri("Navigacija: ustavi", N.ustavi() and not N.ustavi() and N.podatki(1e9, 0, True)["pot"] is False)
# povezava s Smer (lažni strežnik)
mapa = tempfile.mkdtemp(); n = A.AppNast(mapa); s = A.Stanje(n); t = 20000.0
Z = A.Smer("https://primer.si/", s); streznik = {"pot": {"t": 0}, "par": {"wait": True}, "cmd": {"last": 0, "list": []}}; klici = []
def http(pot_, telo=None, cas=8):
    klici.append((pot_, telo))
    if pot_.startswith("/cluster?t="): return streznik["pot"]
    if pot_ == "/cluster/pair/wait": return streznik["par"]
    if pot_ == "/cluster/cmd/poll": return streznik["cmd"]
    if pot_ == "/cluster/state": return {"ok": True}
    raise OSError("ni interneta")
Z.http = http
Z.tik(t); d = s.korak(.1, t)
preveri("Smer: brez ključa pokaže kodo in čaka na telefon", len(Z.koda) == 6 and "KODA ZA SMER  " + Z.koda[:3] + " " + Z.koda[3:] == d["vrh"] and ("/cluster/pair/wait", {"code": Z.koda}) in klici and not any(k[0] == "/cluster/cmd/poll" for k in klici), d["vrh"])
streznik["par"] = {"key": "k" * 48}; t += 6; Z.tik(t); t += 1; Z.tik(t); d = s.korak(.1, t)
preveri("Smer: telefon povezan, ključ shranjen, koda izgine", A.AppNast(mapa)["ckey"] == "k" * 48 and s.koda_smer == "" and "KODA" not in d["vrh"] and "Smer" in s.zgod.v[0])
streznik["pot"] = pot; t += 6; Z.tik(t); d = s.korak(.1, t)
preveri("Smer: pot s telefona odpre navigacijo", s.stran == "nav" and s.nav.pot is not None and d["stran"]["nav"]["pot"] and "Vanganel" in s.sporocilo, s.stran)
klici.clear(); streznik["pot"] = {"t": pot["t"], "same": True}; t += 6; Z.tik(t)
preveri("Smer: vpraša samo po spremembi poti", any(k[0] == "/cluster?t=1" for k in klici), [k[0] for k in klici])
tek(1, {"speed": 60.0, "rpm": 2.5, "engine": True, "gps": g(3, 380, 0)})
preveri("Navigacija ostane med vožnjo, hitrost je na strani", s.stran == "nav" and d["stran"]["hitrost"] == 60 and d["stran"]["nav"]["do"] == "220 m", (s.stran, d["stran"].get("hitrost")))
r = A.Risar(1920, 720, {}); k = r.kosi(d)
preveri("Navigacija: stran se nariše", len(k) == 1 and k[0][2].size == (r.w, r.h))
preveri("Navigacija: nespremenjena slika se ne riše znova", r.kosi(d) == [])
_n1 = k[0][2]; _k2 = r.kosi(dict(d, rpm=d["rpm"] + .6)); _n2 = _k2[0][2] if _k2 else _n1
_okno = lambda im, cx: im.crop((int((cx - 124) * r.sx), int(239 * r.sy), int((cx + 124) * r.sx), int(487 * r.sy))).tobytes()
preveri("Navigacija: merilnika ostaneta vidna – premik kazalca obratov nariše novo sliko, hitrost in zemljevid ostaneta",
        len(_k2) == 1 and _okno(_n1, 1153) != _okno(_n2, 1153) and _okno(_n1, 346) == _okno(_n2, 346))
_d3 = dict(d, lamps=dict(d.get("lamps") or {}, olje=True)); _k3 = r.kosi(_d3)
preveri("Navigacija: lučka na desni se prižge tudi med navigacijo", len(_k3) == 1 and _k3[0][2].crop(r.lucka_okno["olje"]).tobytes() != _n2.crop(r.lucka_okno["olje"]).tobytes())
r.kosi(d)
for _tm in ("original",):
    _rt = A.naredi_risarja(1240, 400, {}, 1.0, _tm)
    if isinstance(_rt, A.RisarTema):
        _a = _rt.kosi(d); _b = _rt.kosi(d); _c = _rt.kosi(dict(d, speed=d["speed"] + 20, rpm=d["rpm"] + .8))
        preveri("Navigacija v temi %s: merilniki ostanejo, slika se obnovi ob spremembi" % _tm,
                _rt.nav_z_merilniki and len(_a) == 1 and _a[0][2].size == (_rt.w, _rt.h) and _b == [] and len(_c) == 1 and _c[0][2].tobytes() != _a[0][2].tobytes())
_rt = A.naredi_risarja(1240, 400, {}, 1.0, "original"); _mm = _rt._mehka_maska(400, 300, 40, 12)
preveri("Navigacija: zemljevid ima mehak rob (na robu prozoren, v sredini poln, vmes prehod)",
        _mm.getpixel((0, 150)) < 10 and _mm.getpixel((200, 150)) == 255 and 40 < _mm.getpixel((32, 150)) < 220, [_mm.getpixel((x, 150)) for x in (0, 32, 200)])
_mm = _rt._mehka_maska(400, 300, 40, 0, (1, 0, 1, 1))
preveri("Navigacija: rob na robu zaslona ostane poln", _mm.getpixel((200, 0)) > 245 and _mm.getpixel((0, 150)) < 10)
_s9 = A.Stanje(A.AppNast(tempfile.mkdtemp())); _s9.nast.nastavi("tema", "kamper")
_t1 = A.tema_za(_s9); _s9.ukaz("page", "nav", 1.0); _t2 = A.tema_za(_s9); _s9.ukaz("page", "drive", 2.0); _t3 = A.tema_za(_s9)
preveri("Navigacija samo na Original 1991: med navigacijo ta tema, potem spet izbrana", (_t1, _t2, _t3) == ("kamper", "original", "kamper"), (_t1, _t2, _t3))
# samodejni zemljevid med vožnjo (kot Waze): brez cilja, z GPS-om, enkrat na vožnjo
_s8 = A.Stanje(A.AppNast(tempfile.mkdtemp())); _t8 = [5000.0]
def _v8(sek, hit, gps=True):
    for i in range(int(sek / .5)):
        _t8[0] += .5; _s8.sprejmi(dict({"speed": hit, "rpm": 2.0, "engine": True}, **({"gps": g(3, 380, 0)} if gps else {})), _t8[0]); _s8.korak(.5, _t8[0])
_v8(5, 50); _p1 = _s8.stran; _v8(5, 50); _p2 = _s8.stran
preveri("Samodejni zemljevid: po nekaj sekundah vožnje z GPS-om se odpre, tudi brez cilja", (_p1, _p2) == ("drive", "nav"), (_p1, _p2))
_s8.ukaz("page", "drive", _t8[0]); _v8(20, 50)
preveri("Samodejni zemljevid: ko se vrneš na Vožnjo, se med isto vožnjo ne odpre znova", _s8.stran == "drive", _s8.stran)
_v8(130, 0); _v8(12, 50)
preveri("Samodejni zemljevid: po postanku (2 min) se ob naslednji vožnji spet odpre", _s8.stran == "nav", _s8.stran)
_s8 = A.Stanje(A.AppNast(tempfile.mkdtemp())); _v8(15, 50, gps=False)
preveri("Samodejni zemljevid: brez GPS-a se ne odpre", _s8.stran == "drive", _s8.stran)
_s8.ukaz("zemauto", False, _t8[0]); _v8(15, 50)
preveri("Samodejni zemljevid: izklopljen v nastavitvah", _s8.stran == "drive" and _s8.za_daljinec(_t8[0])["zemauto"] is False, _s8.stran)
streznik["cmd"] = {"last": 7, "list": [{"n": 6, "t": time.time() * 1000 - 300000, "cmd": "night", "arg": True}, {"n": 7, "t": time.time() * 1000, "cmd": "voice", "arg": True}]}
t += 3; Z.tik(t)
preveri("Smer: svež ukaz s telefona pride v vrsto, star se preskoči, števec ukazov se shrani", s.ukazi == [("voice", True)] and A.AppNast(mapa)["cmdN"] == 7, s.ukazi)
s.ukazi = []; t += 3; Z.tik(t)
preveri("Smer: isti ukaz se ne izvede dvakrat", s.ukazi == [])
streznik["pot"] = {"t": pot["t"] + 5, "stop": True}; t += 6; Z.tik(t)
preveri("Smer: konec navigacije vrne števec", s.stran == "drive" and s.nav.pot is None)
streznik["par"] = {"wait": True}; streznik["cmd"] = {"_403": True}; t += 3; Z.tik(t); t += 1; Z.tik(t)
preveri("Smer: neveljaven ključ se zavrže in koda se pokaže znova", n["ckey"] == "" and s.koda_smer == Z.koda, (n["ckey"][:5], s.koda_smer, [k[0] for k in klici[-4:]]))
Z.http = lambda *a, **k: (_ for _ in ()).throw(OSError("ni interneta")); t += 10; Z.tik(t); d = s.korak(.1, t)
preveri("Smer: brez interneta števec dela naprej", d["speed"] >= 0)
s2 = A.Stanje(A.AppNast(tempfile.mkdtemp())); s2.ukaz("page", "nav", 1.0); d = s2.korak(.1, 1.0)
preveri("Navigacija brez poti: stran pove, da poti ni", d["stran"]["nav"]["pot"] is False and r.stran_slika(d["stran"]).size == (r.w, r.h))
s2.sprejmi({"gps": {"lat": 45.5, "lon": 13.7, "spd": 0.0}, "speed": 0.0}, 2.0); s2.sprejmi({"gps": {"lat": 145.5, "lon": 13.7}}, 2.1)
preveri("GPS paket se sprejme, napačen zavrne", s2.O["gps"] == {"lat": 45.5, "lon": 13.7, "spd": 0.0})

# 4h. kamera
import numpy as np
class LazniVir:
    def __init__(self): self.dela = True; self.zaprt = False; self.i = 0
    def read(self):
        if not self.dela: return False, None
        self.i += 1; sl = np.zeros((480, 640, 3), np.uint8); sl[:, :, 1] = 90; sl[200:280, (self.i * 5) % 600:(self.i * 5) % 600 + 40] = (0, 0, 255)
        return True, sl
    def release(self): self.zaprt = True
s = A.Stanje(A.AppNast(tempfile.mkdtemp())); s.kamera.nit = False; vir = LazniVir(); s.kamera.odpri = lambda: vir; t = 30000.0
miza = {"speed": 0.0, "rpm": .8, "engine": True, "reverse": False, "left": False, "right": False}
tek(1, miza)
preveri("Kamera: brez sprožilca ostane števec in kamera ne bere", d["stran"] is None and vir.i == 0)
tek(.5, dict(miza, left=True, right=True))
preveri("Kamera: vse štiri utripalke (ali neznana stran smernika) ne odprejo kamere", d["stran"] is None and s.stran != "cam")
tek(.3, miza)
tek(.3, dict(miza, reverse=True, rearDistance=35.0)); s.kamera.korak(t); tek(.1, dict(miza, reverse=True, rearDistance=35.0))
c = d["stran"]["cam"]
preveri("Kamera: vzvratna prestava sama odpre kamero zadaj", s.stran == "cam" and c["zadaj"] and c["prestava"] == "R" and c["razdalja"] == "35 cm" and c["blizu"] and c["napaka"] == "" and d["stran"]["_slika"] is not None, c)
r = A.Risar(1920, 720, {}); k = r.kosi(d)
px = k[0][2].getpixel((int(r.w * .47), int(r.h * .3)))       # izbrana kamera je v srednji kartici
preveri("Kamera: sličica se nariše na stran", len(k) == 1 and px[1] > 60 and px[0] < 30, px)
preveri("Kamera: razporeditev kot v brskalniku – tri kartice z razdaljo na risbi ptičje perspektive", c["raz_cm"] == 35 and c["bes"]["ptica"].startswith("360°") and c["bes"]["manever"] == "Manevriranje")
preveri("Kamera: ista sličica se ne riše znova", r.kosi(d) == [])
s.kamera.korak(t); tek(.1, dict(miza, reverse=True, rearDistance=35.0))
preveri("Kamera: nova sličica se nariše", len(r.kosi(d)) == 1)
tek(.3, dict(miza, reverse=True, speed=6.0))
preveri("Kamera: med vzvratno vožnjo ostane odprta", s.stran == "cam")
tek(.3, miza)
preveri("Kamera: po vzvratni se vrne prejšnja stran", s.stran == "drive" and d["stran"] is None and len(r.kosi(d)) == 1)
s.stran = "nav"; tek(.3, dict(miza, speed=8.0, right=True))
preveri("Kamera: smernik pod 10 km/h odpre stransko kamero", s.stran == "cam" and d["stran"]["cam"]["pogled"] == "DESNO" and not d["stran"]["cam"]["zadaj"])
tek(.3, dict(miza, speed=8.0))
preveri("Kamera: po smerniku se vrne navigacija", s.stran == "nav")
tek(.3, dict(miza, speed=40.0, left=True))
preveri("Kamera: smernik nad 10 km/h je ne odpre", s.stran == "nav")
s.nast.nastavi("auto", False); tek(.3, dict(miza, reverse=True))
preveri("Kamera: izklopljen samodejni prikaz", s.stran == "nav")
s.ukaz("page", "cam", t); tek(.2, miza); s.kamera.korak(t); vir.dela = False; s.kamera.korak(t); tek(.2, miza)
preveri("Kamera: izguba signala se pokaže in zapiše", "NI SIGNALA" in d["stran"]["cam"]["napaka"] and vir.zaprt and "Izguba video signala" in s.zgod.v[0], d["stran"]["cam"]["napaka"])
preveri("Kamera: stran z napako se nariše", r.stran_slika(d["stran"], "A", "b").size == (r.w, r.h))
vir2 = LazniVir(); s.kamera.odpri = lambda: vir2; s.kamera.korak(t + 2); n1 = vir2.i; s.kamera.korak(t + 6); s.kamera.korak(t + 6.1)
preveri("Kamera: ponovni poskus šele po 5 s", n1 == 0 and vir2.i == 2, (n1, vir2.i))
preveri("Kamera: brez novih sličic 2 s javi zamrznjeno sliko", "ZAMRZNJENA" in s.kamera.stanje(t + 9)[2])
K = A.Kamera(); K.nit = False; K.odpri = lambda: None; K.korak(100.0)
preveri("Kamera: brez zajemnika NI VIDEA in brez slike", K.stanje(100.0) == (None, 0, "NI VIDEA"))
s3 = A.Stanje(A.AppNast(tempfile.mkdtemp())); s3.kamera.nit = False; s3.kamera.odpri = lambda: None; s3.ukaz("page", "cam", 1.0); d = s3.korak(.1, 1.0)
preveri("Kamera: stran brez zajemnika pove, kaj manjka", "NI VIDEA" in d["stran"]["cam"]["napaka"] and "opencv" in d["stran"]["cam"]["pomoc"] and r.stran_slika(d["stran"]).size == (r.w, r.h))

# 4i. dnevni računalnik po ponovnem zagonu
s = A.Stanje(A.AppNast(tempfile.mkdtemp())); t = 40000.0
for i in range(900):                                  # 90 s pri 72 km/h = 1,8 km; dnevni števec je že od prej na 300 km
    t += .1; s.sprejmi({"speed": 72.0, "rpm": 2.5, "fuel": .5, "temp": .5, "engine": True, "odo": 187000.0 + i * .002, "trip": 300.0 + i * .002}, t); d = s.korak(.1, t)
vrstice = set()
for i in range(12):
    t += 6; s.sprejmi({"speed": 72.0, "rpm": 2.5, "fuel": .5, "temp": .5, "odo": 187001.8, "trip": 301.8}, t); vrstice.add(s._info(t))
voz = [v for v in vrstice if v.startswith("Vožnja")]
preveri("Vrstica Vožnja kaže največjo hitrost te vožnje", len(voz) == 1 and "max 72 km/h" in voz[0] and "301,8 km" in voz[0], voz)

# 4j. manjkajoč podatek ne sme biti prikazan kot meritev
s = A.Stanje(A.AppNast(tempfile.mkdtemp())); t = 50000.0
tek(3, {"speed": 0.0, "rpm": .8, "engine": True})
r = A.Risar(1920, 720, {}); r._osnova(d, 0.0)
preveri("Brez tipala temperature in goriva kaže črtico, ne 40 °C in 0 km", d["temp_ni"] and d["fuel_ni"] and r._osn_kl[3] == "—" and r._osn_kl[4] == "—", r._osn_kl[3:5])
tek(1, {"speed": 0.0, "rpm": .8, "engine": True, "temp": .5, "fuel": .5}); r._osnova(d, 0.0)
preveri("S podatki kaže vrednosti", not d["temp_ni"] and r._osn_kl[3].endswith("°C") and r._osn_kl[4].endswith("km"), r._osn_kl[3:5])

# 4k. glasovni ukazi: povratno sporočilo mikrofona v kabini
s = A.Stanje(A.AppNast(tempfile.mkdtemp()))
s.sprejmi({"glas": {"kaj": "poslusam", "b": "camper"}}, 1.0); a1 = s.sporocilo
s.sprejmi({"glas": {"kaj": "ukaz", "b": "camper camera"}, "remote": {"cmd": "page", "arg": "cam"}}, 2.0); s.kamera.nit = False
for c_, a_ in s.ukazi: s.ukaz(c_, a_, 2.0)
s.sprejmi({"glas": "x"}, 3.0); s.sprejmi({"glas": {"b": 5}}, 3.0)
preveri("Glas: »Poslušam …«, nato izpis ukaza in izvedba", a1 == "Poslušam …" and "camper camera" in s.sporocilo and s.stran == "cam", (a1, s.sporocilo, s.stran))

# 4l. teme iz paketov slik
if A.mapa_teme("original"):
    n = A.AppNast(tempfile.mkdtemp()); s = A.Stanje(n)
    preveri("Tema: privzeta je glavna retro podoba, v seznamu so nameščene teme", s.za_daljinec(1.0)["theme"] == "retroskin" and ["original", "Original 1991"] in s.za_daljinec(1.0)["themes"])
    preveri("Tema: ukaz z daljinca jo zamenja in shrani", s.ukaz("theme", "original", 1.0) is True and A.AppNast(os.path.dirname(n.pot))["tema"] == "original" and s.za_daljinec(1.0)["theme"] == "original")
    preveri("Tema: ista tema še enkrat ne sestavlja podobe znova", s.ukaz("theme", "original", 1.0) is False)
    preveri("Tema: neznana ali nevarna oznaka se zavrne", s.ukaz("theme", "../../etc", 1.0) is False and s.ukaz("theme", "nimam", 1.0) is False and n["tema"] == "original" and A.mapa_teme(5) is None)
    s.sprejmi({"speed": 50.0, "rpm": 2.0}, 2.0); s.korak(.1, 2.0)
    _r = A.RisarTema(1920, 720, {}, 1.0, A.mapa_teme("globina")); _s = A.Stanje(); _s.sprejmi({"speed": 60, "volt": 14.1}, 1.0); _d = _s.korak(.03, 1.1)
    _i = _r.narisi(_d, 0.0)
    preveri("Tema Globina 3D: slika prave velikosti, vsak kazalec ima senco, napetost pride do napisa", _i.size == (_r.w, _r.h) and all(k.get("senca") for k in _r.kaz) and len(_r.kaz) == 4 and _r._besedila(_d)["volt_v"].startswith("14"))
    # raztegnjen zaslon (Tovis): konica kazalca mora biti na istem mestu risbe kot na neraztegnjenem
    def _konica(risar, k_):
        z_ = [q for g_ in risar.kaz for q in (g_["clani"] if g_["vrsta"] == "skupina" else [g_]) if q["kljuc"] == k_ and q["vrsta"] == "kazalec"][0]; f_ = math.radians(risar._stanje_dela(z_, {k_: z_["deli"] * .9}) - z_["ref"]); v_ = [((w_ - z_["p"][0]), (h_ - z_["p"][1])) for w_ in (0, z_["im"].size[0]) for h_ in (0, z_["im"].size[1])]
        x_, y_ = sum(a_[0] for a_ in v_) / 4, sum(a_[1] for a_ in v_) / 4
        return ((x_ * math.cos(f_) - y_ * math.sin(f_)) / risar.kx, (x_ * math.sin(f_) + y_ * math.cos(f_)) * risar.raz_k / risar.ky)
    for _t in ("retroskin", "original", "kamper", "globina"):
        _a, _b = [_konica(A.RisarTema(*v_, 1.0, A.mapa_teme(_t)), "speed") for v_ in ((1920, 620, {}), (1920, 1080, {"tovis": True}))]
        preveri("Tema %s: kazalec na raztegnjenem zaslonu kaže na isto črtico" % _t, math.dist(_a, _b) < 3, (_a, _b))
    preveri("Tema: med vožnjo se ne menja", s.ukaz("theme", "retroskin", 2.0) is False and n["tema"] == "original")
    r = A.naredi_risarja(1920, 720, {}, 1.0, "original")
    preveri("Tema: risar iz paketa, slika čez cel zaslon 1920 x 720", isinstance(r, A.RisarTema) and (r.w, r.h) == (1920, 720) and r.y0 == 0, (r.w, r.h, r.y0))
    st = {"speed": 90.0, "rpm": 2.5, "fuel": .5, "temp": .5, "odo": 187432, "trip": 57.3, "lamps": {"olje": True}, "info": "x"}
    im = r.narisi(st, 0.0); z0 = r.zaplate(st, 0.0)
    preveri("Tema: cela slika in nato nič za risati, ko vse miruje", im.size == (r.w, r.h) and z0 == [])
    z1 = r.zaplate(dict(st, speed=91.0), 0.0)
    preveri("Tema: premik kazalca nariše samo območje tega merilnika", len(z1) == 1 and z1[0][2].size[0] < r.w // 2)
    polna = r.narisi(dict(st, speed=91.0), 0.0).crop((z1[0][0], z1[0][1], z1[0][0] + z1[0][2].size[0], z1[0][1] + z1[0][2].size[1]))
    preveri("Tema: zaplata je enaka celi sliki", list(polna.getdata()) == list(z1[0][2].getdata()))
    a_ = r.narisi(dict(st, lamps={}), 0.0); b_ = r.narisi(dict(st, lamps={"olje": True}), 0.0)
    preveri("Tema: lučka spremeni sliko, tema ima vseh 14 lučk", a_.tobytes() != b_.tobytes() and len(r.lucka_kos) == 14)
    s.stran = "park"; d = s.korak(.1, 3.0)
    preveri("Tema: strani (kamp …) delujejo tudi v temi", r.kosi(d)[0][2].size == (r.w, r.h))
    # vse teme: cela slika, zaplate enake celi sliki, mirovanje brez risanja, manjkajoči podatki, robne vrednosti
    for tema_ in ("original", "vfd", "minimal", "center", "arcs"):
        rt = A.naredi_risarja(1920, 720, {}, 1.0, tema_)
        st = {"speed": 90.0, "rpm": 2.5, "fuel": .5, "temp": .5, "odo": 187432, "trip": 57.3, "lamps": {"olje": True}, "info": "x", "tOut": 6.2, "egt": 310, "pot_max": 97, "pot_sek": 3725}
        rt.narisi(st, 0.0)
        preveri("Tema %s: paket se naloži, mirovanje ne riše nič" % tema_, isinstance(rt, A.RisarTema) and rt.zaplate(st, 0.0) == [])
        sest = rt.narisi(st, 0.0).copy()
        st2 = dict(st, speed=137.0, rpm=3.3)                    # hitrost in obrati: samo deli slike
        zz = rt.zaplate(st2, 0.0)
        for x, y, k in zz:
            sest.paste(k, (x, y))
        preveri("Tema %s: hitrost in obrati narišeta samo dele slike, ti jo sestavijo v pravo celoto" % tema_,
                bool(zz) and sest.tobytes() == rt.narisi(st2, 0.0).tobytes() and sum(k.size[0] * k.size[1] for _, _, k in zz) < rt.w * rt.h * .6, [k.size for _, _, k in zz])
        st3 = dict(st2, temp=.7, fuel=.3)                       # temperatura in gorivo (lahko se sestavi cela podoba)
        for x, y, k in rt.zaplate(st3, 0.0):
            sest.paste(k, (x, y))
        preveri("Tema %s: tudi po spremembi temperature in goriva je slika enaka na novo narisani" % tema_, sest.tobytes() == A.naredi_risarja(1920, 720, {}, 1.0, tema_).narisi(st3, 0.0).tobytes())
        try:
            for skr in (dict(st, speed=0, rpm=0, fuel=0, temp=0), dict(st, speed=999, rpm=99, fuel=5, temp=5, odo=99999999), dict(st, temp_ni=True, fuel_ni=True, tOut=None, egt=None, info="š" * 80)):
                rt.narisi(skr, 0.0); rt.zaplate(skr, 0.0)
            preveri("Tema %s: robne vrednosti in manjkajoči podatki ne podrejo izrisa" % tema_, True)
        except Exception as e:
            preveri("Tema %s: robne vrednosti in manjkajoči podatki ne podrejo izrisa" % tema_, False, repr(e))
    rt = A.naredi_risarja(1920, 720, {}, 1.0, "center")
    b = rt._besedila({"odo": 187432, "trip": 57.3, "pot_max": 97.4, "pot_sek": 3725, "tOut": 6.2, "egt": None, "fuel": .3, "temp": .7, "info": "a" * 40})
    preveri("Tema: besedila (kilometri s piko, max, čas, zunaj, EGT brez podatka, skrajšan info)",
            (b["odo_t"], b["max"], b["cas"], b["zunaj"], b["egt"], b["temp_v"], b["gorivo_v"], len(b["info34"])) == ("187.432 km", "97 km/h", "1:02 h", "Zunaj 6,2 °C", "EGT —", "110", "30", 34), b)
    sl_, en_ = A.naredi_risarja(1920, 720, {}, 1.0, "center", "sl"), A.naredi_risarja(1920, 720, {}, 1.0, "center", "en")
    preveri("Tema: angleščina ima svoje ozadje z angleškimi napisi (center, arcs)", sl_.bg.tobytes() != en_.bg.tobytes()
            and A.naredi_risarja(1920, 720, {}, 1.0, "arcs", "en").bg.tobytes() != A.naredi_risarja(1920, 720, {}, 1.0, "arcs").bg.tobytes())
    s.S["speed"] = 0.0; s.nast.nastavi("tema", "center"); s.nast.nastavi("lang", "sl")
    preveri("Tema: menjava jezika sestavi podobo znova, isti jezik ne", s.ukaz("lang", "en", 9.0) is True and s.ukaz("lang", "en", 9.0) is False)
    d = s.korak(.1, 9.1)
    b = en_._besedila(dict(d, odo=187432, trip=57.3))
    preveri("Tema: angleško decimalna pika in vejica za tisočice, napisi prevedeni", (b["odo_t"], b["trip_km"], b["trip"]) == ("187,432 km", "57.3 km", "trip 57.3 km") and b["zunaj"].startswith("Outside"), b)
    s.ukaz("lang", "sl", 9.2); s.korak(.1, 9.3)
    preveri("Tema: slovensko spet vejica", A.fmt(57.3) == "57,3")
    # zaslonski pomnilnik (hiter zagon brez pygame): 32 in 16 bitov, dolžina vrstice daljša od slike, obrezovanje ob robu
    import tempfile as _tf
    from PIL import Image as _I
    for bpp_, vrsta_ in ((32, 100 * 4 + 16), (16, 100 * 2 + 8)):
        fb_pot = os.path.join(_tf.mkdtemp(), "fb")
        open(fb_pot, "wb").write(b"\x55" * (vrsta_ * 40))
        z_ = A.ZaslonFB(fb_pot, (100, 40, bpp_, vrsta_, 16))
        z_.crno()
        z_.narisi(10, 5, _I.new("RGB", (3, 2), (255, 128, 8)))
        z_.narisi(98, 38, _I.new("RGB", (10, 10), (0, 255, 0)))        # sega čez rob: obreže se
        z_.narisi(-5, -5, _I.new("RGB", (6, 6), (0, 0, 255)))
        z_.narisi(0, 20, _I.new("RGB", (100, 1), (255, 255, 255)))
        z_.zapri()
        d_ = open(fb_pot, "rb").read()
        pika = lambda x, y: d_[y * vrsta_ + x * bpp_ // 8:y * vrsta_ + (x + 1) * bpp_ // 8]
        prav = {32: (bytes([8, 128, 255, 0]), bytes([0, 255, 0, 0]), bytes([255, 0, 0, 0])), 16: (bytes([0x01, 0xFC]), bytes([0xE0, 0x07]), bytes([0x1F, 0x00]))}[bpp_]
        preveri("Zaslonski pomnilnik %d bitov: barve, lega, obrezovanje, nič izven slike" % bpp_,
                (pika(10, 5), pika(12, 6), pika(99, 39), pika(0, 0)) == (prav[0], prav[0], prav[1], prav[2]) and pika(13, 5) == bytes(bpp_ // 8) and pika(1, 1) == bytes(bpp_ // 8)
                and pika(50, 20)[:2] == bytes([255, 255]) and d_[5 * vrsta_ + 100 * bpp_ // 8:6 * vrsta_] == bytes(vrsta_ - 100 * bpp_ // 8) and len(d_) == vrsta_ * 40, (pika(10, 5), pika(99, 39), pika(0, 0)))
    try:
        A.ZaslonFB(fb_pot, (100, 40, 24, 300, 16)); preveri("Zaslonski pomnilnik: nepodprta globina se zavrne", False)
    except OSError:
        preveri("Zaslonski pomnilnik: nepodprta globina se zavrne", True)
    class _Z:                                                  # nadomestni zaslon za uvodni video
        def __init__(self): self.k = []
        def narisi(self, x, y, im): self.k.append((x, y, im.size, im.getpixel((0, 10)), im.getpixel((im.size[0] // 2, im.size[1] // 2))))
        def pokazi(self, o=None): pass
        def konec_zahtevan(self): return False
    z_ = _Z(); t_ = time.time()
    nn = A.predvajaj_uvod(z_, 1920, 1080, {"tovis": True}, None, 1.0, 8.0)
    preveri("Uvodni video: teče po uri (4 s pri hitrosti 8 = 0,5 s), v polju števca 290 × 85 mm, z mehkim robom",
            nn >= 3 and .4 < time.time() - t_ < .9 and z_.k[0][2] == (1386, 304) and z_.k[0][0] == 45 and z_.k[-1][3] == (0, 0, 0) and sum(z_.k[-1][4]) > 60, (nn, time.time() - t_, z_.k[0][:3], z_.k[-1][3:]))
    class _V:
        def vozi(self, t): return True
    preveri("Uvodni video: med vožnjo se ne predvaja", A.predvajaj_uvod(_Z(), 1920, 1080, {}, _V(), 1.0) == 0)
    preveri("Tema: seznam tem na daljincu ima vseh deset", [x[0] for x in s.za_daljinec(1.0)["themes"]] == ["retroskin", "original", "vfd", "minimal", "center", "arcs", "lok", "trak", "kamper", "globina"], s.za_daljinec(1.0)["themes"])
    preveri("Tema: nočni način in pokvarjen paket", A.naredi_risarja(800, 480, {}, .55, "original").w == 800 and type(A.naredi_risarja(800, 480, {}, 1.0, "nimam")) is A.Risar)

# 5. izris: lega, zaplate, nočni način
preveri("Lega v načinu TOVIS", [round(v, 1) for v in A.polje(1920, 1080, {"tovis": True})] == [0.0, 32.2, 1476.9, 303.7])
preveri("Zaslon 12,3\": polna širina", [round(v, 1) for v in A.polje(1920, 720, {})] == [0.0, 0.0, 1920.0, 720.0] and [round(v, 1) for v in A.polje(1920, 1080, {})] == [0.0, 230.3, 1920.0, 619.4])
# 4m. milje: prikaz, skala, vnos stanja, navigacija; meritve ostanejo v kilometrih
_n = A.AppNast(tempfile.mkdtemp()); _s = A.Stanje(_n); _km = {"speed": 96.56, "rpm": 2.0, "fuel": .5, "temp": .5, "odo": 160934.41, "trip": 16.0934}
preveri("Enote: privzeto kilometri", _n["enota"] == "km" and _s.za_daljinec(1.0)["unit"] == "km")
_s.sprejmi(dict(_km, speed=0.0), 1.0); preveri("Enote: ukaz unit zahteva novo podobo in se shrani", _s.ukaz("unit", "mi", 1.0) is True and A.AppNast(os.path.dirname(_n.pot))["enota"] == "mi" and _s.ukaz("unit", "mi", 1.0) is False)
_s.sprejmi(_km, 2.0); preveri("Enote: med vožnjo se ne menjajo, napačna vrednost se zavrne", _s.ukaz("unit", "km", 2.0) is False and _n["enota"] == "mi" and _s.ukaz("unit", "ft", 20.0) is False)
_d = _s.korak(.03, 2.0); _d["speed"] = 96.56; _d["pot_max"] = 96.56
for _t, _ in A.TEME:
    for _v in ((1920, 720), (1920, 620)):
        _r = A.naredi_risarja(*_v, {}, 1.0, _t); _z = [q for g_ in _r.kaz for q in (g_["clani"] if g_["vrsta"] == "skupina" else [g_]) if q["kljuc"] == "speed"]
        _del = [_r._stanje_dela(q, _d) for q in _z]; _dig = [v for q, v in zip(_z, _del) if q["vrsta"] in ("stevilka", "celice")]
        A.nastavi_enote("km"); _rk = A.naredi_risarja(*_v, {}, 1.0, _t); _zk = [q for g_ in _rk.kaz for q in (g_["clani"] if g_["vrsta"] == "skupina" else [g_]) if q["kljuc"] == "speed"]
        _120 = [_rk._stanje_dela(q, {"speed": 120.0}) for q in _zk]; A.nastavi_enote("mi")
        preveri("Milje, tema %s %d: ozadje in številke v mph" % (_t, _v[1]), isinstance(_r, A.RisarTema) and all(v == 60 for v in _dig) and _r.bg.tobytes() != _rk.bg.tobytes())
        if _t not in ("kamper", "lok"):                        # 60 mph stoji na isti črtici kot 120 km/h
            preveri("Milje, tema %s %d: kazalec 60 mph na pravi črtici" % (_t, _v[1]), all(abs(a - b) < .2 for q, a, b in zip(_z, _del, _120) if q["vrsta"] not in ("stevilka", "celice")), (_del, _120))
_b = A.naredi_risarja(1920, 720, {}, 1.0, "center")._besedila(_d)
preveri("Milje: števec, dnevni, največja hitrost", _b["odo_t"].endswith(" mi") and _b["odo_s"].replace(".", "").replace(",", "") == "100000" and _b["trip_km"] == "10,0 mi" and _b["max"] == "60 mph", _b)
preveri("Milje: britanske omejitve hitrosti", [A.omejitev(v) for v in (48, 48.28, 64, 80.47, 113, 50)] == [30, 30, 40, 50, 70, 31])
preveri("Milje: poraba v mpg", A.poraba_b(9.6) == "29 mpg", A.poraba_b(9.6))
A.nastavi_enote("km"); _s.nast.nastavi("enota", "km")
for _t, _ in A.TEME:                                         # cel zaslon: brez črnih robov, krog merilnika ostane krog
    _r = A.naredi_risarja(1920, 720, {}, 1.0, _t)
    _slika = os.path.isfile(os.path.join(A.mapa_teme(_t), "cel", "tema.json"))
    _kz = [q for g_ in _r.kaz for q in (g_["clani"] if g_["vrsta"] == "skupina" else [g_]) if q["vrsta"] == "kazalec" and q["kljuc"] in ("speed", "rpm")]
    preveri("Cel zaslon, tema %s: brez robov%s" % (_t, ", okrogli merilniki" if _slika else ""), (_r.x0, _r.y0, _r.w, _r.h) == (0, 0, 1920, 720) and (not _slika or all(abs(q["raz"] - 1) < .01 for q in _kz)))
r = A.Risar(1920, 720, {}); st = {"speed": 62, "rpm": 2.4, "fuel": .7, "temp": .5, "odo": 187432, "trip": 12.3, "lamps": {"poz": True}, "info": "x", "vrh": "DALJINEC PIN 1234"}
cela = r.narisi(st, 0.0); r2 = A.Risar(1920, 720, {}); acc = None
for sp in (0, 10, 35, 62):
    for x, y, im in r2.zaplate(dict(st, speed=sp), 0.0):
        if acc is None: acc = im.copy()
        else: acc.paste(im, (x, y))
preveri("Delni izris da isto sliko kot celoten", ImageChops.difference(acc, cela).getbbox() is None)
preveri("Ko kazalci mirujejo, se ne riše nič", r2.zaplate(dict(st, speed=62), 0.0) == [])
noc = A.Risar(1920, 720, {}, .55).narisi(st, 0.0)
a, b = sum(ImageStat.Stat(cela).mean), sum(ImageStat.Stat(noc).mean)
preveri("Nočni način je temnejši (okoli 55 %)", .45 < b / a < .65, round(b / a, 2))

# 6. zanka zaslona z nadomestkom pygame + ukaz z daljinca med tekom
poslano = []
def poslusaj(stanje, ustavi, izhod=None):
    t0 = time.time(); dal = False
    while not ustavi.is_set():
        stanje.sprejmi({"speed": 0.0 if time.time() - t0 < .15 else 60 + 40 * ((time.time() - t0) % 1), "rpm": 2.0, "fuel": .5, "temp": .4, "odo": 1234, "trip": 1.0, "lamps": {"smer": True}})
        if not dal and time.time() - t0 > .1:
            dal = True; stanje.sprejmi({"remote": {"cmd": "night", "arg": True}})
        try: poslano.append(izhod.get_nowait())
        except queue.Empty: pass
        time.sleep(.005)
A.poslusaj = poslusaj
os.environ["DISPLAY"] = ":0"
A.HERE = tempfile.mkdtemp()
import shutil
shutil.copy(os.path.join(TU, "..", "dashboard", "index.html"), A.HERE); shutil.copy(os.path.join(TU, "splash.png"), A.HERE)
try:
    A.tek_zaslon(); err = ""
except Exception:
    import traceback; err = traceback.format_exc()
preveri("Zanka zaslona teče in se konča s tipko Q", err == "", err[-500:])
preveri("Prva slika cela, potem samo spremenjeni deli", LOG["flips"] >= 3 and LOG["updates"] > 5, LOG)
preveri("Ukaz z daljinca med tekom: stanje poslano nazaj, nočni način shranjen", any(p.get("state", {}).get("night") is True for p in poslano) and A.AppNast(A.HERE)["night"] is True)
preveri("Slike so shranjene za hitrejši naslednji zagon", os.path.exists(os.path.join(A.HERE, "app_slike", "znak.txt")))

# doseg iz vpisane prostornine rezervoarja (privzeto 70 l)
_d = lambda tank: A.RisarTema.vrednost("doseg", {"fuel": .5, "cons": 10, "tank": tank})
preveri("Doseg: brez vpisane prostornine računa s 70 l", A.REZERVOAR == 70 and _d(None) == 350 and _d(0) == 350, (_d(None), _d(0)))
preveri("Doseg: z vpisano prostornino računa iz nje", _d(80) == 400 and _d(60) == 300, (_d(80), _d(60)))
_s = A.Stanje(); _s.sprejmi({"tank": 80}); _a = _s.S.get("tank"); _s.sprejmi({"tank": 999})
preveri("Prostornina z mostu se sprejme, nesmiselna se preskoči", _a == 80 and _s.S.get("tank") == 80, (_a, _s.S.get("tank")))

# krmilnik ventilatorjev je dodatek: kdor ga nima (plošča V1), ne dobi opozorila
_s = A.Stanje(A.AppNast(tempfile.mkdtemp()))
_c = {"c": 80, "h": 80, "lvl": 1, "f1": 0, "f2": 0, "m1": 0, "m2": 0, "fu1": 1, "fu2": 1, "r1": 0, "r2": 0, "ok": 0}
_al = lambda t_: " | ".join(_s._alarmi(t_, True)) if hasattr(_s, "_alarmi") else None
def _tek(t_, ok):
    _s.sprejmi({"rpm": 1.0, "engine": True, "speed": 0, "volt": 14.0, "cool": dict(_c, ok=ok)}, t_); return _s.korak(.2, t_)
_d = _tek(5.0, 0); _d = _tek(5.2, 0)
preveri("Brez krmilnika ventilatorjev ni opozorila", "Krmilnik" not in (_d.get("alarm") or ""), _d.get("alarm"))
_d = _tek(5.4, 1); _d = _tek(5.6, 0); _d = _tek(5.8, 0)
preveri("Ko je krmilnik enkrat delal in utihne, opozorilo pride", "Krmilnik" in (_d.get("alarm") or "") and _s.nast["hlajenje"] is True, _d.get("alarm"))

# obrati iz tresljajev (ESP32 brez žice W)
_s = A.Stanje(A.AppNast(tempfile.mkdtemp())); _s.ukaz("page", "service", 1.0)
_s.sprejmi({"rpm": .84, "rpmEst": True, "vib": {"hz": 28.0, "q": .91, "a": .0123}, "speed": 0}, 5.0); _d = _s.korak(.2, 5.0)
_vr = dict((x[0], x[1]) for x in _d["stran"]["kartice"][0][1] if len(x) == 2)
preveri("Servis: obrati iz tresljajev so označeni kot ocena, vidna je surova meritev", _vr.get("Obrati") == "840 /min (ocena)" and _vr.get("Tresljaji motorja") == "28,0 Hz · 12,3 mg · 91 %", _vr)
_s.sprejmi({"rpm": .84, "rpmEst": False}, 5.2); _d = _s.korak(.2, 5.2)
preveri("Servis: s pravim signalom W oznake ocene ni", dict((x[0], x[1]) for x in _d["stran"]["kartice"][0][1] if len(x) == 2).get("Obrati") == "840 /min")
_s.sprejmi({"vib": {"hz": 999}}, 5.3)
preveri("Nesmiselna meritev tresljajev se preskoči", _s.O["vib"]["hz"] == 28.0)

# zemljevid na strani NAVIGACIJA
import zemljevid as ZM
_tx, _ty = (int(v) for v in ZM.v_enote(45.5469, 13.7294)); _e = ZM.v_enote(45.5469, 13.7294)
A.ZEM().plo[(_tx, _ty)] = {"voda": [], "zeleno": [], "stavbe": [], "ceste": [((_e[0] - .01, _e[1] - .3, _e[0] + .01, _e[1] + .3), 0, 11.0, [(_e[0], _e[1] + .3), (_e[0], _e[1] - .3)])]}
A.ZEM().verzija += 1
_s = A.Stanje(A.AppNast(tempfile.mkdtemp())); _s.ukaz("page", "nav", 1.0)
_s.sprejmi({"gps": {"lat": 45.5469, "lon": 13.7294, "hdg": 0, "spd": 0, "t": 1}}, 5.0); _d = _s.korak(.2, 5.0)
_r = A.Risar(1280, 480, {}); _im = _r.stran_slika(_d["stran"])
_pk = [_im.getpixel((x, int(_im.size[1] * .6))) for x in range(_im.size[0] // 3, _im.size[0] * 2 // 3)]
preveri("Navigacija brez poti: zemljevid okoli lege z GPS-a (cesta naprej je narisana)", _d["stran"]["nav"]["lega"] is not None and any(abs(c[0] - 195) < 30 and abs(c[2] - 34) < 40 for c in _pk), _d["stran"]["nav"])
_v0 = _d["stran"]["zem"]; A.ZEM().verzija += 1; _d = _s.korak(.3, 5.3)
preveri("Nova ploščica sproži novo sliko strani", _d["stran"]["zem"] != _v0, (_v0, _d["stran"]["zem"]))
A.ZEM().stanje = "brez"; _a = _s.korak(.2, 9.0)["stran"]["zem"]; _b = _s.korak(.2, 13.0)["stran"]["zem"]
A.ZEM().stanje = "ok"; _c = _s.korak(.2, 14.0)["stran"]["zem"]; _e2 = _s.korak(.2, 30.0)["stran"]["zem"]
preveri("Dokler zemljevida ni, stran sama poskuša znova (tudi ko vozilo stoji); ko je, se ne riše po nepotrebnem", _a != _b and _c == _e2, (_a, _b, _c, _e2))
N2 = A.Navigacija(); N2.nalozi(pot); N2.korak(.2, g(3, 100, 0), 36); a0 = N2.rs_p; N2.korak(.2, g(3, 100, 0), 36); N2.korak(.2, g(3, 100, 0), 36)
preveri("Med dvema legama GPS-a vozilo na sliki teče naprej s svojo hitrostjo", 3.5 < N2.rs_p - a0 < 4.5 and abs(N2.rs - a0) < .5, (a0, N2.rs_p, N2.rs))
for _ in range(30): N2.korak(.2, g(3, 100, 0), 36)
preveri("Brez nove lege se tek naprej ustavi po 2 s", abs(N2.rs_p - a0 - 20) < .6, N2.rs_p - a0)
N2.korak(.2, g(3, 100, 77), 0); h0 = N2.hdg_p; N2.korak(.2, dict(g(3, 100, 200), t=2), 0)
preveri("Med stanjem se zemljevid ne vrti s smerjo GPS-a", N2.hdg_p == h0, (h0, N2.hdg_p))

# zunanja temperatura: toplota motorja med stanjem ne dvigne prikaza
_z = A.Stanje()
_z.sprejmi({"tOut": 10.0, "speed": 0}, 0)
_z.sprejmi({"tOut": 25.0, "speed": 0, "engine": True}, 10)
preveri("Zunaj: med stanjem z motorjem višja temperatura ne pride na prikaz", _z.S["tOut"] == 10.0, _z.S["tOut"])
_z.sprejmi({"tOut": 8.0, "speed": 0}, 20)
preveri("Zunaj: nižja temperatura se pokaže takoj", _z.S["tOut"] == 8.0, _z.S["tOut"])
_z.sprejmi({"tOut": 12.0, "speed": 50}, 30)
_z.sprejmi({"tOut": 12.0, "speed": 50}, 60)
preveri("Zunaj: po 30 s vožnje še stara vrednost", _z.S["tOut"] == 8.0, _z.S["tOut"])
_z.sprejmi({"tOut": 12.0, "speed": 50}, 95)
preveri("Zunaj: po minuti vožnje nad 30 km/h nova vrednost", _z.S["tOut"] == 12.0, _z.S["tOut"])
_z.sprejmi({"tOut": 20.0, "speed": 0, "engine": False}, 100)
_z.sprejmi({"tOut": 20.0, "speed": 0, "engine": False}, 1950)
preveri("Zunaj: po pol ure mirovanja z ugasnjenim motorjem nova vrednost", _z.S["tOut"] == 20.0, _z.S["tOut"])

print("\n%d od %d preverb uspešnih" % (sum(izidi), len(izidi)))
sys.exit(0 if all(izidi) else 1)
