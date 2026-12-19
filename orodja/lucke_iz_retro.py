#!/usr/bin/env python3
"""Lučke v temah zamenja z znaki iz retro podobe (pi/app_slike/ozadje.png), da so znaki povsod enaki.
Za vsako temo: nove sličice l_*.png (prižgan znak), v ozadju pa star ugasnjen obris izbriše in nariše novega.
Zagon iz korena repozitorija:  python3 orodja/lucke_iz_retro.py   (izvirnike tem vzame iz gita: git show HEAD:…)"""
import io, json, os, subprocess, sys
import numpy as np, cv2
from PIL import Image

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOREN, "pi"))
from stevec_app import LUCKE

REV = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
def izvirnik(pot):
    return Image.open(io.BytesIO(subprocess.check_output(["git", "-C", KOREN, "show", "%s:%s" % (REV, pot)])))

retro = np.asarray(Image.open(os.path.join(KOREN, "pi/app_slike/ozadje.png")).convert("RGB")).astype(np.float32)

def znak(k):
    """Prižgan znak iz retro podobe: (RGB, alfa 0..1, okvir močnega dela)."""
    x, y, w, h, _ = LUCKE[k]
    rob = 8
    kos = retro[y - rob:y + h + rob, x - rob:x + w + rob]
    sv = kos.max(axis=2)
    tla = np.percentile(sv, 35) + 14                       # ozadje s črtami in rahlim sijem
    vrh = np.percentile(sv, 99.5)
    a = np.clip((sv - tla) / max(1.0, vrh - tla), 0, 1)
    okno = np.zeros_like(a); okno[rob - 2:-rob + 2, rob - 2:-rob + 2] = 1   # brez okvirjev polj in sosed
    okno = cv2.GaussianBlur(okno, (0, 0), 2.0)
    a = a * okno
    barva = kos / np.maximum(sv, 1)[..., None] * np.clip(sv * 1.15, 0, 255)[..., None]
    m = a > 0.45
    ys, xs = np.where(m)
    return np.clip(barva, 0, 255), a, (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)

ZN = {k: znak(k) for k in LUCKE}

def okvir_mocni(im):
    a = np.asarray(im.getchannel("A")); ys, xs = np.where(a > 110)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1

for tema in sorted(os.listdir(os.path.join(KOREN, "pi/teme"))):
    mapa = os.path.join(KOREN, "pi/teme", tema)
    T = json.loads(subprocess.check_output(["git", "-C", KOREN, "show", "%s:pi/teme/%s/tema.json" % (REV, tema)]))
    stare = {k: izvirnik("pi/teme/%s/l_%s.png" % (tema, k)).convert("RGBA") for k in T["lucke"]}
    # merilo: znak naj bo približno tako velik kot stari (mediana po lučkah), enako za vse lučke teme
    mer = []
    for k, st in stare.items():
        o = okvir_mocni(st); n = ZN[k][2]
        mer.append(min((o[2] - o[0]) / (n[2] - n[0]), (o[3] - o[1]) / (n[3] - n[1])))
    s = float(np.median(mer))
    sred = {}
    for k, st in stare.items():
        o = okvir_mocni(st); sred[k] = (T["lucke"][k][0] + (o[0] + o[2]) / 2.0, T["lucke"][k][1] + (o[1] + o[3]) / 2.0)
    def tesno(s):                                           # ali se sosednja znaka pri tem merilu dotikata (manj kot 7 točk razmika)
        for i in sred:
            for j in sred:
                if i < j:
                    ni, nj = ZN[i][2], ZN[j][2]
                    dx = abs(sred[i][0] - sred[j][0]) - ((ni[2] - ni[0]) + (nj[2] - nj[0])) * s / 2
                    dy = abs(sred[i][1] - sred[j][1]) - ((ni[3] - ni[1]) + (nj[3] - nj[1])) * s / 2
                    if dx < 7 and dy < 7:
                        return True
        return False
    while s > 0.4 and tesno(s):
        s *= 0.97
    ozadja = [f for f in ("ozadje.png", "ozadje_en.png") if os.path.isfile(os.path.join(mapa, f))]
    bg = {f: np.asarray(izvirnik("pi/teme/%s/%s" % (tema, f)).convert("RGB")).copy() for f in ozadja}
    for k, st in stare.items():
        x0, y0 = T["lucke"][k]
        o = okvir_mocni(st)
        cx, cy = x0 + (o[0] + o[2]) / 2.0, y0 + (o[1] + o[3]) / 2.0      # središče starega znaka na ozadju
        barva, a, n = ZN[k]
        vel = (max(1, int(round(a.shape[1] * s))), max(1, int(round(a.shape[0] * s))))
        a2 = cv2.resize(a, vel, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        b2 = cv2.resize(barva, vel, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        nx = int(round(cx - (n[0] + n[2]) / 2.0 * s)); ny = int(round(cy - (n[1] + n[3]) / 2.0 * s))
        rgba = np.dstack([np.clip(b2, 0, 255), np.clip(a2, 0, 1) * 255]).astype(np.uint8)
        Image.fromarray(rgba, "RGBA").save(os.path.join(mapa, "l_%s.png" % k))
        T["lucke"][k] = [nx, ny]
        # ozadje: star obris izbriši (zapolni iz okolice), nov ugasnjen obris nariši v barvi starega
        sa = np.asarray(st.getchannel("A")).astype(np.float32) / 255
        for f, B in bg.items():
            H, W = B.shape[:2]
            maska = np.zeros((H, W), np.uint8)
            ys, xs = slice(max(0, y0), min(H, y0 + sa.shape[0])), slice(max(0, x0), min(W, x0 + sa.shape[1]))
            maska[ys, xs] = (sa[:ys.stop - ys.start, :xs.stop - xs.start] > 0.25) * 255
            maska = cv2.dilate(maska, np.ones((5, 5), np.uint8))
            pod = B[maska > 0]; okoli = B[(cv2.dilate(maska, np.ones((9, 9), np.uint8)) > 0) & (maska == 0)]
            obris = np.percentile(pod.reshape(-1, 3), 90, axis=0) if len(pod) else np.array([60, 60, 60.])
            tla = np.median(okoli.reshape(-1, 3), axis=0) if len(okoli) else np.array([10, 10, 10.])
            B[:] = cv2.inpaint(B, maska, 4, cv2.INPAINT_TELEA)
            if np.abs(obris - tla).max() > 6:               # tema ima ugasnjene obrise
                ostro = np.clip((a2 - 0.35) / 0.4, 0, 1)
                y1, x1 = max(0, ny), max(0, nx); y2, x2 = min(H, ny + vel[1]), min(W, nx + vel[0])
                al = ostro[y1 - ny:y2 - ny, x1 - nx:x2 - nx][..., None] * 0.9
                B[y1:y2, x1:x2] = (B[y1:y2, x1:x2] * (1 - al) + obris * al).astype(np.uint8)
    for f, B in bg.items():
        Image.fromarray(B, "RGB").save(os.path.join(mapa, f))
    json.dump(T, open(os.path.join(mapa, "tema.json"), "w"), ensure_ascii=False, indent=1)
    print(tema, "merilo %.2f" % s, "lučk", len(stare), "ozadij", len(bg))
