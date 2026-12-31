#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hymer števec – glasovni ukazi v angleščini.

Dva vira, isto jedro:
  1. mikrofon na Pi-ju (brez interneta): Vosk + majhen angleški model, posluša samo seznam ukazov;
     ukaz se izvede po sprožilni besedi ("camper … camera" ali "camper", premor, "camera").
  2. telefon (daljinec): prepoznano besedilo pride kot ukaz "say"; sprožilna beseda ni potrebna.

razberi(besedilo) vrne seznam ukazov [(cmd, arg), …] v isti obliki, kot jih pošilja daljinec,
zato veljajo iste omejitve med vožnjo (preverja jih števec sam).

Namestitev na Pi-ju (enkrat, z internetom):
    pip install --break-system-packages vosk
    cd ~/cockpit && wget https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
    unzip vosk-model-small-en-us-0.15.zip && mv vosk-model-small-en-us-0.15 vosk-model
V nastavitve.json:  "glas": true      (neobvezno "mikrofon": "plughw:1,0")
Preizkus brez števca:   python3 glas.py            (izpisuje, kaj sliši in kateri ukaz bi poslal)
                        python3 glas.py "night mode on"   (samo razbere besedilo)
"""
import json, os, re, shutil, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
SPROZILNA = ("camper", "computer")      # besedi, ki ju majhen model pozna ("hymer" ni v njegovem slovarju)
OKNO_S = 6.0                            # toliko sekund po sprožilni besedi čaka na ukaz

# izgovorjeno -> ukaz daljinca. Daljši zapis ima prednost pred krajšim ("night mode off" pred "night mode").
UKAZI = [
    # strani
    ("show navigation", ("page", "nav")), ("navigation", ("page", "nav")), ("show map", ("page", "nav")), ("map", ("page", "nav")),
    ("route", ("page", "nav")),
    ("show dashboard", ("page", "drive")), ("dashboard", ("page", "drive")), ("gauges", ("page", "drive")), ("speedometer", ("page", "drive")),
    ("go back", ("page", "drive")), ("back", ("page", "drive")), ("home", ("page", "drive")), ("drive", ("page", "drive")),
    ("rear camera", ("page", "cam")), ("show camera", ("page", "cam")), ("camera", ("page", "cam")),
    ("camp", ("page", "park")), ("camping", ("page", "park")), ("level", ("page", "park")), ("battery", ("page", "park")),
    ("water", ("page", "park")),
    ("service", ("page", "service")), ("diagnostics", ("page", "service")),
    ("cooling", ("page", "cool")), ("engine temperature", ("page", "cool")), ("fans", ("page", "cool")),
    ("settings", ("page", "settings")),
    # nočni način
    ("night mode off", ("night", False)), ("day mode", ("night", False)), ("day", ("night", False)), ("bright", ("night", False)),
    ("night mode on", ("night", True)), ("night mode", ("night", True)), ("night", ("night", True)), ("dark", ("night", True)),
    # radio
    ("radio off", ("radio", "stop")), ("stop radio", ("radio", "stop")), ("stop music", ("radio", "stop")), ("music off", ("radio", "stop")),
    ("silence", ("radio", "stop")),
    ("next station", ("radio", "next")), ("next", ("radio", "next")), ("change station", ("radio", "next")),
    ("radio on", ("radio", "play")), ("play radio", ("radio", "play")), ("play music", ("radio", "play")), ("music", ("radio", "play")),
    ("radio", ("radio", "play")),
    # glasovna opozorila
    ("voice alerts off", ("voice", False)), ("voice off", ("voice", False)), ("mute", ("voice", False)),
    ("voice alerts on", ("voice", True)), ("voice on", ("voice", True)), ("voice alerts", ("voice", True)),
    # varovanje ob parkiranju
    ("guard off", ("sentry", False)), ("sentry off", ("sentry", False)), ("alarm off", ("sentry", False)),
    ("guard on", ("sentry", True)), ("sentry on", ("sentry", True)), ("alarm on", ("sentry", True)), ("guard", ("sentry", True)),
    # samodejni prikaz kamer
    ("auto camera off", ("auto", False)), ("auto camera on", ("auto", True)),
    # jezik števca
    ("english", ("lang", "en")), ("slovenian", ("lang", "sl")), ("italian", ("lang", "it")), ("german", ("lang", "de")), ("french", ("lang", "fr")), ("spanish", ("lang", "es")),
]
_UKAZI = sorted(((tuple(k.split()), v) for k, v in UKAZI), key=lambda x: -len(x[0]))
POLNILA = {"please", "the", "a", "to", "me", "now", "show", "open", "go", "switch", "turn", "put", "set", "display", "page", "screen", "view",
           "hey", "ok", "okay", "hi", "and", "then", "uh", "um"}


def besede(besedilo):
    """Male črke, samo črke; '[unk]' (neznano) ostane kot ločilo."""
    if not isinstance(besedilo, str):
        return []
    return re.findall(r"[a-z]+|\[unk\]", besedilo.lower()[:200])


def slovar():
    """Vse besede, ki jih mora prepoznavalnik poznati (za omejeno slovnico Vosk)."""
    b = set(SPROZILNA) | POLNILA
    for k, _ in _UKAZI:
        b.update(k)
    return sorted(b)


def razberi(besedilo, najvec=2):
    """Iz izgovorjenega stavka vrne ukaze po vrsti, npr. "camper show the camera" -> [("page", "cam")].
    Besede, ki niso del nobenega ukaza, preskoči. Največ `najvec` ukazov na stavek."""
    b = [x for x in besede(besedilo) if x not in SPROZILNA]
    out, i = [], 0
    while i < len(b) and len(out) < najvec:
        for k, ukaz in _UKAZI:
            if tuple(b[i:i + len(k)]) == k:
                # "show navigation" in podobno se ujame kot cel zapis; samostojna polnila niso ukaz
                if ukaz not in out:
                    out.append(ukaz)
                i += len(k)
                break
        else:
            i += 1
    return out


class Zbujanje:
    """Sprožilna beseda za mikrofon v kabini: ukaz velja samo v istem stavku ali v nekaj sekundah po njej."""

    def __init__(self, okno=OKNO_S):
        self.okno, self.do = okno, -1e9

    def obdelaj(self, besedilo, t):
        """Vrne (ukazi, zbujen). zbujen=True: slišal sprožilno besedo, čaka na ukaz."""
        b = besede(besedilo)
        if not b:
            return [], t < self.do
        ima = any(x in SPROZILNA for x in b)
        if ima:
            zadnja = max(i for i, x in enumerate(b) if x in SPROZILNA)
            uk = razberi(" ".join(b[zadnja + 1:]))
            if uk:
                self.do = -1e9
                return uk, False
            self.do = t + self.okno
            return [], True
        if t < self.do:
            uk = razberi(besedilo)
            if uk:
                self.do = -1e9
                return uk, False
            return [], True
        return [], False


class Poslusalec:
    """Nit: arecord -> Vosk -> ukazi. `ob_ukazu(cmd, arg)` se kliče za vsak prepoznan ukaz, `ob_dogodku(kaj, besedilo)` za prikaz."""

    def __init__(self, ob_ukazu, ob_dogodku=None, mapa=None, mikrofon=None):
        self.ob_ukazu, self.ob_dogodku = ob_ukazu, ob_dogodku or (lambda kaj, b: None)
        self.model_pot = os.path.join(mapa or HERE, "vosk-model")
        self.mikrofon = mikrofon
        self.zb = Zbujanje()
        self.tece, self.napaka, self._p = False, "", None

    def na_voljo(self):
        """Vrne "" ali razlog, zakaj poslušanje ni mogoče."""
        try:
            import vosk  # noqa: F401
        except ImportError:
            return "manjka knjižnica vosk (pip install --break-system-packages vosk)"
        if not os.path.isdir(self.model_pot):
            return "manjka mapa z modelom: " + self.model_pot
        if not shutil.which("arecord"):
            return "manjka program arecord (sudo apt-get install -y alsa-utils)"
        return ""

    def zazeni(self):
        self.napaka = self.na_voljo()
        if self.napaka:
            return False
        self.tece = True
        threading.Thread(target=self._tek, daemon=True).start()
        return True

    def ustavi(self):
        self.tece = False
        p = self._p
        if p is not None and p.poll() is None:
            p.terminate()

    def stavek(self, besedilo, t):
        """Obdelava enega prepoznanega stavka (ločeno, da se da preizkusiti brez mikrofona)."""
        if not besedilo or besedilo.replace("[unk]", "").strip() == "":
            return []
        ukazi, zbujen = self.zb.obdelaj(besedilo, t)
        if ukazi:
            self.ob_dogodku("ukaz", besedilo)
            for cmd, arg in ukazi:
                self.ob_ukazu(cmd, arg)
        elif zbujen:
            self.ob_dogodku("poslusam", besedilo)
        return ukazi

    def _tek(self):
        import vosk
        vosk.SetLogLevel(-1)
        try:
            model = vosk.Model(self.model_pot)
        except Exception as e:
            self.napaka, self.tece = "modela ni mogoče naložiti: %s" % e, False
            return
        slovnica = json.dumps(slovar() + ["[unk]"])
        while self.tece:
            ukaz = ["arecord", "-q", "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "raw"] + (["-D", self.mikrofon] if self.mikrofon else [])
            try:
                self._p = subprocess.Popen(ukaz, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                rec = vosk.KaldiRecognizer(model, 16000, slovnica)
                self.napaka = ""
                while self.tece:
                    kos = self._p.stdout.read(4000)
                    if not kos:
                        break
                    if rec.AcceptWaveform(kos):
                        self.stavek(json.loads(rec.Result()).get("text", ""), time.time())
            except Exception as e:
                self.napaka = "mikrofon: %s" % e
            finally:
                if self._p is not None and self._p.poll() is None:
                    self._p.terminate()
            if self.tece:
                self.napaka = self.napaka or "mikrofon ni priklopljen ali se je odklopil"
                time.sleep(5)                       # mikrofona ni: poskusi znova


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(razberi(" ".join(sys.argv[1:])))
        sys.exit(0)
    p = Poslusalec(lambda c, a: print("   UKAZ:", c, a, flush=True), lambda k, b: print(" ", k, "–", b, flush=True))
    if not p.zazeni():
        print("Poslušanje ni mogoče:", p.napaka)
        sys.exit(1)
    print("Poslušam. Reci npr.:  camper … camera     (Ctrl+C za konec)")
    try:
        while True:
            time.sleep(1)
            if p.napaka:
                print("  !", p.napaka, flush=True)
    except KeyboardInterrupt:
        p.ustavi()
