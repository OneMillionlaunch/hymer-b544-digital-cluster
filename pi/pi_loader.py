#!/usr/bin/env python3
"""Hymer Smart Cockpit – nalagalnik za Raspberry Pi 5 (samodejne posodobitve).

* Ob zagonu in nato vsakih 5 minut preveri strežnik Smer (/cluster/ver).
* Če je na strežniku druga različica, jo v ozadju prenese, preveri in
  varno zamenja datoteko (prejšnja ostane kot index.html.prejsnja).
* Števec na zaslonu sam opazi novo različico in se osveži ŠELE, ko avtodom
  stoji vsaj 30 s – med vožnjo se nikoli ne osveži.
* Če se brskalnik sesuje, ga takoj znova zažene.

Zažene ga systemd (hymer-cockpit.service) – glej NAMESTITEV.md.
"""
import json, os, re, subprocess, sys, threading, time, urllib.request

def _nast():
    try:
        with open(os.path.expanduser("~/cockpit/nastavitve.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# naslov tvojega strežnika Smer (Cloudflare Worker) – v ~/cockpit/nastavitve.json: {"smer": "https://...workers.dev"}
SMER = str(_nast().get("smer", "")).rstrip("/")
DIR = os.path.expanduser("~/cockpit")
APP = os.path.join(DIR, "index.html")
WS = "localhost:8765"          # WebSocket z mostu pi_bridge.py
def na_mizi():
    """Na mizi (nastavitve.json "kontakt": false) se števec brez ESP32 sam zažene v demu."""
    try:
        with open(os.path.join(DIR, "nastavitve.json")) as f:
            return not json.load(f).get("kontakt", False)
    except (OSError, ValueError):
        return False


def zaslon():
    """Način za zaslon TOVIS iz nastavitve.json ("tovis": true, po želji "tovR", "tovA").
    Zapisano v datoteki, da se nastavitev ne izgubi, če Pi ostane brez napajanja."""
    try:
        with open(os.path.join(DIR, "nastavitve.json")) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return ""
    if not d.get("tovis"):
        return ""
    q = "&tov=1"
    for k, p in (("tovR", "tovr"), ("tovA", "tova")):
        if isinstance(d.get(k), (int, float)) and not isinstance(d.get(k), bool):
            q += "&%s=%s" % (p, d[k])
    return q


URL = f"file://{APP}?ws={WS}" + ("&miza=1" if na_mizi() else "") + (f"&smer={SMER}" if SMER else "") + zaslon()
CHECK_EVERY = 300              # s


def local_ver():
    try:
        with open(APP, "rb") as f:
            m = re.search(rb"const APPV='([0-9.]+)'", f.read())
        return m.group(1).decode() if m else ""
    except OSError:
        return ""


# Cloudflare zavrne (403) zahteve s privzeto oznako Pythona
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux aarch64) HymerStevec/1.1"}


def update():
    if not SMER:
        return
    try:
        with urllib.request.urlopen(urllib.request.Request(SMER + "/cluster/ver", headers=UA), timeout=8) as r:
            remote = json.load(r).get("ver", "")
    except Exception as e:
        print("Ni povezave do strežnika:", e, flush=True)
        return
    if not remote or remote == local_ver():
        return
    print("Prenašam različico", remote, flush=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(SMER + "/cluster/app", headers=UA), timeout=120) as r:
            html = r.read()
        m = re.search(rb"const APPV='([0-9.]+)'", html)
        if b"<html" not in html[:3000].lower() or len(html) < 50000 or not m or m.group(1).decode() != remote:
            raise ValueError("prenesena datoteka ni veljavna ali ni celotna")
        tmp = APP + ".new"
        with open(tmp, "wb") as f:
            f.write(html)
            f.flush()
            os.fsync(f.fileno())                  # zapis na kartico tudi ob nenadnem izklopu
        if os.path.exists(APP):
            os.replace(APP, APP + ".prejsnja")    # rezerva za vrnitev
        os.replace(tmp, APP)
        print("Pripravljena različica", remote, "– števec se osveži, ko bo avtodom parkiran", flush=True)
    except Exception as e:
        print("Posodobitev ni uspela, ostanem na stari:", e, flush=True)


def update_loop():
    while True:
        time.sleep(CHECK_EVERY)
        update()


def kiosk():
    for exe in ("chromium-browser", "chromium"):
        try:
            return subprocess.Popen([exe, "--kiosk", "--noerrdialogs", "--disable-infobars",
                                     "--autoplay-policy=no-user-gesture-required", "--no-first-run", "--password-store=basic", "--ozone-platform-hint=auto",
                                     "--allow-file-access-from-files", "--check-for-update-interval=31536000",
                                     "--disk-cache-size=1", "--lang=sl", "--accept-lang=sl",
                                     "--disable-features=Translate,TranslateUI", "--disable-translate", URL])
        except FileNotFoundError:
            continue
    sys.exit("Chromium ni nameščen")


if __name__ == "__main__":
    os.makedirs(DIR, exist_ok=True)
    update()
    threading.Thread(target=update_loop, daemon=True).start()
    while True:                      # če se brskalnik sesuje, ga ponovno zaženi
        kiosk().wait()
        time.sleep(2)
