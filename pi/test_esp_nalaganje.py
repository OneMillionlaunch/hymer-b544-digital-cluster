"""Preverbe nalaganja programa na ESP32 s Pi-ja (esp_nalaganje.py) in odločanja v mostu. Brez strojne opreme.
Zagon:  python3 test_esp_nalaganje.py"""
import asyncio, os, shutil, sys, tempfile, types
import esp_nalaganje as E

ok = [0, 0]
def preveri(ime, p, info=""):
    ok[0] += 1; ok[1] += bool(p); print(("OK      " if p else "NAPAKA  ") + ime + (("  – " + str(info)) if info != "" else ""))

m = tempfile.mkdtemp()
E.MAPA = os.path.join(m, "esp32"); os.makedirs(E.MAPA)
E.NOV_BIN = os.path.join(E.MAPA, "hymer_esp32_v56e.bin"); E.STAR_BIN = os.path.join(E.MAPA, "nalozen.bin")
E.STANJE = os.path.join(E.MAPA, "stanje.json")
klici = []
class R:
    def __init__(self, rc, out=b""): self.returncode = rc; self.stdout = out
USPEH = {"baud": None}
def lazni_run(ukaz, **k):
    klici.append(list(ukaz))
    if ukaz[0] == "pinctrl":
        return R(0)
    baud = ukaz[ukaz.index("--baud") + 1]
    return R(0 if USPEH["baud"] in (None, baud) else 2, b"A fatal error occurred")
E.subprocess = types.SimpleNamespace(run=lazni_run, PIPE=-1, STDOUT=-2, SubprocessError=Exception)
E.time = types.SimpleNamespace(sleep=lambda s: None)
def zapisi(pot, b):
    with open(pot, "wb") as f: f.write(b)

# --- odločanje ---
st = E.Stanje()
preveri("brez datoteke: nič", E.kaj_narediti(st, True, 999) == (None, None))
zapisi(E.NOV_BIN, b"\xe9nov program")
h = E.sha(E.NOV_BIN)
preveri("nov program, kontakt, stoji: nalozi", E.kaj_narediti(st, True, 200) == ("nalozi", h))
preveri("vozi (stoji premalo): počaka", E.kaj_narediti(st, True, 30) == (None, None))
preveri("brez kontakta: počaka", E.kaj_narediti(st, False, 999) == (None, None))
preveri("neznan kontakt: počaka", E.kaj_narediti(st, None, 999) == (None, None))
st.d["nalozen"] = h
preveri("že naložen: nič", E.kaj_narediti(st, True, 999) == (None, None))
st.d.update(nalozen=None, zavrnjen=h)
preveri("zavrnjen: ne poskuša znova", E.kaj_narediti(st, True, 999) == (None, None))
st.d.update(zavrnjen=None, vTeku="abc")
preveri("prekinjeno: popravi pri neznanem kontaktu", E.kaj_narediti(st, None, 0) == ("popravi", "abc"))
preveri("prekinjeno: ne brez kontakta", E.kaj_narediti(st, False, 999) == (None, None))
st.d["vTeku"] = None; st.shrani()
st2 = E.Stanje()
preveri("stanje se shrani in prebere", st2.d == {"nalozen": None, "vTeku": None, "zavrnjen": None}, st2.d)
zapisi(E.STANJE, b"{pokvarjeno")
preveri("pokvarjeno stanje: privzeto", E.Stanje().d["nalozen"] is None)

# --- zapis z esptool ---
klici.clear()
preveri("zapis uspe", E.zapisi(E.NOV_BIN, log=lambda *a: None))
esp = [k for k in klici if k[0] != "pinctrl"]
preveri("esptool: naslov 0x10000 in brez samodejnega reseta", esp and "0x10000" in esp[0] and "no_reset" in esp[0], esp)
pc = [k for k in klici if k[0] == "pinctrl"]
preveri("nalagalnik: IO0 na maso, EN pulz", pc[:3] == [["pinctrl", "set", "6", "op", "dl"], ["pinctrl", "set", "5", "op", "dl"], ["pinctrl", "set", "5", "ip", "pn"]], pc[:3])
klici.clear(); USPEH["baud"] = "115200"
preveri("ob napaki pri 460800 poskusi 115200", E.zapisi(E.NOV_BIN, log=lambda *a: None) and [k[k.index("--baud") + 1] for k in klici if k[0] != "pinctrl"] == ["460800", "115200"])
USPEH["baud"] = "0"
preveri("obe hitrosti neuspešni: False", not E.zapisi(E.NOV_BIN, log=lambda *a: None))
USPEH["baud"] = None
klici.clear(); E.zazeni()
preveri("zagon: IO0 spuščen, EN pulz", klici == [["pinctrl", "set", "6", "ip", "pn"], ["pinctrl", "set", "5", "op", "dl"], ["pinctrl", "set", "5", "ip", "pn"]], klici)

# --- prvo nalaganje ---
mer = os.path.join(m, "hymer.ino.merged.bin"); zapisi(mer, b"\xe9" + b"\0" * 50)
klici.clear()
preveri("prvič: celotna slika na 0x0", E.prvic(mer, log=lambda *a: None) and any("0x0" in k for k in klici if k[0] != "pinctrl"))
slab = os.path.join(m, "app.bin"); zapisi(slab, b"\xe9" + b"\0" * 50)
preveri("prvič: zavrne datoteko brez »merged«", not E.prvic(slab, log=lambda *a: None))
slab2 = os.path.join(m, "x.merged.bin"); zapisi(slab2, b"\x00" * 50)
preveri("prvič: zavrne napačen prvi bajt", not E.prvic(slab2, log=lambda *a: None))

# --- most: nalaganje in vrnitev na prejšnji program ---
g = types.ModuleType("gpiozero"); g.DigitalInputDevice = object; g.Button = object; sys.modules["gpiozero"] = g
import pi_bridge as B
B.esp_nalaganje = E
poslano = []
async def bc(o): poslano.append(o)
B.broadcast = bc
async def ne_spi(s): return None
async def tek(odziv):
    """Poženi _nalozi; odziv = ali se ESP32 po zagonu oglasi."""
    st = E.Stanje()
    B.last_from_esp = 0.0
    async def cakaj(od, s): return odziv
    B._cakaj_esp = cakaj
    pr = B.asyncio.sleep; B.asyncio.sleep = ne_spi
    try:
        r = await B._nalozi(E.NOV_BIN, E.sha(E.NOV_BIN), st, lambda *a: None)
    finally:
        B.asyncio.sleep = pr
    return r, st
r, st = asyncio.run(tek(True))
preveri("most: uspešno nalaganje", r is True)
preveri("most: vrata po nalaganju sproščena", not B.zasedena)
preveri("most: obvestilo števcu", {"espNalaganje": True} in poslano and {"espNalaganje": False} in poslano, poslano)
r, st = asyncio.run(tek(False))
preveri("most: ESP32 se ne oglasi → False", r is False)
preveri("most: med nalaganjem zapisano vTeku", st.d["vTeku"] == E.sha(E.NOV_BIN))

shutil.rmtree(m)
print("\n%d/%d preverb uspešnih" % (ok[1], ok[0]))
raise SystemExit(0 if ok[0] == ok[1] else 1)
