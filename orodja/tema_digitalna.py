#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zgradi paket slik za digitalni temi Retro VFD (vfd) in Minimal Digital (minimal): pi/teme/<tema>/"""
import json, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zajem as Z
from tema_kazalci import LUCKE, shrani_en, odpri, okvir, zaplata
M = Z.MERILO
MIR = {"speed": 0, "rpm": 0, "fuel": 0, "temp": 0, "odo": 0, "trip": 0}
POLNO = {"speed": 180, "rpm": 5, "fuel": 1, "temp": 1, "odo": 0, "trip": 0}
PRAZNE = {"vs": "   ", "vr": "    ", "dTd": "   ", "dFd": "   "}
ZNAKI = "0123456789-"


def barva(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def kos_razlike(bg, sl, x0, y0, x1, y1, prag=1):
    """RGBA izrez slike sl v oknu; prosojno, kjer je enaka ozadju."""
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    k = sl[y0:y1, x0:x1].copy()
    r = np.abs(sl[y0:y1, x0:x1, :3] - bg[y0:y1, x0:x1, :3]).max(axis=2)
    k[:, :, 3] = np.where(r > prag, 255, 0)
    return Image.fromarray(k.astype(np.uint8), "RGBA")


def meje_med(sredine, levo, desno):
    """Meje med sosednjimi deli (na polovici), z robovoma."""
    return [levo] + [(a + b) / 2 for a, b in zip(sredine, sredine[1:])] + [desno]


def zgradi(tema, cilj):
    os.makedirs(cilj, exist_ok=True)
    vfd = tema == "vfd"
    skrito = ("#vOdo,#info" if vfd else "#digiV,#digiRV,#digiO,#dTm,#dFm,#info") + "{visibility:hidden!important}"
    q0 = {"theme": tema, "S": MIR, "lamps": [], "css": skrito, "digits": PRAZNE}
    seznam = [(q0, "ozadje"), (dict(q0, lang="en"), "ozadje_en"), (dict(q0, S=POLNO), "stolpci")] + [(dict(q0, lamps=[l]), "l_" + l) for l in LUCKE]
    if vfd:
        seznam += [(dict(q0, digits={k: c * len(v) for k, v in PRAZNE.items()}), "z%d" % i) for i, c in enumerate(ZNAKI)]
    poti = dict(zip([i for _, i in seznam], Z.vec(seznam)))
    bg = odpri(poti["ozadje"])
    H, W = bg.shape[:2]
    Image.fromarray(bg[:, :, :3].astype(np.uint8), "RGB").save(os.path.join(cilj, "ozadje.png"))
    shrani_en(bg, poti["ozadje_en"], cilj)
    man = {"tema": tema, "vrsta": "digitalna", "velikost": [W, H], "merilo": M, "lucke": {}, "kazalci": [], "pokrovi": [], "napisi": [], "nad": [],
           "celice": [], "stolpci": [], "stevilke": []}
    for l in LUCKE:
        z = zaplata(bg, odpri(poti["l_" + l]))
        if z is None:
            print("  ! lučka brez razlike:", l); continue
        z[2].save(os.path.join(cilj, "l_%s.png" % l)); man["lucke"][l] = [z[0], z[1]]
    # --- stolpci: vsi prižgani proti ugasnjenim; meje med deli na polovici ---
    polni = odpri(poti["stolpci"])
    skupine = [("temp", 1, [929 + 11.2 * i for i in range(12)], 8.6, 138, 18), ("fuel", 1, [1087 + 11.2 * i for i in range(12)], 8.6, 138, 18)]
    if vfd:
        skupine += [("speed", 180, [128 + 11.4 * i for i in range(30)], 8.6, 200, 22), ("rpm", 5, [532 + 24 * i for i in range(15)], 18, 240 - 14 - 10.4 * 14, 14 + 10.4 * 14)]
    for kljuc, deli, xs, w, y, h in skupine:
        rob = 7
        sred = [x + w / 2 for x in xs]
        mj = meje_med(sred, xs[0] - rob, xs[-1] + w + rob)
        x0, y0, x1, y1 = int(mj[0] * M), int((y - rob) * M), int(mj[-1] * M) + 1, int((y + h + rob) * M) + 1
        im = kos_razlike(bg, polni, x0, y0, x1, y1)
        ime = "s_%s.png" % kljuc
        im.save(os.path.join(cilj, ime))
        man["stolpci"].append({"kljuc": kljuc, "deli": deli, "slika": ime, "x": x0, "y": y0, "meje": [0] + [int(round(m * M)) - x0 for m in mj[1:-1]] + [x1 - x0]})
    crna = barva(bg[int(370 * M), int(1074 * M), :3] * 0)
    if vfd:
        # --- 7-segmentne celice: atlas (vrstice = mesta, stolpci = znaki) ---
        slike = [odpri(poti["z%d" % i]) for i in range(len(ZNAKI))]
        for kljuc, x, y, w, h, korak, n in (("speed", 190.2, 46, 68.8, 104, 70, 3), ("rpm", 615.1, 288, 41.9, 64, 44, 4),
                                            ("tempC", 937.6, 72, 29.4, 44, 30, 3), ("doseg", 1095.6, 72, 29.4, 44, 30, 3)):
            rob = min(9.0, (korak - w) / 2 + 3)
            sred = [x + w / 2 + korak * i for i in range(n)]
            mj = meje_med(sred, x - rob, x + korak * (n - 1) + w + rob)
            okna = [[int(mj[i] * M), int((y - rob) * M), int(mj[i + 1] * M) - int(mj[i] * M), int((y + h + rob) * M) + 1 - int((y - rob) * M)] for i in range(n)]
            cw, ch = max(o[2] for o in okna), okna[0][3]
            atlas = Image.new("RGBA", (cw * len(ZNAKI), ch * n), (0, 0, 0, 0))
            for j, s in enumerate(slike):
                for i, o in enumerate(okna):
                    atlas.paste(kos_razlike(bg, s, o[0], o[1], o[0] + o[2], o[1] + o[3]), (j * cw, i * ch))
            ime = "c_%s.png" % kljuc
            atlas.save(os.path.join(cilj, ime))
            man["celice"].append({"kljuc": kljuc, "okna": okna, "celica": [cw, ch], "atlas": ime, "znaki": ZNAKI})
        b = "#63ffe6"
        man["napisi"] = [{"kljuc": "odo_trip", "cx": 298 * M, "by": 262 * M, "px": 19 * M, "barva": b, "lezece": True, "razmik": 2 * M},
                         {"kljuc": "info", "cx": 1074 * M, "by": 370 * M, "px": 15 * M, "barva": b}]
    else:
        b, o = "#d8d8d8", "#ff9a22"
        man["napisi"] = [{"kljuc": "odo_trip", "cx": 502 * M, "by": 293.7 * M, "px": 18 * M, "barva": b, "razmik": 2 * M},
                         {"kljuc": "info", "cx": 1074 * M, "by": 370 * M, "px": 15 * M, "barva": b}]
        man["stevilke"] = [{"kljuc": "speed", "cx": 298.5 * M, "by": 220.6 * M, "px": 140 * M, "krepko": True, "barva": o, "razmik": 4 * M, "sij": [18 * M, .45], "mest": 3},
                           {"kljuc": "rpm", "cx": 705.5 * M, "by": 220.6 * M, "px": 140 * M, "krepko": True, "barva": "#ffffff", "razmik": 4 * M, "sij": [18 * M, .25], "mest": 4},
                           {"kljuc": "tempC", "cx": 995 * M, "by": 117 * M, "px": 40 * M, "krepko": True, "barva": o, "mest": 3, "enota": {"b": "°C", "px": 16 * M, "dx": 4 * M}},
                           {"kljuc": "doseg", "cx": 1153 * M, "by": 117 * M, "px": 40 * M, "krepko": True, "barva": o, "mest": 3, "enota": {"b": "km", "px": 16 * M, "dx": 4 * M}}]
    json.dump(man, open(os.path.join(cilj, "tema.json"), "w"), ensure_ascii=False, indent=1)
    vel = sum(os.path.getsize(os.path.join(cilj, f)) for f in os.listdir(cilj))
    print(tema, "->", len(os.listdir(cilj)), "datotek,", vel // 1024, "kB; lučk", len(man["lucke"]), "celic", len(man["celice"]), "stolpcev", len(man["stolpci"]))


if __name__ == "__main__":
    for tema in (sys.argv[1:] or ["vfd", "minimal"]):
        zgradi(tema, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pi", "teme", tema))
