#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zgradi paket slik za temi Osrednji merilnik (center) in Odprti loki (arcs): pi/teme/<tema>/"""
import json, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zajem as Z
from tema_kazalci import LUCKE, shrani_en, SAMO, odpri, zaplata, prosojna
from tema_digitalna import kos_razlike
M = Z.MERILO
MIR = {"speed": 0, "rpm": 0, "fuel": 0, "temp": 0, "odo": 0, "trip": 0}
SKRITO = {"center": "#c1ptr,#c1prog,#c1tA,#c1fA,#c1spd,#c1trip,#c1avg,#c1time,#c1rng,#c1info,#c1tV,#c1fV,#c1odo,#c1out,#c1egt",
          "arcs": "#a2sp,#a2rp,#a2spd,#a2rpm,#a2trip,#a2rng,#a2tV,#a2fV,#a2oV,#a2odo"}
POLNO = {"center": ("#c1ptr,#c1spd,#c1trip,#c1avg,#c1time,#c1rng,#c1info,#c1tV,#c1fV,#c1odo,#c1out,#c1egt", {"rpm": 5, "temp": 1, "fuel": 1}),
         "arcs": ("#a2spd,#a2rpm,#a2trip,#a2rng,#a2tV,#a2fV,#a2oV,#a2odo", {"speed": 180, "rpm": 5})}


