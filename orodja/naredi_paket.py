#!/usr/bin/env python3
"""Sestavi paket za samodejno posodobitev števca (most, Bluetooth tipala, program ESP32, teme).

    python3 orodja/naredi_paket.py P2026.12.23 [izhodna_mapa]

Ustvari paket_<ver>.zip (z opisom paket.json) in paketver.json ({"ver", "sha256"}).
Paket se naloži v Worker Smer:  POST /cluster/paket?k=<ključ>&ver=<ver>&sha=<sha256>  (telo = zip).
stevec_app.py in nastavitve NISO v paketu (aplikacija ima svojo pot posodobitve /cluster/apppy).
"""
import hashlib, io, json, os, re, sys, zipfile

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PI = os.path.join(KOREN, "pi")
sys.path.insert(0, PI)


def datoteke():
    from stevec_app import Posodobitev as P
    out = []
    for ime in sorted(P.PAKET_PY | P.PAKET_DRUGO):
        if os.path.exists(os.path.join(PI, ime)):
            out.append(ime)
    teme = os.path.join(PI, "teme")
    for kor, _, fs in os.walk(teme):
        for f in sorted(fs):
            ime = os.path.relpath(os.path.join(kor, f), PI).replace(os.sep, "/")
            if P.dovoljeno(ime):
                out.append(ime)
    return out


def sestavi(ver):
    if not re.fullmatch(r"P[0-9.]+", ver):
        raise ValueError("različica mora biti oblike P2026.12.23")
    imena = datoteke()
    man = {"ver": ver, "datoteke": {}}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for ime in imena:
            with open(os.path.join(PI, ime), "rb") as f:
                b = f.read()
            if ime.endswith(".py"):
                compile(b, ime, "exec")
            man["datoteke"][ime] = hashlib.sha256(b).hexdigest()
            z.writestr(ime, b)
        z.writestr("paket.json", json.dumps(man, indent=1))
    data = buf.getvalue()
    return data, {"ver": ver, "sha256": hashlib.sha256(data).hexdigest()}, man


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    ver = sys.argv[1]
    izh = sys.argv[2] if len(sys.argv) > 2 else "."
    data, info, man = sestavi(ver)
    with open(os.path.join(izh, "paket_%s.zip" % ver), "wb") as f:
        f.write(data)
    with open(os.path.join(izh, "paketver.json"), "w") as f:
        json.dump(info, f)
    print("Paket %s: %d datotek, %d kB, sha256 %s" % (ver, len(man["datoteke"]), len(data) // 1024, info["sha256"]))
    if "esp32/hymer_esp32_v56e.bin" not in man["datoteke"]:
        print("Opomba: program ESP32 (pi/esp32/hymer_esp32_v56e.bin) ni v paketu.")
