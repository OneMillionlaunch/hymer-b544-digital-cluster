#!/usr/bin/env python3
"""Nalaganje programa na ESP32 neposredno s Pi-ja (plošča V5.6e/f/g in V6).

Povezave na plošči: letvica Pi nožica 29 (GPIO5) → R63 470 Ω → EN, nožica 31 (GPIO6) → R64 470 Ω → IO0,
serijska povezava je /dev/ttyAMA0 (nožici 8/10). EN ima na plošči 10 kΩ na 3,3 V in 1 µF, zato ga Pi
samo potegne na maso in spusti (vhod brez dvižnega upora).

Postopek (ko most najde novo datoteko esp32/hymer_esp32_v56e.bin, npr. iz samodejne posodobitve):
  1. samo s prižganim kontaktom in ko avtodom stoji vsaj 120 s
  2. IO0 na maso, EN kratko na maso → ESP32 je v nalagalniku
  3. esptool zapiše program na 0x10000 (460800 baud, ob napaki 115200)
  4. IO0 spusti, EN kratko na maso → ESP32 zažene nov program
  5. ESP32 mora v 30 s poslati pakete, sicer se naloži prejšnji program (esp32/nalozen.bin)
Stanje je v esp32/stanje.json: {"nalozen": sha256, "vTeku": sha256 ali null, "zavrnjen": sha256 ali null}.
Prekinjeno nalaganje (vTeku) se popravi ob naslednji priložnosti, tudi če stanje kontakta ni znano.

Prvo nalaganje na prazen ESP32 (most mora biti ustavljen: sudo systemctl stop hymer-bridge):
    python3 esp_nalaganje.py prvic hymer_esp32_v56e.ino.merged.bin
"""
import hashlib, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
MAPA = os.path.join(HERE, "esp32")
NOV_BIN = os.path.join(MAPA, "hymer_esp32_v56e.bin")
STAR_BIN = os.path.join(MAPA, "nalozen.bin")
STANJE = os.path.join(MAPA, "stanje.json")
PORT = "/dev/ttyAMA0"
GPIO_EN, GPIO_IO0 = 5, 6
STOJI_S = 120            # s mirovanja pred nalaganjem
ODZIV_S = 30             # s, v katerih mora nov program poslati pakete
BAUDI = (460800, 115200)


def sha(pot):
    h = hashlib.sha256()
    with open(pot, "rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()


class Stanje:
    def __init__(self, pot=None):
        self.pot = pot or STANJE
        self.d = {"nalozen": None, "vTeku": None, "zavrnjen": None}
        try:
            with open(self.pot) as f:
                v = json.load(f)
            if isinstance(v, dict):
                self.d.update({k: v.get(k) for k in self.d})
        except (OSError, ValueError):
            pass

    def shrani(self):
        os.makedirs(os.path.dirname(self.pot), exist_ok=True)
        tmp = self.pot + ".new"
        with open(tmp, "w") as f:
            json.dump(self.d, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.pot)


def kaj_narediti(stanje, kontakt, stoji_s, nov=None):
    """Vrne (dejanje, sha): 'popravi' (prekinjeno nalaganje), 'nalozi' (nov program) ali (None, None)."""
    if stanje.d.get("vTeku"):
        if kontakt is not False:                       # popravilo tudi pri neznanem kontaktu, nikoli brez kontakta
            return "popravi", stanje.d["vTeku"]
        return None, None
    nov = nov or NOV_BIN
    if not os.path.exists(nov):
        return None, None
    h = sha(nov)
    if h in (stanje.d.get("nalozen"), stanje.d.get("zavrnjen")):
        return None, None
    if kontakt is not True or stoji_s < STOJI_S:
        return None, None
    return "nalozi", h


def _pinctrl(*a):
    subprocess.run(["pinctrl", "set"] + [str(x) for x in a], check=True, timeout=5)


def v_nalagalnik():
    _pinctrl(GPIO_IO0, "op", "dl")
    _pinctrl(GPIO_EN, "op", "dl")
    time.sleep(0.15)
    _pinctrl(GPIO_EN, "ip", "pn")          # EN spustimo, dvižni upor na plošči ga dvigne
    time.sleep(0.4)


def zazeni():
    _pinctrl(GPIO_IO0, "ip", "pn")
    _pinctrl(GPIO_EN, "op", "dl")
    time.sleep(0.15)
    _pinctrl(GPIO_EN, "ip", "pn")


def esptool():
    for kand in (["esptool"], ["esptool.py"], [sys.executable, "-m", "esptool"]):
        if kand[0] == sys.executable or shutil.which(kand[0]):
            return kand
    return ["esptool"]


def zapisi(pot, port=None, log=print, naslov="0x10000"):
    """Zapiše datoteko na ESP32. Vrne True ob uspehu. ESP32 ostane v nalagalniku – nato pokliči zazeni()."""
    port = port or PORT
    for baud in BAUDI:
        v_nalagalnik()
        ukaz = esptool() + ["--chip", "esp32", "--port", port, "--baud", str(baud), "--before", "no_reset",
                            "--after", "no_reset", "write_flash", naslov, pot]
        try:
            r = subprocess.run(ukaz, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=240)
            if r.returncode == 0:
                log("ESP32: program zapisan (%d baud)" % baud)
                return True
            log("ESP32: zapis ni uspel pri %d baud: %s" % (baud, r.stdout.decode(errors="replace")[-300:]))
        except (OSError, subprocess.SubprocessError) as e:
            log("ESP32: esptool ni uspel:", e)
    return False


def prvic(pot, port=None, log=print):
    """Prvo nalaganje celotne slike (.merged.bin) na naslov 0x0."""
    with open(pot, "rb") as f:
        prvi = f.read(1)
    if prvi != b"\xE9" or "merged" not in os.path.basename(pot):
        log("To ni celotna slika ESP32 (*.merged.bin, prvi bajt 0xE9).")
        return False
    ok = zapisi(pot, port, log, "0x0")
    zazeni()
    if ok:
        os.makedirs(MAPA, exist_ok=True)
        log("Končano. Zdaj zaženi most: sudo systemctl start hymer-bridge")
    return ok


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "prvic":
        raise SystemExit(0 if prvic(sys.argv[2]) else 1)
    print(__doc__)
    raise SystemExit(2)