def zgradi(tema, cilj):
    os.makedirs(cilj, exist_ok=True)
    hid = lambda sel: sel + "{visibility:hidden!important}"
    q0 = {"theme": tema, "S": MIR, "lamps": [], "css": hid(SKRITO[tema])}
    seznam = [(q0, "ozadje"), (dict(q0, lang="en"), "ozadje_en"), (dict(q0, S=dict(MIR, **POLNO[tema][1]), css=hid(POLNO[tema][0])), "polno")] + [(dict(q0, lamps=[l]), "l_" + l) for l in LUCKE]
    if tema == "center":
        seznam.append(({"theme": tema, "S": dict(MIR, rpm=2.5), "lamps": [], "css": SAMO % ("#c1ptr", "#c1ptr")}, "kazalec"))
    poti = dict(zip([i for _, i in seznam], Z.vec(seznam)))
    bg, polno = odpri(poti["ozadje"]), odpri(poti["polno"])
    H, W = bg.shape[:2]
    Image.fromarray(bg[:, :, :3].astype(np.uint8), "RGB").save(os.path.join(cilj, "ozadje.png"))
    shrani_en(bg, poti["ozadje_en"], cilj)
    man = {"tema": tema, "vrsta": "plasti", "plasti": True, "velikost": [W, H], "merilo": M, "lucke": {}, "kazalci": [], "pokrovi": [], "napisi": [], "nad": [],
           "loki": [], "stevilke": []}
    for l in LUCKE:
        z = zaplata(bg, odpri(poti["l_" + l]))
        if z is None:
            print("  ! lučka brez razlike:", l); continue
        z[2].save(os.path.join(cilj, "l_%s.png" % l)); man["lucke"][l] = [z[0], z[1]]

    def lok(ime, okno, sredisce, a0, a1, **vec):
        x0, y0, x1, y1 = [int(v * M) for v in okno]
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
        im = kos_razlike(bg, polno, x0, y0, x1, y1)
        assert im.getchannel("A").getbbox(), ("prazen lok", ime)
        im.save(os.path.join(cilj, ime))
        return dict({"slika": ime, "x": x0, "y": y0, "sredisce": [sredisce[0] * M, sredisce[1] * M], "a0": a0, "a1": a1}, **vec)

    N = lambda kljuc, x, y, px, barva, por=None, krepko=False: dict({"kljuc": kljuc, "cx": x * M, "by": y * M, "px": px * M, "barva": barva, "krepko": krepko}, **({"por": por} if por else {}))
    if tema == "center":
        kx, ky, kim = prosojna(poti["kazalec"]); kim.save(os.path.join(cilj, "kazalec.png"))
        man["kazalci"] = [{"kljuc": "rpm", "deli": 5, "slika": "kazalec.png", "os_slike": [620 * M - kx, 218 * M - ky], "os": [620 * M, 218 * M], "ref": 270,
                           "kot": {"a0": 150, "razpon": 240, "omeji": 1.0},
                           "lok": lok("lok_obrati.png", (620 - 146, 218 - 146, 620 + 146, 218 + 146), (620, 218), 150, 390, prag=.02)}]
        man["loki"] = [lok("lok_temp.png", (905 - 66, 205 - 66, 905 + 66, 205 + 66), (905, 205), 135, 405, kljuc="temp", deli=1, najmanj=.01),
                       lok("lok_gorivo.png", (1080 - 66, 205 - 66, 1080 + 66, 205 + 66), (1080, 205), 135, 405, kljuc="fuel", deli=1, najmanj=.01)]
        man["stevilke"] = [{"kljuc": "speed", "cx": 620 * M, "by": 244 * M, "px": 78 * M, "krepko": True, "barva": "#ffffff", "mest": 3}]
        man["napisi"] = [N("trip_km", 414, 146, 21, "#e8e8e8", "d", True), N("max", 414, 182, 21, "#e8e8e8", "d", True), N("cas", 414, 218, 21, "#e8e8e8", "d", True),
                         N("doseg", 414, 254, 21, "#e8e8e8", "d", True), N("info34", 132, 295, 15, "#dddddd", "l"),
                         N("temp_v", 905, 225, 34, "#ffffff", None, True), N("gorivo_v", 1080, 225, 34, "#ffffff", None, True),
                         N("odo_t", 150, 364, 22, "#dddddd", "l"), N("zunaj", 620, 364, 22, "#dddddd"), N("egt", 1090, 364, 22, "#dddddd", "d")]
    else:
        man["loki"] = [lok("lok_hitrost.png", (120, 20, 215, 400), (620, 214), 157, 201, kljuc="speed", deli=180, prag=.5,
                           risan={"r": 470 * M, "sirina": 9 * M, "preliv": [[0, "#1e6dff"], [1, "#7fd2ff"]], "sij": [8 * M, "#3c8cff"]}),
                       lok("lok_obrati.png", (1025, 20, 1120, 400), (620, 214), 23, -21, kljuc="rpm", deli=5, prag=.02,
                           risan={"r": 470 * M, "sirina": 9 * M, "preliv": [[0, "#1e6dff"], [.75, "#7fd2ff"], [.86, "#ff4a2a"]], "sij": [8 * M, "#3c8cff"]})]
        man["stevilke"] = [{"kljuc": "speed", "cx": 250 * M, "by": 236 * M, "px": 88 * M, "barva": "#ffffff", "mest": 3, "por": "l"},
                           {"kljuc": "rpm", "cx": 990 * M, "by": 236 * M, "px": 88 * M, "barva": "#ffffff", "mest": 4, "por": "d"}]
        man["napisi"] = [N("trip", 252, 296, 17, "#8fb6e6", "l"), N("doseg_d", 990, 296, 17, "#8fb6e6", "d"),
                         N("tempC", 470, 124, 26, "#e8f2ff", None, True), N("gorivo_p", 770, 124, 26, "#e8f2ff", None, True),
                         N("zunaj_v", 470, 324, 26, "#e8f2ff", None, True), N("odo_s", 770, 324, 26, "#e8f2ff", None, True)]
    json.dump(man, open(os.path.join(cilj, "tema.json"), "w"), ensure_ascii=False, indent=1)
    vel = sum(os.path.getsize(os.path.join(cilj, f)) for f in os.listdir(cilj))
    print(tema, "->", len(os.listdir(cilj)), "datotek,", vel // 1024, "kB; lučk", len(man["lucke"]))


if __name__ == "__main__":
    for tema in (sys.argv[1:] or ["center", "arcs"]):
        zgradi(tema, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pi", "teme", tema))
