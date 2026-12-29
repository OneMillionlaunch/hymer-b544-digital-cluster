#!/usr/bin/env python3
"""Pokrov 1-DIN V3: okvirček 193 x 63 (V2: 188 x 58) in 4 vzmetni jezički s stopničkami (2 zgoraj, 2 spodaj).
Notranjost, izrezi in lega plošče so natanko iz V2.  z = 0 je vidna stran (na mizi tiskalnika)."""
import os, math, runpy
import numpy as np, trimesh, manifold3d as mf
TU = os.path.dirname(os.path.abspath(__file__)); V2 = os.path.join(TU, "..", "din_plosca_v2")
def man(t): t.merge_vertices(); return mf.Manifold(mf.Mesh(np.asarray(t.vertices, np.float32), np.asarray(t.faces, np.uint32)))
def tri(m): q = m.to_mesh(); return trimesh.Trimesh(q.vert_properties[:, :3], q.tri_verts)
def kv(x0, x1, y0, y1, z0, z1): return mf.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
def zaob(x0, y0, x1, y1, r, z0, z1): return mf.CrossSection.square([x1 - x0 - 2 * r, y1 - y0 - 2 * r]).offset(r, mf.JoinType.Round, 2, 64).extrude(z1 - z0).translate([x0 + r, y0 + r, z0])
def prizma(tocke, x0, x1):
    """Presek (h, z) -> telo vzdolž x; h = oddaljenost navzven od zunanje stene (negativno = v steno)."""
    p = np.array(tocke, float); a = sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))
    if a < 0: p = p[::-1]
    return mf.CrossSection([p]).extrude(x1 - x0).transform([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0]])

A, SIR = (54.0, 140.0), 16.0                        # sredini jezičkov po x, širina
T, KOREN = 1.7, 31.0                               # debelina vzmeti, kje se vzmet začne (zadaj)
STOP = [(5.0, 3.0), (6.25, 3.5), (7.5, 4.0), (8.75, 4.5), (10.0, 5.0)]     # (z, višina) stopničk
def jezik():
    s = []
    for i, (z, h) in enumerate(STOP): s += [(s[-1][0] if s else 2.0, z), (h, z)]
    zun = s + [(5.0, 13.0), (0.0, 18.0), (0.0, KOREN + 1), (-T, KOREN + 1), (-T, 15.7), (2.0, 12.0)]
    return prizma(zun, -SIR / 2, SIR / 2)
def okence(): return prizma([(.01, 11.4), (.01, KOREN), (-2.52, KOREN), (-2.52, 11.4)], -SIR / 2 - 1, SIR / 2 + 1)
def zep(): return prizma([(.01, 4.0), (.01, 11.5), (-.9, 11.5), (-.9, 4.0)], -SIR / 2 - 1, SIR / 2 + 1)
def opora():                                        # tanke nogice za tisk konice; odlomijo se
    o = mf.Manifold()
    for x in (-6.8, 0, 6.8): o += prizma([(2.0, 2.9), (3.0, 2.9), (3.0, 4.8), (2.0, 4.8)], x - .3, x + .3)
    return o
def postavi(m, x, zgoraj): return m.translate([x, 55, 0]) if zgoraj else m.mirror([0, 1, 0]).translate([x, 3, 0])
MESTA = [(x, z) for x in A for z in (False, True)]
OBROC = zaob(-2.5, -2.5, 190.5, 60.5, 5, 0, 3) - zaob(1, 1, 187, 57, 2.5, -1, 4)

def zobje(m):
    for x, z in MESTA: m = m - postavi(okence(), x, z) - postavi(zep(), x, z)
    for x, z in MESTA: m = m + postavi(jezik(), x, z) + postavi(opora(), x, z)
    return m
v2 = man(trimesh.load(os.path.join(V2, "Hymer_1DIN_pokrov_V2.stl")))
pokrov = zobje(v2 + OBROC)
okvir = OBROC + (zaob(.5, .5, 187.5, 57.5, 3, 0, 3) - kv(9, 179, 9, 49, -1, 4)) + (kv(3.5, 184.5, 3, 55, 2.9, 35) - kv(6, 182, 5.5, 52.5, 2, 36))
preizkus = zobje(okvir)
if __name__ == "__main__":
    for ime, m in (("Hymer_1DIN_pokrov_V3", pokrov), ("Preizkus_okvircka_V3", preizkus)):
        t = tri(m); d = len(m.decompose()); r = tri(m.rotate([0, 0, 45])); e = r.extents
        print(ime, "zaprt", t.is_watertight, "kosov", d, t.extents.round(2), "cm3", round(t.volume / 1000, 1), "| zasukan 45:", e.round(1))
        r.apply_translation(-r.bounds[0]); r.export(os.path.join(TU, ime + ".stl"))
    # upogib noter (tog zasuk konice) proti plošči in steni
    D = runpy.run_path(os.path.join(V2, "design_din_v2.py")); fi = math.radians(.0688 * 2 * 57.3)
    pl = kv(181 - 174, 181, 6, 52, 9.35, 10.95)
    for x, z in MESTA:
        j = jezik().trim_by_plane([0, 0, -1], -22.0).translate([0, 0, -KOREN + 6.5]).rotate([-math.degrees(fi), 0, 0]).translate([0, 0, KOREN - 6.5])
        j = postavi(j, x, z); st = pokrov
        for q, w in MESTA: st = st - postavi(prizma([(-1.7, 4.2), (6, 4.2), (6, 40), (-1.7, 40)], -8.01, 8.01) + opora(), q, w) if (q, w) == (x, z) else st
        yy = j.bounding_box(); print(x, z, "y", round(yy[1], 2), round(yy[4], 2), "| s plosco", round((j ^ pl).volume(), 2), "| s steno", round((j ^ (st ^ kv(0, 188, 0, 58, 3.2, 11.3))).volume(), 2))
    for q in D["parts"]:
        ps = [p for p in D["pads"] if p["ref"] == q["ref"]]
        if not ps: continue
        x0 = 181 - max(p["x"] + p["w"] / 2 for p in ps); x1 = 181 - min(p["x"] - p["w"] / 2 for p in ps); y0 = min(p["y"] - p["h"] / 2 for p in ps); y1 = max(p["y"] + p["h"] / 2 for p in ps)
        if (y0 < 4 or y1 > 42) and any(x1 > a - 11 and x0 < a + 11 for a in A): print("blizu jezicka:", q["ref"], q["val"], round(x0, 1), round(x1, 1), "od roba", round(min(y0, 46 - y1), 1))
