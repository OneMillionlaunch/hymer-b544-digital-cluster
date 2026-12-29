#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tema »Globina 3D«: merilniki so vgreznjeni v zrnato plastiko (rob, stena, senca), kazalci mečejo senco.
Vse je izrisano tukaj (brez tujih slik), le lučke so retro simboli iz teme arcs. Pisava številk: Michroma (OFL).
  python3 orodja/tema_globina.py <michroma.ttf>   -> pi/teme/globina/"""
import json, math, os, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
TU = os.path.dirname(os.path.abspath(__file__))
CILJ = os.path.join(TU, "..", "pi", "teme", "globina")
LUC = os.path.join(TU, "..", "pi", "teme", "arcs")
PIS = sys.argv[1]
W, H, S = 1922, 620, 2                                   # velikost teme in nadvzorčenje
WW, HH = W * S, H * S
os.makedirs(CILJ, exist_ok=True)
Y, X = np.mgrid[0:HH, 0:WW].astype(np.float32)
X = (X + .5) / S; Y = (Y + .5) / S
KREM, SIVA, RDECA, ORANZNA = (240, 236, 224), (170, 168, 160), (222, 44, 28), (255, 92, 26)
SREDINA = (W / 2, H / 2)
blur = lambda a, s: cv2.GaussianBlur(a, (0, 0), s * S)
sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def krog(cx, cy, r, rez=None, zaob=26.0):
    """Razdalja do roba (negativna znotraj); rez = ravna spodnja stranica (kot pri tovarniških števcih)."""
    d = np.hypot(X - cx, Y - cy) - r
    if rez is not None:
        e = Y - rez
        h = np.maximum(zaob - np.abs(d - e), 0) / zaob
        d = np.maximum(d, e) + h * h * zaob * .25
    return d


def okno(x0, y0, x1, y1, r):
    qx = np.abs(X - (x0 + x1) / 2) - (x1 - x0) / 2 + r
    qy = np.abs(Y - (y0 + y1) / 2) - (y1 - y0) / 2 + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


# ---------------- plošča: zrnata plastika ----------------
rng = np.random.default_rng(7)
def sum_(s):
    a = cv2.GaussianBlur(rng.standard_normal((HH, WW)).astype(np.float32), (0, 0), s)
    return a / a.std()
zrno = np.clip(sum_(2.3), -1.1, 1.6) * .75 + sum_(1.1) * .25 + sum_(5.5) * .16
gy, gx = np.gradient(zrno)
luc = np.clip(1 + (-gx * .35 + -gy * 1.0) * -.42, .45, 1.7)
osn = 60 - 17 * (Y / H) + 9 * np.exp(-((X - W / 2) / 620) ** 2 - ((Y - 40) / 190) ** 2)
P = (osn * luc)[..., None] * np.array([1.0, 1.0, 1.035], np.float32)


def vdolbi(P, f, globina, lice, rob=9.0, stena=(30, 30, 32)):
    """Vdolbina: f(dx, dy, skrci) vrne razdaljo oblike. Dno je manjše in premaknjeno proti sredini zaslona (globina)."""
    d0 = f(0, 0, 0)
    ys, xs = np.where(d0 < 0)
    cx, cy = X[0, int(xs.mean())], Y[int(ys.mean()), 0]
    dx, dy = (SREDINA[0] - cx) / W * globina * 1.1, (SREDINA[1] - 60 - cy) / H * globina * .8
    d1 = f(dx, dy, globina)
    ny, nx = np.gradient(d0 * S)
    smer = np.clip(ny * .93 + nx * .30, -1, 1)              # +1 spodnji/desni rob (gleda proti luči), -1 zgornji
    # mehka senca, ki jo rob meče po plošči okoli odprtine
    P = P * (1 - .42 * np.exp(-np.maximum(d0, 0) / 9) * (d0 > 0))[..., None]
    # zaobljen rob (ustnica)
    u = np.clip(1 - np.abs(d0 - rob * .5) / (rob * .5), 0, 1) ** .8
    lip = 58 + 62 * smer
    lip = np.where(smer > .55, lip + 46 * (smer - .55) / .45 * sm(.55, 1, u), lip)
    m = sm(-.6, .6, rob - d0) * sm(-.6, .6, d0 + .4)
    P = P * (1 - m[..., None]) + (np.clip(lip, 9, 200) * (.45 + .55 * u))[..., None] * m[..., None] * np.array([1, 1, 1.03], np.float32)
    # stena
    t = np.clip(-d0 / np.maximum(-d0 + np.maximum(d1, 0), 1e-3), 0, 1)
    w = np.array(stena, np.float32) * (.30 + 1.15 * np.clip(.5 + .62 * smer, 0, 1.1) ** 1.6 * (1.05 - .62 * t))[..., None]
    m = sm(-.6, .6, -d0)[..., None]
    P = P * (1 - m) + w * m
    # dno z udrto senco: temneje ob robu, predvsem zgoraj
    dol = cv2.warpAffine((d0 < 0).astype(np.float32), np.float32([[1, 0, globina * .55 * S], [0, 1, globina * 1.55 * S]]), (WW, HH))
    senca = 1 - .80 * (1 - blur(dol, globina * .55))
    kot = 1 - .55 * np.exp(np.minimum(d1, 0) / (globina * .42))
    L = lice.astype(np.float32) * np.clip(senca * kot, .05, 1)[..., None]
    m = sm(-.6, .6, -d1)[..., None]
    P = P * (1 - m) + L * m
    # tanka svetla črta na stiku dna in stene spodaj
    c = np.exp(-(d1 / 1.1) ** 2) * np.clip(smer, 0, 1) * 46
    return P + c[..., None], (dx, dy)


def pis(px): return ImageFont.truetype(PIS, int(round(px * S)))


class Risba:
    """Prozorna plast z oznakami (tisk na številčnici)."""
    def __init__(self): self.im = Image.new("RGBA", (WW, HH), (0, 0, 0, 0)); self.d = ImageDraw.Draw(self.im)
    def crtica(self, cx, cy, r0, r1, kot, s0, s1, b):
        a = math.radians(kot); c, s = math.cos(a), math.sin(a); n = (-s, c)
        t = [(cx + r0 * c + n[0] * s0 / 2, cy + r0 * s + n[1] * s0 / 2), (cx + r1 * c + n[0] * s1 / 2, cy + r1 * s + n[1] * s1 / 2),
             (cx + r1 * c - n[0] * s1 / 2, cy + r1 * s - n[1] * s1 / 2), (cx + r0 * c - n[0] * s0 / 2, cy + r0 * s - n[1] * s0 / 2)]
        self.d.polygon([(x * S, y * S) for x, y in t], fill=b + (255,))
    def napis(self, x, y, b, px, barva, krepko=.0, sidro="mm"):
        self.d.text((x * S, y * S), b, font=pis(px), fill=barva + (255,), anchor=sidro, stroke_width=int(round(krepko * S)), stroke_fill=barva + (255,))
    def lok(self, cx, cy, r, a0, a1, sir, b):
        self.d.arc([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], a0, a1, fill=b + (255,), width=int(sir * S))


def natisni(P, R):
    """Tisk dobi komaj viden odmik sence, da ni kot nalepka."""
    a = np.asarray(R.im).astype(np.float32); al = a[..., 3:] / 255
    s = cv2.warpAffine(al[..., 0], np.float32([[1, 0, 1.2 * S], [0, 1, 2.0 * S]]), (WW, HH))
    P = P * (1 - .55 * blur(s, 1.0))[..., None]
    return P * (1 - al) + a[..., :3] * al


def lice(cx, cy, r, rob=None):
    """Črna številčnica: rahlo svetlejša na sredini, notranji krog je še enkrat poglobljen."""
    q = np.hypot(X - cx, Y - cy)
    g = 46 - 20 * np.clip(q / r, 0, 1) ** 1.6 + sum_(.8) * .55
    if rob:
        n = (Y - cy) / np.maximum(q, 1)
        g = g * np.where(q < rob, .80, 1.0) + np.exp(-((q - rob) / 1.3) ** 2) * (10 + 22 * n) - 9 * np.exp(-np.maximum(rob - q, 0) / 9) * (q < rob) * (n < 0) * -n
    return np.maximum(g, 2)[..., None] * np.array([1.0, 1.0, 1.02], np.float32)


# ---------------- razporeditev ----------------
VEL = {"speed": (560, 292), "rpm": (1362, 292)}; RV, REZ = 268, 487
MAL = {"temp": (150, 212), "fuel": (1772, 212)}; RM = 122
GV, GM = 20.0, 13.0
os_ = {}
for k, (cx, cy) in VEL.items():
    f = lambda dx, dy, s, cx=cx, cy=cy: krog(cx + dx, cy + dy, RV - s, REZ + dy - s * .8)
    ddx, ddy = (SREDINA[0] - cx) / W * GV * 1.1, (SREDINA[1] - 60 - cy) / H * GV * .8
    P, _ = vdolbi(P, f, GV, lice(cx + ddx, cy + ddy, RV, 106), 10)
    os_[k] = (cx + ddx, cy + ddy)
for k, (cx, cy) in MAL.items():
    f = lambda dx, dy, s, cx=cx, cy=cy: krog(cx + dx, cy + dy, RM - s)
    ddx, ddy = (SREDINA[0] - cx) / W * GM * 1.1, (SREDINA[1] - 60 - cy) / H * GM * .8
    P, _ = vdolbi(P, f, GM, lice(cx + ddx, cy + ddy, RM), 8)
    os_[k] = (cx + ddx, cy + ddy)
steklo = np.full((HH, WW, 3), (11, 13, 14), np.float32) + sum_(.8)[..., None] * .4
PASOVA = ((30, 517, 944, 599), (978, 517, 1892, 599))
OKNA = [(b, 11, 30) for b in PASOVA] + [((62, 372, 238, 424), 8, 12), ((1684, 372, 1860, 424), 8, 12), ((864, 96, 1058, 432), 12, 20)]
for (x0, y0, x1, y1), g, r in OKNA:
    f = lambda dx, dy, s, b=(x0, y0, x1, y1), r=r: okno(b[0] + s + dx, b[1] + s + dy, b[2] - s + dx, b[3] - s + dy, max(3, r - s * .6))
    P, _ = vdolbi(P, f, g, steklo, 7)

# ---------------- oznake ----------------
R = Risba()
RN = RV - GV
cx, cy = os_["speed"]
for v in range(0, 181, 5):
    a = 150 + v / 180 * 240
    if v % 20 == 0: R.crtica(cx, cy, RN - 32, RN - 9, a, 4.2, 6.6, KREM)
    elif v % 10 == 0: R.crtica(cx, cy, RN - 25, RN - 9, a, 2.6, 3.8, KREM)
    else: R.crtica(cx, cy, RN - 18, RN - 9, a, 1.4, 1.8, SIVA)
    if v % 20 == 0:
        q = RN - 62 - (6 if v >= 100 else 0); b = math.radians(a)
        R.napis(cx + q * math.cos(b), cy + q * math.sin(b), str(v), 25, KREM, .75)
R.napis(cx, cy - 92, "km/h", 14, SIVA, .1)
cx, cy = os_["rpm"]
R.lok(cx, cy, RN - 9, 150 + 4.2 / 5 * 240, 390, 15, RDECA)
for i in range(0, 51):
    a = 150 + i / 50 * 240; b = KREM
    if i % 10 == 0: R.crtica(cx, cy, RN - 32, RN - 9, a, 4.2, 6.6, b)
    elif i % 5 == 0: R.crtica(cx, cy, RN - 25, RN - 9, a, 2.6, 3.8, b)
    else: R.crtica(cx, cy, RN - 18, RN - 9, a, 1.4, 1.8, SIVA if i < 42 else (60, 14, 10))
    if i % 10 == 0:
        q = RN - 60; b = math.radians(a)
        R.napis(cx + q * math.cos(b), cy + q * math.sin(b), str(i // 10), 31, KREM, .8)
R.napis(cx, cy - 92, "x1000 /min", 13, SIVA, .1)
f = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-BoldItalic.ttf", 34 * S)      # napis kot na ostalih temah
R.d.text(((cx + 28) * S, (cy + 131) * S), "HYMER", font=f, fill=KREM + (255,), anchor="mm")
for i in range(3):
    x, y = cx - 84 - i * 4.4, cy + 119.5 + i * 9.5
    R.d.polygon([(p * S, q * S) for p, q in ((x + 3, y), (x + 47, y), (x + 44.6, y + 5), (x + .6, y + 5))], fill=KREM + (255,))
for k in MAL:
    cx, cy = os_[k]; q = RM - GM
    ra = (150 + .82 * 240, 390) if k == "temp" else (150, 150 + .14 * 240)
    R.lok(cx, cy, q - 7, ra[0], ra[1], 9, RDECA)
    for i in range(0, 9):
        a = 150 + i * 30
        R.crtica(cx, cy, q - (23 if i % 4 == 0 else 16), q - 7, a, 3.0 if i % 4 == 0 else 1.8, 4.4 if i % 4 == 0 else 2.2, KREM)
    for t, a in zip(("C", "H") if k == "temp" else ("E", "F"), (150, 390)):
        b = math.radians(a); R.napis(cx + (q - 38) * math.cos(b), cy + (q - 38) * math.sin(b), t, 17, KREM, .3)
P = natisni(P, R)

# ikoni v malih merilnikih: iz retro lučk, obarvani kot tisk
def simbol(ime): im = Image.open(os.path.join(LUC, "l_%s.png" % ime)).convert("RGBA"); return im.crop(im.getbbox())
def zlij(P, im, x, y):
    a = np.asarray(im).astype(np.float32); h, w = a.shape[:2]; al = a[..., 3:] / 255
    P[y:y + h, x:x + w] = P[y:y + h, x:x + w] * (1 - al) + a[..., :3] * al
for k, ime in (("temp", "temp"), ("fuel", "gorivo")):
    s = np.asarray(simbol(ime)).astype(np.float32); v = s[..., :3].max(2) * s[..., 3] / 255
    m = np.clip((v - 95) / 90, 0, 1); ys, xs = np.where(m > .3); m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h = 27 * S; w = round(m.shape[1] * h / m.shape[0]); m = np.clip(cv2.resize(m, (w, h), interpolation=cv2.INTER_CUBIC), 0, 1)
    im = Image.fromarray(np.dstack([np.full((h, w, 3), KREM, np.uint8), (m * 235).astype(np.uint8)]), "RGBA")
    zlij(P, im, int(os_[k][0] * S - w / 2), int((os_[k][1] + 58) * S - h / 2))

# ---------------- števec kilometrov: vrteči se valji ----------------
ox0, oy0, cw, ch, raz = os_["speed"][0] - 6 * 30 / 2, os_["speed"][1] + 86, 28, 37, 30
sx, sy = int(round(ox0)), int(round(oy0))
f = lambda dx, dy, s: okno(sx - 5 + s + dx, sy - 4 + s + dy, sx + 6 * raz + 3 - s + dx, sy + ch + 4 - s + dy, 4)
P, _ = vdolbi(P, f, 3.0, np.full((HH, WW, 3), 5, np.float32), 3.2)
t = (np.arange(ch * S) + .5) / (ch * S) * 2 - 1
valj = np.clip(np.sqrt(np.maximum(1 - (t * .97) ** 2, 0)), .1, 1) * (1 - .28 * (t + .25) ** 2)
valj = valj * np.where(t < -.55, .72, 1)
atlas = Image.new("RGB", (10 * cw, 6 * ch))
for c in range(10):
    im = Image.new("RGB", (cw * S, ch * S), (44, 44, 46)); d = ImageDraw.Draw(im)
    d.text((cw * S / 2, ch * S / 2), str(c), font=pis(19), fill=KREM, anchor="mm", stroke_width=1, stroke_fill=KREM)
    a = np.asarray(im).astype(np.float32) * valj[:, None, None]
    a[:, :2] *= .35; a[:, -2:] *= .35
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8)).resize((cw, ch), Image.LANCZOS)
    for i in range(6): atlas.paste(im, (c * cw, i * ch))
atlas.save(os.path.join(CILJ, "odo.png"))

# ---------------- lučke v pasovih ----------------
RED = [["smer", "poz", "dolge", "megle", "utrip", "svecke", "voda"], ["zstek", "bat", "olje", "temp", "gorivo", "zavore", "filter"]]
L, luc_im = {}, {}
for (x0, y0, x1, y1), imena in zip(PASOVA, RED):
    for i, ime in enumerate(imena):
        im = simbol(ime); a = np.asarray(im).astype(np.float32); v = a[..., :3].max(2) * a[..., 3] / 255 > 110      # svetli del brez sija
        ys, xs = np.where(v); bx, by, bw, bh = xs.min(), ys.min(), np.ptp(xs) + 1, np.ptp(ys) + 1
        m = min(38 / bh, 66 / bw); im = im.resize((round(im.size[0] * m), round(im.size[1] * m)), Image.LANCZOS); h = im.size[1]
        lx = x0 + 78 + i * (x1 - x0 - 156) / 6; x, y = int(round(lx - (bx + bw / 2) * m)), int(round((y0 + y1) / 2 - (by + bh / 2) * m))
        L[ime] = [x, y]; im.save(os.path.join(CILJ, "l_%s.png" % ime))
        a = np.asarray(im.resize((im.size[0] * S, h * S), Image.LANCZOS)).astype(np.float32); a[..., :3] *= .20
        zlij(P, Image.fromarray(a.astype(np.uint8), "RGBA"), x * S, y * S)

# ---------------- steklo: komaj viden odsev čez vdolbine ----------------
def konec(P, jezik):
    R = Risba()
    for y, sl, en in ((140, "ZUNAJ", "OUTSIDE"), (246, "NAPETOST", "VOLTAGE"), (352, "NAJVEČ", "MAX")):
        R.d.text((961 * S, y * S), sl if jezik == "sl" else en, font=ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 15 * S), fill=(140, 154, 152, 255), anchor="mm")
        if y > 140: R.d.line([(890 * S, (y - 22) * S), (1032 * S, (y - 22) * S)], fill=(44, 50, 50, 255), width=S)
    a = np.asarray(R.im).astype(np.float32); al = a[..., 3:] / 255
    Q = P * (1 - al) + a[..., :3] * al
    v = 1 - .22 * sm(.75, 1.25, np.hypot((X - W / 2) / (W * .56), (Y - H / 2) / (H * .72)))
    Q = (Q * v[..., None]).clip(0, 255).astype(np.uint8)
    Image.fromarray(Q).resize((W, H), Image.LANCZOS).save(os.path.join(CILJ, "ozadje%s.png" % ("" if jezik == "sl" else "_en")), optimize=False)
konec(P, "sl"); konec(P, "en")


# ---------------- kazalca, senci, pokrova ----------------
def kazalec(ime, dol, rep, s0, s1):
    """Kazalec z grebenom: ena polovica svetla, druga temna; konica oranžno-rdeča."""
    Q = 4; rob = 4; w, h = int(s0 + 2 * rob), int(dol + rep + 2 * rob)
    yy, xx = np.mgrid[0:h * Q, 0:w * Q].astype(np.float32); xx = (xx + .5) / Q - w / 2; yy = (yy + .5) / Q - rob
    pol = np.interp(yy, [0, dol, dol + rep], [s1 / 2, s0 / 2, s0 / 2 * .86])
    m = np.clip((pol - np.abs(xx)) * Q * .5 + .5, 0, 1) * np.clip((yy + 1) * 2, 0, 1) * np.clip((dol + rep - yy) * 2, 0, 1)
    u = xx / np.maximum(pol, .1)
    b = np.array(ORANZNA, np.float32) * np.where(u < 0, 1.10 + .10 * u, .70 - .16 * u)[..., None]
    b += (np.exp(-((u + .06) / .16) ** 2) * 70)[..., None]
    b *= (1 - .55 * np.exp(-((yy - dol) / 26) ** 2))[..., None]
    a = np.dstack([b.clip(0, 255), m * 255]).astype(np.uint8)
    Image.fromarray(a, "RGBA").resize((w, h), Image.LANCZOS).save(os.path.join(CILJ, ime + ".png"))
    r = 12; pl = np.zeros(((h + 2 * r) * Q, (w + 2 * r) * Q), np.float32); pl[r * Q:-r * Q, r * Q:-r * Q] = m
    pl = cv2.resize(cv2.GaussianBlur(pl, (0, 0), 3.4 * Q), (w + 2 * r, h + 2 * r), interpolation=cv2.INTER_AREA)
    Image.fromarray(np.dstack([np.zeros(pl.shape + (3,), np.uint8), (pl.clip(0, 1) * 245).astype(np.uint8)]), "RGBA").save(os.path.join(CILJ, ime + "_senca.png"))
    return [w / 2, dol + rob], [w / 2 + r, dol + rob + r]


def pokrov(ime, r):
    Q = 4; rob = int(r * .55) + 4; n = 2 * (r + rob)
    yy, xx = np.mgrid[0:n * Q, 0:n * Q].astype(np.float32); xx = (xx + .5) / Q - n / 2; yy = (yy + .5) / Q - n / 2; q = np.hypot(xx, yy)
    sen = cv2.GaussianBlur((np.hypot(xx - 2, yy - r * .22) < r).astype(np.float32), (0, 0), r * .16 * Q) * .85
    m = np.clip((r - q) * Q * .5 + .5, 0, 1); n_ = -(yy * .93 + xx * .30) / np.maximum(q, .1)
    s = 27 + 0 * q
    s = np.where(q > r * .80, 40 + 62 * n_ * np.sin(np.clip((q / r - .80) / .20, 0, 1) * math.pi), s)                  # zaobljen zunanji rob
    s = np.where(q <= r * .80, 27 - 13 * yy / r + 34 * np.exp(-(((xx + r * .12) / (r * .42)) ** 2 + ((yy + r * .42) / (r * .20)) ** 2)), s)      # vrh z odsevom
    s = s - 15 * np.exp(-((q - r * .80) / .9) ** 2)
    al = m + sen * (1 - m); c = np.maximum(s, 3) * m / np.maximum(al, 1e-3)
    a = np.dstack([c, c, c * 1.03, al * 255]).clip(0, 255).astype(np.uint8)
    Image.fromarray(a, "RGBA").resize((n, n), Image.LANCZOS).save(os.path.join(CILJ, ime + ".png"))
    return n / 2


ov, sv = kazalec("kazalec", RN - 22, 26, 15, 4.2)
om, sm_ = kazalec("kazalec_m", RM - GM - 16, 14, 9, 2.8)
pv, pm = pokrov("pokrov_v", 41), pokrov("pokrov_m", 20)
kz, pk = [], []
for k, deli, omeji in (("speed", 180, 1.03), ("rpm", 5, 1.03), ("temp", 1, 1.05), ("fuel", 1, 1.0)):
    v = k in VEL; cx, cy = [round(q, 2) for q in os_[k]]
    kz.append({"kljuc": k, "deli": deli, "slika": "kazalec.png" if v else "kazalec_m.png", "os_slike": ov if v else om, "os": [cx, cy], "ref": 270,
               "kot": {"a0": 150, "razpon": 240, "omeji": omeji},
               "senca": {"slika": "kazalec_senca.png" if v else "kazalec_m_senca.png", "os_slike": sv if v else sm_, "dx": 5 if v else 3, "dy": 12 if v else 7}})
    p = pv if v else pm
    pk.append({"slika": "pokrov_v.png" if v else "pokrov_m.png", "x": round(cx - p), "y": round(cy - p)})
nap = lambda kljuc, cx, by, px, b="#f0ece0", krepko=True: {"kljuc": kljuc, "cx": cx, "by": by, "px": px, "barva": b, "krepko": krepko}
T = {"tema": "globina", "vrsta": "kazalci", "velikost": [W, H], "merilo": 1.55, "lucke": L, "kazalci": kz, "pokrovi": pk,
     "napisi": [nap("trip", round(os_["speed"][0], 1), sy + ch + 33, 22, "#bdbab0", False), nap("tempC", 150, 408, 27, "#9ff0c8"), nap("doseg", 1772, 408, 27, "#9ff0c8"),
                nap("zunaj_v", 961, 192, 31, "#9ff0c8"), nap("volt_v", 961, 298, 31, "#9ff0c8"), nap("max", 961, 404, 31, "#9ff0c8")],
     "nad": [], "odo": {"okna": [[sx + i * raz, sy, cw, ch] for i in range(6)], "celica": [cw, ch]}}
json.dump(T, open(os.path.join(CILJ, "tema.json"), "w"), indent=1, ensure_ascii=False)
print("ok", os_)
