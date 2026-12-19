#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zgradi paket slik za temo s kazalci (Original 1991 in sorodne) za samostojno aplikacijo: pi/teme/<tema>/"""
import json, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zajem as Z
M = Z.MERILO
LUCKE = ["poz", "dolge", "megle", "smer", "utrip", "svecke", "voda", "zstek", "bat", "olje", "temp", "gorivo", "zavore", "filter"]
MIR = {"speed": 0, "rpm": 0, "fuel": 0, "temp": 0, "odo": 0, "trip": 0}
SKRITO = ".needle,.sneedle,.hv,#spd .odo,#spd .odo2,#tC,#rng,#trip,#info{visibility:hidden!important}"
SAMO = "html,body,#stage{background:transparent!important}#stage *{visibility:hidden!important}#stage clipPath *,#stage defs *,%s,%s *{visibility:visible!important}"
PLOSKO = "#g3dS,#g3dR{transform:none!important}"


def odpri(pot):
    return np.asarray(Image.open(pot).convert("RGBA")).astype(np.int16)


def okvir(maska, rob=2):
    ys, xs = np.where(maska)
    if not len(xs):
        return None
    h, w = maska.shape
    return max(0, xs.min() - rob), max(0, ys.min() - rob), min(w, xs.max() + 1 + rob), min(h, ys.max() + 1 + rob)


def zaplata(a, b, prag=5):
    """Razlika slike b glede na ozadje a -> (x, y, RGBA zaplata) ali None."""
    r = np.abs(b[:, :, :3] - a[:, :, :3]).max(axis=2)
    o = okvir(r > prag)
    if o is None:
        return None
    x0, y0, x1, y1 = o
    kos = b[y0:y1, x0:x1].copy()
    kos[:, :, 3] = np.where(r[y0:y1, x0:x1] > 1, 255, 0)
    return int(x0), int(y0), Image.fromarray(kos.astype(np.uint8), "RGBA")


def prosojna(pot, rob=2):
    """Slika na prosojnem ozadju -> (x, y, RGBA izrez)."""
    a = np.asarray(Image.open(pot).convert("RGBA"))
    o = okvir(a[:, :, 3] > 2, rob)
    if o is None:
        raise RuntimeError("prazna slika: " + pot)
    x0, y0, x1, y1 = o
    return int(x0), int(y0), Image.fromarray(a[y0:y1, x0:x1], "RGBA")


def shrani_en(bg, pot_en, cilj):
    """Ozadje z angleškimi napisi shrani samo, če se od slovenskega razlikuje."""
    en = odpri(pot_en)
    raz = int((np.abs(en[:, :, :3] - bg[:, :, :3]).max(axis=2) > 8).sum())
    ime = os.path.join(cilj, "ozadje_en.png")
    if raz:
        Image.fromarray(en[:, :, :3].astype(np.uint8), "RGB").save(ime)
    elif os.path.exists(ime):
        os.remove(ime)
    print("  angleško ozadje:", "shranjeno (%d pik drugačnih)" % raz if raz else "enako slovenskemu")


