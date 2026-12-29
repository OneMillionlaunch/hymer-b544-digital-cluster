#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Obstoječe klasične teme z globino: risba, pisave, barve in lučke ostanejo iste, dodajo se plastika, vdolbine in sence kazalcev.
Ploske izvirnike bere iz orodja/teme_ploske/ (glavno retro podobo iz index.html), rezultat je v pi/teme/.
  python3 orodja/poglobi.py <mapa z aplikacijo (stevec_app.py + index.html)> <ciljna mapa, npr. pi/teme>"""
import json, math, os, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
APP, CILJ = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
sys.path.insert(0, APP); sys.argv = sys.argv[:1]
import stevec_app as A
S = 2
VIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "teme_ploske")
sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
rgba = lambda pot: np.asarray(Image.open(pot).convert("RGBA")).astype(np.float32)


class Relief:
    """Vsaka točka končne slike = a · izvirna slika + b. Zato se natanko enako predelajo tudi sličice prižganih lučk."""
    def __init__(s, W, H, svet=1.0):
        s.W, s.H = W, H; s.ww, s.hh = W * S, H * S
        Y, X = np.mgrid[0:s.hh, 0:s.ww].astype(np.float32); s.X, s.Y = (X + .5) / S, (Y + .5) / S
        rng = np.random.default_rng(7)
        def sum_(q):
            a = cv2.GaussianBlur(rng.standard_normal((s.hh, s.ww)).astype(np.float32), (0, 0), q); return a / a.std()
        z = np.clip(sum_(2.3), -1.1, 1.6) * .75 + sum_(1.1) * .25 + sum_(5.5) * .16
        gy, gx = np.gradient(z); l = np.clip(1 + (gx * .35 + gy) * .42, .45, 1.7)
        s.b = ((60 - 17 * s.Y / H + 9 * np.exp(-((s.X - W / 2) / (W * .32)) ** 2 - ((s.Y - 40) / 190) ** 2)) * l * svet)[..., None] * np.array([1, 1, 1.035], np.float32)
        s.a = np.zeros((s.hh, s.ww), np.float32); s.lice = np.zeros((s.hh, s.ww), np.float32)

    def elipsa(s, cx, cy, rx, ry, rez=None):
        def f(e, dx=0, dy=0):
            d = (np.hypot((s.X - cx - dx) / (rx + e), (s.Y - cy - dy) / (ry + e)) - 1) * min(rx + e, ry + e)
            return d if rez is None else np.maximum(d, s.Y - rez - e)
        return f, (cx, cy)

    def okno(s, x0, y0, x1, y1, r):
        def f(e, dx=0, dy=0):
            q = max(2, r + e)
            qx = np.abs(s.X - dx - (x0 + x1) / 2) - (x1 - x0) / 2 - e + q; qy = np.abs(s.Y - dy - (y0 + y1) / 2) - (y1 - y0) / 2 - e + q
            return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - q
        return f, ((x0 + x1) / 2, (y0 + y1) / 2)

    def _senca(s, d1, g, moc, premik):
        n = (d1 < 0).astype(np.float32)
        n = cv2.warpAffine(n, np.float32([[1, 0, g * .5 * S], [0, 1, g * premik * S]]), (s.ww, s.hh))
        return np.clip((1 - moc * (1 - cv2.GaussianBlur(n, (0, 0), g * .5 * S))) * (1 - .5 * np.exp(np.minimum(d1, 0) / (g * .4))), .04, 1)

    def senca(s, oblika, g, moc=.7, premik=1.0):
        """Samo udrta senca znotraj oblike (brez stene)."""
        f, _ = oblika; d = f(0); m = sm(-.6, .6, -d); k = 1 - m + m * s._senca(d, g, moc, premik); s.a *= k; s.b *= k[..., None]

    def vdolbi(s, oblika, stena, rob, lice=0.0, moc=.8, premik=1.5, ton=(1, 1, 1.03), svet=1.0):
        """Dno je izvirna risba; stena in zaobljen rob sta okoli nje. lice = najmanjša svetlost dna, da se senca vidi."""
        f, (cx, cy) = oblika
        dx, dy = -(s.W / 2 - cx) / s.W * stena * 1.1, -(s.H / 2 - 40 - cy) / s.H * stena * .6
        d1, d0 = f(0), f(stena, dx, dy); ton = np.array(ton, np.float32)
        ny, nx = np.gradient(d0 * S); smer = np.clip(ny * .93 + nx * .30, -1, 1)
        k = 1 - .45 * np.exp(-np.maximum(d0, 0) / (rob * 1.1)) * (d0 > 0); s.a *= k; s.b *= k[..., None]
        def cez(m, barva):
            s.a *= 1 - m; s.b = s.b * (1 - m[..., None]) + barva * m[..., None]
        u = np.clip(1 - np.abs(d0 - rob * .5) / (rob * .5), 0, 1) ** .8
        lip = 58 + 62 * smer; lip = lip + np.where(smer > .55, 46 * (smer - .55) / .45, 0) * u
        cez(sm(-.6, .6, rob - d0) * sm(-.6, .6, d0 + .4), (np.clip(lip * svet, 9, 210) * (.45 + .55 * u))[..., None] * ton)
        t = np.clip(-d0 / np.maximum(-d0 + np.maximum(d1, 0), 1e-3), 0, 1)
        cez(sm(-.6, .6, -d0), (31 * svet * (.30 + 1.15 * np.clip(.5 + .62 * smer, 0, 1.1) ** 1.6 * (1.05 - .62 * t)))[..., None] * ton)
        m = sm(-.6, .6, -d1); g = stena + rob
        s.a = s.a * (1 - m) + m * s._senca(d1, g, moc, premik); s.b *= 1 - m[..., None]
        s.lice = s.lice * (1 - m) + lice * m
        s.b += (np.exp(-(d1 / 1.1) ** 2) * np.clip(smer, 0, 1) * 40 * (1 - m))[..., None]

    def tisk(s, slika, x, y, barva):
        """Prosojna risba (L, enote teme) natisnjena na plastiko."""
        m = cv2.resize(slika, (slika.shape[1] * S, slika.shape[0] * S), interpolation=cv2.INTER_CUBIC).clip(0, 1); h, w = m.shape; o = np.s_[y * S:y * S + h, x * S:x * S + w]
        sen = cv2.GaussianBlur(np.roll(m, 3, 0), (0, 0), 2.0); s.b[o] *= (1 - .5 * sen)[..., None]
        s.b[o] = s.b[o] * (1 - m[..., None]) + np.array(barva, np.float32) * m[..., None]

    def koncaj(s):
        v = 1 - .20 * sm(.75, 1.25, np.hypot((s.X - s.W / 2) / (s.W * .56), (s.Y - s.H / 2) / (s.H * .72))); s.a *= v; s.b *= v[..., None]
        r = lambda q: cv2.resize(q, (s.W, s.H), interpolation=cv2.INTER_AREA); s.a, s.b, s.lice = r(s.a), r(s.b), r(s.lice)

    def slika(s, im, x=0, y=0):
        """im (RGB, 0..255) z levim zgornjim kotom na (x, y) -> predelana."""
        h, w = im.shape[:2]; x, y = int(x), int(y)
        X0, Y0, X1, Y1 = max(0, x), max(0, y), min(s.W, x + w), min(s.H, y + h); o = np.s_[Y0:Y1, X0:X1]; q = np.s_[Y0 - y:Y1 - y, X0 - x:X1 - x]
        out = im.copy(); l = s.lice[o][..., None]; i = 255 - (255 - im[q]) * (255 - l) / 255
        out[q] = i * s.a[o][..., None] + s.b[o]; return out.clip(0, 255)


def shrani_s(mapa, ime, im): Image.fromarray(im.clip(0, 255).astype(np.uint8), "RGBA" if im.shape[2] == 4 else "RGB").save(os.path.join(mapa, ime))


def senca_kazalca(mapa, ime, blur=3.6, moc=.95):
    im = Image.open(os.path.join(mapa, ime)).convert("RGBA"); r = 14
    a = np.zeros((im.size[1] + 2 * r, im.size[0] + 2 * r), np.float32); a[r:-r, r:-r] = np.asarray(im)[..., 3]
    a = np.where(a > 110, a, 0); a = cv2.GaussianBlur(a, (0, 0), blur) * moc                     # sij kazalca ne meče sence
    q = np.zeros(a.shape + (4,), np.float32); q[..., 3] = a; shrani_s(mapa, ime.replace(".png", "_senca.png"), q)
    return r


def pretvori(tema, W, H, ox, oy, relief, velik=(5, 12), mali=(3, 7), pred=None):
    """Prebere paket teme, zamakne koordinate za (ox, oy) in vse slike ozadja in lučk pošlje skozi relief."""
    vir, cilj = os.path.join(VIR, tema), os.path.join(CILJ, tema); os.makedirs(cilj, exist_ok=True)
    T = json.load(open(os.path.join(vir, "tema.json"))); w0, h0 = T["velikost"]; T["velikost"] = [W, H]
    bg = np.zeros((H, W, 3), np.float32); bg[oy:oy + h0, ox:ox + w0] = rgba(os.path.join(vir, "ozadje.png"))[..., :3]
    if pred: pred(bg)
    relief.koncaj(); shrani_s(cilj, "ozadje.png", relief.slika(bg))
    for k, (x, y) in T["lucke"].items():
        im = rgba(os.path.join(vir, "l_%s.png" % k))
        polna = (im[..., 3] > 250).mean() > .25                                            # izrez ozadja (ne prosojen simbol)
        if polna:
            im[..., :3] = relief.slika(im[..., :3], x + ox, y + oy)
        shrani_s(cilj, "l_%s.png" % k, im); T["lucke"][k] = [x + ox, y + oy]
    prem = lambda p: [p[0] + ox, p[1] + oy]
    for z in T["kazalci"]:
        Image.open(os.path.join(vir, z["slika"])).save(os.path.join(cilj, z["slika"])); r = senca_kazalca(cilj, z["slika"])
        v = z["kljuc"] in ("speed", "rpm") and "_m" not in z["slika"]; d = velik if v else mali
        z["senca"] = {"slika": z["slika"].replace(".png", "_senca.png"), "os_slike": [q + r for q in z["os_slike"]], "dx": d[0], "dy": d[1]}
        z["os"] = prem(z["os"])
        if "izrez" in z: z["izrez"] = prem(z["izrez"][:2]) + prem(z["izrez"][2:])
        if "nagib" in z: z["nagib"]["izvor"] = prem(z["nagib"]["izvor"])
    for sk in ("pokrovi", "nad", "stolpci"):
        for z in T.get(sk, []):
            im = rgba(os.path.join(vir, z["slika"]))
            if sk != "stolpci" and im.shape[1] > 100: im[..., :3] = relief.slika(im[..., :3], z["x"] + ox, z["y"] + oy)
            shrani_s(cilj, z["slika"], im); z["x"] += ox; z["y"] += oy
    for z in T.get("napisi", []) + T.get("stevilke", []): z["cx"] += ox; z["by"] += oy
    if T.get("odo"):
        im = rgba(os.path.join(vir, "odo.png")); cw, ch = T["odo"]["celica"]; h = np.arange(im.shape[0]) % ch
        t = (h + .5) / ch * 2 - 1; valj = np.sqrt(np.maximum(1 - (t * .93) ** 2, 0)) * np.where(t < -.6, .75, 1)
        l = 30 * valj[:, None, None]; im[..., :3] = (255 - (255 - im[..., :3]) * (255 - 34) / 255) * (.12 + .95 * valj[:, None, None]); shrani_s(cilj, "odo.png", im[..., :3])
        T["odo"]["okna"] = [prem(o[:2]) + o[2:] for o in T["odo"]["okna"]]
    json.dump(T, open(os.path.join(cilj, "tema.json"), "w"), indent=1, ensure_ascii=False); print(tema, "ok")
    return cilj, T


def original():
    W, H = 1922, 620; R = Relief(W, H)
    bg = rgba(os.path.join(VIR, "original", "ozadje.png"))[..., :3]
    for o in ((20, 30, 129, 590), (1428, 30, 1902, 289), (1428, 318, 1902, 590)): R.vdolbi(R.okno(*o, 8), 5, 5, lice=16)
    for cx, k in ((455, 0), (1102, 1)): R.vdolbi(R.elipsa(cx, 318, 246, 251.5), 17, 10, lice=17, moc=.72, premik=.85)
    for z in ((1484, 184, 1600, 219), (1729, 184, 1845, 219)): R.senca(R.okno(*z, 6), 6, .8)
    q = bg[238:396, 733:825].max(2); R.tisk(((q - 60) / 120).clip(0, 1), 733, 238, (196, 192, 178))                    # avtodom, natisnjen na plastiko
    pretvori("original", W, H, 0, 0, R)
    # navigacija: ista plošča, namesto velikih merilnikov eno vgreznjeno okno za zemljevid
    N = Relief(W, H); N.vdolbi(N.okno(160, 30, 1396, 590, 12), 8, 6, lice=6); N.koncaj()
    shrani_s(os.path.join(CILJ, "original"), "nav_plosca.png", N.slika(np.zeros((H, W, 3), np.float32))[:, 140:1414])


def kamper():
    ox, oy = 40, 22; W, H = 2048 + 2 * ox, 690 + 2 * oy; R = Relief(W, H)
    R.vdolbi(R.okno(ox - 8, oy - 8, ox + 2056, oy + 591, 26), 8, 7, lice=4, moc=.6)
    R.vdolbi(R.okno(ox + 60, oy + 612, ox + 1990, oy + 670 + 6, 22), 5, 5, lice=12)
    for cx, cy, r in ((334, 296, 282), (1707, 294, 277)): R.vdolbi(R.elipsa(ox + cx, oy + cy, r, 286 if cx < 900 else 284), 11, 6, lice=30, premik=1.1, moc=.75)
    for o in ((626, 20, 1019, 87), (1075, 20, 1445, 87), (217, 456, 463, 528)): R.senca(R.okno(ox + o[0], oy + o[1], ox + o[2], oy + o[3], 12), 8, .85)
    pretvori("kamper", W, H, ox, oy, R)


def lok():
    ox, oy = 32, 24; W, H = 2048 + 2 * ox, 620 + 2 * oy; R = Relief(W, H)
    for o in ((16, -7, 462, 494), (494, -7, 1636, 506), (1662, -7, 2034, 494), (100, 534, 1948, 612)):
        R.vdolbi(R.okno(ox + o[0], oy + o[1], ox + o[2], oy + o[3], 18), 8, 6, lice=30, premik=.9, moc=.75)
    for o in ((39, 317, 440, 384), (39, 408, 440, 475), (870, 393, 1200, 487)): R.senca(R.okno(ox + o[0], oy + o[1], ox + o[2], oy + o[3], 12), 9, .9)
    pretvori("lok", W, H, ox, oy, R)


def retro():
    """Glavna podoba nima paketa: sestavi ga iz slik, ki jih nariše glavni risar."""
    W, H, oy = 1922, 620, 31; cilj = os.path.join(CILJ, "retroskin"); os.makedirs(cilj, exist_ok=True)
    r = A.Risar(W, 720, {}); f = lambda im: np.asarray(im.convert("RGB")).astype(np.float32)
    sx, sy = r.sx, r.sy; raz = sy / sx; R = Relief(W, H)
    P = [(54, 70, 200, 551), (218, 70, 784, 551), (792, 70, 1327, 551), (1343, 70, 1866, 288), (1343, 301, 1866, 551)]
    R.vdolbi(R.okno(5, 36, 1907, 584, 44), 6, 6, moc=.25, premik=.6)
    for o in P: R.senca(R.okno(o[0] + 5, o[1] + 5, o[2] - 5, o[3] - 5, 9), 12, .72, 1.1)
    for cx, rx in ((503.5, 237), (1060, 232)):
        R.vdolbi(R.elipsa(cx, 326, rx, rx * raz, 547), 7, 5, lice=10, ton=(.92, .98, 1.08), premik=.9, moc=.6)
    for o in ((1415, 234, 1553, 270), (1667, 234, 1816, 270)): R.senca(R.okno(*o, 8), 6, .7)
    for x in (1382, 1537, 1692):
        for y in (280 + 40, 280 + 126): R.senca(R.okno(x, y, x + 135, y + 71, 8), 8, .8)
    R.koncaj()
    pol = np.zeros((H, W, 3), np.float32); pol[oy:oy + r.h] = f(r.bg_off)
    shrani_s(cilj, "ozadje.png", R.slika(pol)); L = {}
    for k, o in r.lucka_okno.items():
        im = np.maximum(f(r.lucka_kos[k]), f(r.bg_off.crop(o))); shrani_s(cilj, "l_%s.png" % k, R.slika(im, o[0], o[1] + oy)); L[k] = [o[0], o[1] + oy]
    im_ = {"kazalec.png": r.k_velik, "kazalec_m.png": r.k_mali, "pokrov.png": r.pokrov, "pokrov_m.png": r.pokrov_m}
    OB = {}
    for n, im in im_.items():                                  # kazalec obrezan na vidni del (hitrejše vrtenje)
        OB[n] = im.getchannel("A").point(lambda v: 255 if v > 3 else 0).getbbox() if n.startswith("kaz") else (0, 0) + im.size
        im.crop(OB[n]).save(os.path.join(cilj, n))
    kot = lambda a: (lambda t: t + 360 * round((a - t) / 360))(math.degrees(math.atan2(raz * math.sin(math.radians(a)), math.cos(math.radians(a)))))
    K, PK = [], []
    for k, deli, cx, cy, tab, v, zam in (("speed", 180, 489, 268, [(i / (len(A.SPDA) - 1), a) for i, a in enumerate(A.SPDA)], 1, 7.36),
                                         ("rpm", 5, 1029, 268, [(i / (len(A.RPMA) - 1), a) for i, a in enumerate(A.RPMA)], 1, 7.36),
                                         ("temp", 1, 1439, 164, [(i / 6, 204 + 132 * i / 6) for i in range(8)], 0, 12.9), ("fuel", 1, 1692, 164, [(i / 6, 204 + 132 * i / 6) for i in range(7)], 0, 12.9)):
        n = "kazalec.png" if v else "kazalec_m.png"; q = senca_kazalca(cilj, n, 3.6 if v else 2.2); c = im_[n].size[0] / 2; p = im_["pokrov.png" if v else "pokrov_m.png"].size[0] / 2
        X, Y = cx * sx, cy * sy + oy
        K.append({"kljuc": k, "deli": deli, "slika": n, "os_slike": [c - OB[n][0], c - OB[n][1]], "os": [X, Y], "ref": 0, "kot": {"a0": 0, "razpon": 1, "omeji": 1, "tabela": [[x, kot(a) + zam] for x, a in tab]},
                  "senca": {"slika": n.replace(".png", "_senca.png"), "os_slike": [c - OB[n][0] + q, c - OB[n][1] + q], "dx": 5 if v else 3, "dy": 12 if v else 6}})
        PK.append({"slika": "pokrov.png" if v else "pokrov_m.png", "x": round(X - p), "y": round(Y - p)})
    # kilometri: vrteči se valji v istih okencih
    cw, ch = 26, int(round(30 * sy)); t = (np.arange(ch * 4) + .5) / (ch * 4) * 2 - 1; valj = np.sqrt(np.maximum(1 - (t * .95) ** 2, 0)) * np.where(t < -.6, .75, 1)
    at = Image.new("RGB", (cw * 10, ch * 6)); okna = []
    for i, (x, w, cx) in enumerate(A.ODO_X):
        ow = int(round(w * sx)); okna.append([int(round(x * sx)), int(round(361 * sy)) + oy, ow, ch])
        for c in range(10):
            im = Image.new("RGB", (ow * 4, ch * 4), (40, 41, 44)); ImageDraw.Draw(im).text(((cx - x) * sx * 4, ch * 2), str(c), font=A.pisava(31 * sy * 4), fill="#f4f4f4", anchor="mm")
            a = f(im) * valj[:, None, None]; a[:, :3] *= .4; a[:, -3:] *= .4; at.paste(Image.fromarray(a.astype(np.uint8)).resize((ow, ch), Image.LANCZOS), (c * cw, i * ch))
    at.save(os.path.join(cilj, "odo.png"))
    nap = lambda kljuc, cx, by, px, b: {"kljuc": kljuc, "cx": cx * sx, "by": by * sy + oy, "px": px * sy, "barva": b, "ozka": True}
    T = {"tema": "retroskin", "vrsta": "kazalci", "velikost": [W, H], "merilo": 1.55, "lucke": L, "kazalci": K, "pokrovi": PK, "nad": [], "odo": {"okna": okna, "celica": [cw, ch]},
         "napisi": [nap("trip", 491, 425, 23, "#dcecf2"), nap("tempC", 1443, 212, 25, "#eaf7ff"), nap("doseg", 1692, 212, 25, "#eaf7ff"), nap("info", 1567, 451, 23, "#eaf7ff")]}
    json.dump(T, open(os.path.join(cilj, "tema.json"), "w"), indent=1, ensure_ascii=False); print("retro ok")


retro(); original(); kamper(); lok()
