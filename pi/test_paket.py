"""Preverbe samodejne posodobitve s paketom (Posodobitev._paket v stevec_app.py). Brez omrežja.
Zagon:  python3 test_paket.py"""
import hashlib, io, json, os, shutil, sys, tempfile, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "orodja"))
import stevec_app as A

ok = [0, 0]
def preveri(ime, p, info=""):
    ok[0] += 1; ok[1] += bool(p); print(("OK      " if p else "NAPAKA  ") + ime + (("  – " + str(info)) if info != "" else ""))

def zip_iz(ver, datoteke, man_ver=None, slab_sha=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        man = {"ver": man_ver or ver, "datoteke": {}}
        for ime, b in datoteke.items():
            man["datoteke"][ime] = "0" * 64 if ime == slab_sha else hashlib.sha256(b).hexdigest()
            z.writestr(ime, b)
        z.writestr("paket.json", json.dumps(man))
    d = buf.getvalue()
    return d, {"ver": ver, "sha256": hashlib.sha256(d).hexdigest()}

class Streznik:
    def __init__(self): self.ver = None; self.data = b""
    def __call__(self, pot, cas=120):
        if pot == "/cluster/paketver":
            if self.ver is None: raise OSError("ni")
            return json.dumps(self.ver).encode()
        if pot == "/cluster/paket": return self.data
        raise OSError("ni naslova")

def nova(mapa):
    P = A.Posodobitev("https://smer.test", mapa=mapa)
    s = Streznik(); P.prenesi = s
    return P, s

# --- dovoljene datoteke ---
D = A.Posodobitev.dovoljeno
preveri("dovoljeno: pi_bridge.py", D("pi_bridge.py"))
preveri("dovoljeno: ble_senzorji.py", D("ble_senzorji.py"))
preveri("dovoljeno: program ESP32", D("esp32/hymer_esp32_v56e.bin"))
preveri("dovoljeno: tema png", D("teme/retro/ozadje.png"))
preveri("dovoljeno: tema json", D("teme/retro_2/tema.json"))
preveri("prepovedano: stevec_app.py", not D("stevec_app.py"))
preveri("prepovedano: nastavitve.json", not D("nastavitve.json"))
preveri("prepovedano: ..", not D("../etc/passwd"))
preveri("prepovedano: absolutna pot", not D("/etc/passwd"))
preveri("prepovedano: tema .py", not D("teme/retro/x.py"))
preveri("prepovedano: velike črke v mapi teme", not D("teme/Retro/x.png"))
preveri("prepovedano: ni niz", not D(None))

m = tempfile.mkdtemp()
try:
    P, S = nova(m)
    P._paket()
    preveri("brez paketa na strežniku: nič", not os.path.exists(os.path.join(m, "paket_ver.txt")))
    koda = b"X = 1\n"
    d, info = zip_iz("P1", {"pi_bridge.py": koda, "esp32/hymer_esp32_v56e.bin": b"\xe9" + b"\0" * 100, "teme/retro/t.json": b"{}"})
    S.ver, S.data = info, d
    with open(os.path.join(m, "pi_bridge.py"), "wb") as f: f.write(b"STARO = 1\n")
    P._paket()
    preveri("namesti: pi_bridge.py", open(os.path.join(m, "pi_bridge.py"), "rb").read() == koda)
    preveri("namesti: program ESP32", os.path.exists(os.path.join(m, "esp32", "hymer_esp32_v56e.bin")))
    preveri("namesti: tema", os.path.exists(os.path.join(m, "teme", "retro", "t.json")))
    preveri("varnostna kopija stare datoteke", open(os.path.join(m, ".paket_prejsnji", "pi_bridge.py"), "rb").read() == b"STARO = 1\n")
    preveri("zapisana različica", open(os.path.join(m, "paket_ver.txt")).read() == "P1")
    preveri("teme → aplikacija se zažene znova", P.pripravljena == "paket P1", P.pripravljena)
    preveri("ni ostankov .new", not [f for r, _, fs in os.walk(m) for f in fs if f.endswith(".new")])
    S.data = b"smeti"
    P._paket()
    preveri("ista različica: ne prenaša znova", open(os.path.join(m, "paket_ver.txt")).read() == "P1")

    def zavrnjen(ime, d, info, pricak="P1"):
        P2, S2 = nova(m); S2.ver, S2.data = info, d
        try:
            P2._paket(); vrz = False
        except Exception:
            vrz = True
        preveri(ime, vrz and open(os.path.join(m, "paket_ver.txt")).read() == pricak and open(os.path.join(m, "pi_bridge.py"), "rb").read() == koda)
        return P2, S2
    d2, i2 = zip_iz("P2", {"pi_bridge.py": b"X = 2\n"})
    zavrnjen("napačen sha256 celote", d2, {"ver": "P2", "sha256": "1" * 64})
    d3, i3 = zip_iz("P3", {"pi_bridge.py": b"X = (\n"})
    zavrnjen("napaka v kodi (prevod)", d3, i3)
    d4, i4 = zip_iz("P4", {"stevec_app.py": b"X = 1\n"})
    zavrnjen("prepovedana datoteka", d4, i4)
    d5, i5 = zip_iz("P5", {"pi_bridge.py": b"X = 5\n"}, slab_sha="pi_bridge.py")
    zavrnjen("napačen sha256 datoteke", d5, i5)
    d6, i6 = zip_iz("P6", {"pi_bridge.py": b"X = 6\n"}, man_ver="P7")
    zavrnjen("različica v opisu se ne ujema", d6, i6)
    d7, i7 = zip_iz("P8", {"teme/retro/t.json": b"{ni json"})
    P8, S8 = zavrnjen("pokvarjen json", d7, i7)
    preveri("zavrnjena različica se ne ponavlja", P8.paket_zavrnjen == "P8")
    S8.data = b""
    P8._paket()
    preveri("zavrnjena: drugič ne prenese", True)
    d9, i9 = zip_iz("P9", {"pi_bridge.py": koda})
    P9, S9 = nova(m); S9.ver, S9.data = i9, d9; P9._paket()
    preveri("enaka vsebina: brez zamenjave, nova različica", open(os.path.join(m, "paket_ver.txt")).read() == "P9" and not P9.pripravljena)
    P10, S10 = nova(m); S10.ver = {"ver": "X1", "sha256": ""}; P10._paket()
    preveri("napačna oblika različice", open(os.path.join(m, "paket_ver.txt")).read() == "P9")
finally:
    shutil.rmtree(m)

# --- orodje naredi_paket ---
import naredi_paket as N
data, info, man = N.sestavi("P2026.12.23")
preveri("naredi_paket: sha256", hashlib.sha256(data).hexdigest() == info["sha256"])
preveri("naredi_paket: pi_bridge.py v paketu", "pi_bridge.py" in man["datoteke"])
preveri("naredi_paket: brez stevec_app.py", "stevec_app.py" not in man["datoteke"])
preveri("naredi_paket: vse dovoljeno", all(A.Posodobitev.dovoljeno(i) for i in man["datoteke"]))
m = tempfile.mkdtemp()
try:
    P, S = nova(m); S.ver, S.data = info, data; P._paket()
    preveri("naredi_paket: paket se namesti", open(os.path.join(m, "paket_ver.txt")).read() == "P2026.12.23")
finally:
    shutil.rmtree(m)
try:
    N.sestavi("napaka"); preveri("naredi_paket: napačna različica zavrnjena", False)
except ValueError:
    preveri("naredi_paket: napačna različica zavrnjena", True)

print("\n%d/%d preverb uspešnih" % (ok[1], ok[0]))
raise SystemExit(0 if ok[0] == ok[1] else 1)