def zgradi(tema, cilj):
    os.makedirs(cilj, exist_ok=True)
    q0 = {"theme": tema, "S": MIR, "lamps": [], "css": SKRITO}
    seznam = [(q0, "ozadje"), (dict(q0, lang="en"), "ozadje_en")]
    seznam += [(dict(q0, lamps=[l]), "l_" + l) for l in LUCKE]
    seznam += [(dict(q0, S=dict(MIR, odo=d * 111111), css=SKRITO.replace("#spd .odo,#spd .odo2,", "#spd .odo2,")), "odo%d" % d) for d in range(10)]
    ref = dict(MIR, speed=90, rpm=2.5, temp=.5, fuel=.5)            # vsi kazalci navpično (270°)
    seznam += [({"theme": tema, "S": ref, "lamps": [], "css": PLOSKO + SAMO % ("#spd .needle", "#spd .needle")}, "kazalec"),
               ({"theme": tema, "S": ref, "lamps": [], "css": SAMO % ("#spd .hv", "#spd .hv")}, "pokrov_v"),
               ({"theme": tema, "S": ref, "lamps": [], "css": SAMO % ("#rpm .hv", "#rpm .hv")}, "pokrov_o"),
               ({"theme": tema, "S": ref, "lamps": [], "css": SAMO % ("#small .sneedle", "#small .sneedle")}, "kazalec_m"),
               ({"theme": tema, "S": ref, "lamps": [], "css": SAMO % ("#small .hv", "#small .hv")}, "pokrov_m"),
               ({"theme": tema, "S": ref, "lamps": [], "css": SAMO % ("#small .vbox,#small .vbox2", "#small .vbox")}, "okenca")]
    poti = dict(zip([i for _, i in seznam], Z.vec(seznam)))
    bg = odpri(poti["ozadje"])
    H, W = bg.shape[:2]
    Image.fromarray(bg[:, :, :3].astype(np.uint8), "RGB").save(os.path.join(cilj, "ozadje.png"))
    shrani_en(bg, poti["ozadje_en"], cilj)
    man = {"tema": tema, "vrsta": "kazalci", "velikost": [W, H], "merilo": M, "lucke": {}, "kazalci": [], "pokrovi": [], "napisi": [], "nad": []}
    for l in LUCKE:
        z = zaplata(bg, odpri(poti["l_" + l]))
        if z is None:
            print("  ! lučka brez razlike:", l)
            continue
        z[2].save(os.path.join(cilj, "l_%s.png" % l))
        man["lucke"][l] = [z[0], z[1]]
    # kilometri: okna iz razlik (unija čez vse števke), atlas 10 stolpcev x 6 vrstic
    slike = [odpri(poti["odo%d" % d]) for d in range(10)]
    raz = np.zeros((H, W), bool)
    for s in slike:
        raz |= np.abs(s[:, :, :3] - bg[:, :, :3]).max(axis=2) > 5
    stolpci = np.where(raz.any(axis=0))[0]
    vrst = np.where(raz.any(axis=1))[0]
    skupine, zac = [], stolpci[0]
    for a, b in zip(stolpci, stolpci[1:]):
        if b - a > 3:
            skupine.append((zac, a + 1)); zac = b
    skupine.append((zac, stolpci[-1] + 1))
    assert len(skupine) == 6, ("okna kilometrov", skupine)
    y0, y1 = int(vrst.min()) - 1, int(vrst.max()) + 2
    okna = [[int(a) - 1, y0, int(b) - int(a) + 2, y1 - y0] for a, b in skupine]
    cw, ch = max(o[2] for o in okna), y1 - y0
    atlas = Image.new("RGB", (cw * 10, ch * 6))
    for d, s in enumerate(slike):
        for i, o in enumerate(okna):
            atlas.paste(Image.fromarray(s[o[1]:o[1] + o[3], o[0]:o[0] + o[2], :3].astype(np.uint8), "RGB"), (d * cw, i * ch))
    atlas.save(os.path.join(cilj, "odo.png"))
    man["odo"] = {"okna": okna, "celica": [cw, ch]}
    # kazalci: slika pri 270° (navpično), os v točkah zajema
    kx, ky, kim = prosojna(poti["kazalec"]); kim.save(os.path.join(cilj, "kazalec.png"))
    mx, my, mim = prosojna(poti["kazalec_m"])
    # mala kazalca sta na sliki oba: vzemi levega (temperatura), os (995,172)
    pol = int((995 + 1153) / 2 * M) - mx
    mim = mim.crop((0, 0, min(mim.size[0], pol), mim.size[1])); mim.save(os.path.join(cilj, "kazalec_m.png"))
    nag = lambda ox, kot: {"izvor": [ox * M, 205 * M], "kot": kot, "persp": 1100 * M}
    krog = {"a0": 150, "razpon": 240, "omeji": 1.03}
    man["kazalci"] = [
        {"kljuc": "speed", "deli": 180, "slika": "kazalec.png", "os_slike": [298 * M - kx, 205 * M - ky], "os": [298 * M, 205 * M], "ref": 270, "kot": krog, "nagib": nag(298, 11)},
        {"kljuc": "rpm", "deli": 5, "slika": "kazalec.png", "os_slike": [298 * M - kx, 205 * M - ky], "os": [706 * M, 205 * M], "ref": 270, "kot": krog, "nagib": nag(706, -11)},
        {"kljuc": "temp", "deli": 1, "slika": "kazalec_m.png", "os_slike": [995 * M - mx, 172 * M - my], "os": [995 * M, 172 * M], "ref": 270, "kot": {"a0": 220, "razpon": 100, "omeji": 1.2},
         "izrez": [(995 - 80) * M, (172 - 160) * M, (995 + 80) * M, (172 + 19) * M]},
        {"kljuc": "fuel", "deli": 1, "slika": "kazalec_m.png", "os_slike": [995 * M - mx, 172 * M - my], "os": [1153 * M, 172 * M], "ref": 270, "kot": {"a0": 220, "razpon": 100, "omeji": 1.2},
         "izrez": [(1153 - 80) * M, (172 - 160) * M, (1153 + 80) * M, (172 + 19) * M]}]
    for ime in ("pokrov_v", "pokrov_o", "pokrov_m"):
        x, y, im = prosojna(poti[ime]); im.save(os.path.join(cilj, ime + ".png"))
        man["pokrovi"].append({"slika": ime + ".png", "x": x, "y": y})
    ox, oy, oim = prosojna(poti["okenca"], 1)                   # okenci z vrednostjo: narisani nad kazalcem
    pol = int((995 + 1153) / 2 * M) - ox
    for i, kos in enumerate((oim.crop((0, 0, pol, oim.size[1])), oim.crop((pol, 0, oim.size[0], oim.size[1])))):
        b = kos.getbbox()
        kos.crop(b).save(os.path.join(cilj, "okence%d.png" % i))
        man["nad"].append({"slika": "okence%d.png" % i, "x": ox + (pol if i else 0) + b[0], "y": oy + b[1]})
    barva = "#d5d0bc"
    man["napisi"] = [{"kljuc": "trip", "cx": 298 * M, "by": 327 * M, "px": 15 * M, "barva": barva},
                     {"kljuc": "tempC", "cx": 995 * M, "by": 136.28 * M, "px": 14 * M, "barva": barva},
                     {"kljuc": "doseg", "cx": 1153 * M, "by": 136.28 * M, "px": 14 * M, "barva": barva},
                     {"kljuc": "info", "cx": 1074 * M, "by": 370 * M, "px": 15 * M, "barva": barva}]
    json.dump(man, open(os.path.join(cilj, "tema.json"), "w"), ensure_ascii=False, indent=1)
    vel = sum(os.path.getsize(os.path.join(cilj, f)) for f in os.listdir(cilj))
    print(tema, "->", cilj, len(os.listdir(cilj)), "datotek,", vel // 1024, "kB; lučk", len(man["lucke"]), "okna km", okna[0], "kazalec", kim.size, mim.size)
    return poti


if __name__ == "__main__":
    tema = sys.argv[1] if len(sys.argv) > 1 else "original"
    zgradi(tema, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pi", "teme", tema))
