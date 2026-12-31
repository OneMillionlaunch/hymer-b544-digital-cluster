"""Stražar slike: zazna, da je slika števca obstala, čeprav Raspberry Pi še dela.

Aplikacija (stevec_app.py) po VSAKI narisani sliki vpiše čas v /dev/shm/hymer-slika (razred Utrip). Utrip pride iz iste zanke,
ki riše kazalce, zato utihne, če kazalci obstanejo. Most (pi_bridge.py) datoteko bere (razred Strazar) in odloči:
  * 3 s brez slike: zaslon počrni in aplikacijo ustavi – zagonska skripta jo takoj zažene znova;
  * slike 20 s po tem še ni: ESP32 dobi "sl":0 in zapiska;
  * trije zaporedni poskusi ali 60 s brez slike: ponovni zagon Pi-ja (največ enkrat na 10 minut).
Brez datoteke (števec v brskalniku, stara aplikacija) stražar ne naredi ničesar.
"""
import mmap, os, struct, time

POT = "/dev/shm/hymer-slika"
_F = struct.Struct("<4sI1sxxxd")            # oznaka, pid, stanje, čas (time.monotonic – enak za vse programe)
ZAGON, RISE, GRADI = b"Z", b"R", b"G"       # se zaganja · riše · sestavlja novo podobo (menjava teme, dan/noč)


class Utrip:
    """Stran aplikacije. Napaka pri pisanju števca nikoli ne ustavi."""

    def __init__(self, pot=POT):
        self.m = None
        try:
            fd = os.open(pot, os.O_RDWR | os.O_CREAT, 0o644)
            try:
                os.ftruncate(fd, _F.size)
                self.m = mmap.mmap(fd, _F.size)
            finally:
                os.close(fd)
        except (OSError, ValueError):
            pass
        self(ZAGON)

    def __call__(self, stanje=RISE):
        if self.m is not None:
            try:
                self.m[:] = _F.pack(b"HSL1", os.getpid(), stanje, time.monotonic())
            except (OSError, ValueError):
                self.m = None


def preberi(pot=POT):
    """(pid, stanje, čas) ali None."""
    try:
        with open(pot, "rb") as f:
            o, pid, st, t = _F.unpack(f.read(_F.size))
        return (pid, st, t) if o == b"HSL1" and st in (ZAGON, RISE, GRADI) and pid > 1 else None
    except (OSError, struct.error):
        return None


def ziv(pid):
    """Ali proces še teče in je res števec (številka procesa se lahko ponovi)."""
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as f:
            return b"stevec_app" in f.read()
    except OSError:
        return False


def zatemni(fb="/dev/fb0", sys_="/sys/class/graphics/fb0/"):
    """Zadnja slika bi v zaslonskem pomnilniku ostala: raje črn zaslon kot napačna hitrost."""
    try:
        with open(sys_ + "stride") as f:
            vrsta = int(f.read())
        with open(sys_ + "virtual_size") as f:
            visina = int(f.read().split(",")[1])
        with open(fb, "r+b", buffering=0) as f:
            f.write(bytes(vrsta * visina))
        return True
    except (OSError, ValueError, IndexError):
        return False


class Strazar:
    """korak(zdaj, zapis, zivi) vrne (sl, dejanje).
    sl: 1 riše · 2 se zaganja ali sestavlja podobo · 0 slike ni · None ne vemo (ne nadzoruj). dejanje: None, "ubij", "znova"."""
    TIHO, GRADNJA, ZAGON_S, PI_S, MIRNO, POSKUSOV = 3.0, 20.0, 20.0, 60.0, 30.0, 3

    def __init__(self):
        self.poskusov = 0          # koliko ustavitev zapored, ne da bi vmes MIRNO sekund risala brez težav
        self.od = None             # od kdaj po naši ustavitvi ni slike
        self.dobro_od = None
        self.ubit = None           # pid, ki smo ga nazadnje ustavili
        self.prej = None

    def korak(self, zdaj, zapis, zivi):
        zastoj = self.prej is not None and zdaj - self.prej > 2.0       # tudi mostu ni bilo na vrsti: ves Pi je bil zaseden, počakaj
        self.prej = zdaj
        if zapis is None:
            self.poskusov, self.od, self.dobro_od, self.ubit = 0, None, None, None
            return None, None
        pid, st, t = zapis
        star = zdaj - t
        if zivi and st == RISE and star <= self.TIHO:
            self.dobro_od = self.dobro_od if self.dobro_od is not None else zdaj
            if zdaj - self.dobro_od >= self.MIRNO:
                self.poskusov = 0
            self.od = None
            return 1, None
        if zastoj:
            return 2, None
        if zivi and st == GRADI and star <= self.GRADNJA:
            return 2, None
        self.dobro_od = None
        if zivi and st in (RISE, GRADI) and pid != self.ubit:           # obstala: ustavi (enkrat na proces)
            self.ubit = pid
            self.poskusov += 1
            if self.od is None:
                self.od = zdaj
            return 2, "znova" if self.poskusov > self.POSKUSOV else "ubij"
        if self.od is None:                                            # prvi zagon, čakanje na zaslon ali ročna ustavitev: ne posegaj
            return 2 if star <= self.ZAGON_S else None, None
        brez = zdaj - self.od
        return 2 if brez <= self.ZAGON_S else 0, "znova" if brez > self.PI_S else None


def sme_znova(pot, ura, razmik=600):
    """Ponovni zagon Pi-ja največ enkrat na 10 minut (zapis preživi zagon). Vrne True in si zapomni čas."""
    try:
        with open(pot) as f:
            zadnji = float(f.read())
    except (OSError, ValueError):
        zadnji = 0.0
    if 0 <= ura - zadnji < razmik:
        return False
    try:
        with open(pot + ".n", "w") as f:
            f.write("%.0f" % ura)
            f.flush()
            os.fsync(f.fileno())
        os.replace(pot + ".n", pot)
    except OSError:
        return False                       # brez zapisa bi se lahko zaganjal v krogu
    return True
