#!/usr/bin/env python3
"""Pokrov 1/2 DIN V1 za luknjo 86 x 69 mm, blenda 88 x 75. Oznake, komore in luknje so prenesene iz pokrova 1-DIN V2.
Pokrov: z = 0 vidna stran; pogled v tej legi je od zadaj, zato x_pokrov = 84 - x_plosca, y_pokrov = 8,5 + y_plosca."""
import os, sys, math, runpy
import numpy as np, trimesh, manifold3d as mf
TU = os.path.dirname(os.path.abspath(__file__)); V2 = os.path.join(TU, "..", "..", "din_plosca_v2"); IZ = os.path.join(TU, "..")
def man(t): t.merge_vertices(); return mf.Manifold(mf.Mesh(np.asarray(t.vertices, np.float32), np.asarray(t.faces, np.uint32)))
def tri(m): q = m.to_mesh(); return trimesh.Trimesh(q.vert_properties[:, :3], q.tri_verts)
def kv(x0, x1, y0, y1, z0, z1): return mf.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
def zaob(x0, y0, x1, y1, r, z0, z1): return mf.CrossSection.square([x1 - x0 - 2 * r, y1 - y0 - 2 * r]).offset(r, mf.JoinType.Round, 2, 64).extrude(z1 - z0).translate([x0 + r, y0 + r, z0])
def valj(x, y, r, z0, z1): return mf.Manifold.cylinder(z1 - z0, r, r, 48).translate([x, y, z0])
def prizma(t, x0, x1):
    p = np.array(t, float); q = np.roll(p, -1, 0)
    if (p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]).sum() < 0: p = p[::-1]
    return mf.CrossSection([p]).extrude(x1 - x0).transform([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0]])
PX = lambda x: 84.0 - x
PY = lambda y: 8.5 + y
LUK, TELO_V, H = (86.0, 69.0), 65.6, 35.0
Y0, Y1 = 37.5 - TELO_V / 2, 37.5 + TELO_V / 2
STENA, ZID, PLO = 9.35, 1.2, 3.0

# ---- zobje: po 2 zgoraj in spodaj, visoki 3 mm, na vzmetnih jezickih ----
A, SIR, T, KOREN = (PX(60), PX(20)), 14.0, 1.7, 31.0
STOP = [(5.0, 1.9), (6.25, 2.2), (7.5, 2.5), (8.75, 2.75), (10.0, 3.0)]; C = .9
def jezik():
    s = []
    for z, h in STOP: s += [(s[-1][0] if s else C, z), (h, z)]
    return prizma(s + [(3.0, 13.0), (0.0, 16.0), (0.0, KOREN + 1), (-T, KOREN + 1), (-T, 14.6), (C, 12.0)], -SIR / 2, SIR / 2)
okence = lambda: prizma([(.01, 11.4), (.01, KOREN), (-2.52, KOREN), (-2.52, 11.4)], -SIR / 2 - 1, SIR / 2 + 1)
zep = lambda: prizma([(.01, 4.0), (.01, 11.5), (-1.1, 11.5), (-1.1, 4.0)], -SIR / 2 - 1, SIR / 2 + 1)
def opora():
    o = mf.Manifold()
    for x in (-5.8, 0, 5.8): o += prizma([(C, 2.9), (1.9, 2.9), (1.9, 4.8), (C, 4.8)], x - .3, x + .3)
    return o
def postavi(m, x, zg): return m.translate([x, Y1, 0]) if zg else m.mirror([0, 1, 0]).translate([x, Y0, 0])
MESTA = [(x, z) for x in A for z in (False, True)]

v2 = man(trimesh.load(os.path.join(V2, "Hymer_1DIN_pokrov_V2.stl")))
def kos(x0, x1, y0, y1): return v2 ^ kv(x0, x1, y0, y1, -1, STENA)
# (obmocje na V2, premik)  - lega izhaja iz lege delov na plosci
D = runpy.run_path(os.path.join(TU, "design_hdin.py"))
d2 = lambda xp, yp: (181 - xp, 6 + yp)                       # plosca V2 -> pokrov V2
def premik(st, no): a = d2(*st); return (PX(no[0]) - a[0], PY(no[1]) - a[1])
KOSI = [((163.6, 176.3, 18.6, 43.3), premik((11.0, 17.0), (D["SX"], D["SY"]))),                                  # tipka + znak
        ((123.6, 148.4, 14.1, 40.0), premik((71 * .635, 16.75), (D["EX"], D["EY"]))),                             # vrtljivi gumb + puscica
        ((11.2, 32.8, 28.9, 45.0), premik((159.0, 31.5), (D["J3X"], D["J3Y"]))), ((14.6, 29.4, 44.9, 52.0), premik((159.0, 31.5), (D["J3X"], D["J3Y"]))),   # USB-A, napis USB
        ((13.5, 30.6, 13.45, 27.6), premik((159.0, 14.5), (D["J4X"], D["J4Y"])))]                                 # USB-C
lice = zaob(0, 0, 88, 75, 4, 0, PLO)
telo = kv(1.5, 86.5, Y0, Y1, PLO - .1, H) - kv(3.5, 84.5, Y0 + 2.5, Y1 - 2.5, PLO - 1, H + 1)
m = lice + telo
for (x0, x1, y0, y1), (dx, dy) in KOSI:
    m = m - kv(x0 + dx, x1 + dx, y0 + dy, y1 + dy, -1, STENA + .01)
    m = m + kos(x0 - .01, x1 + .01, y0 - .01, y1 + .01).translate([dx, dy, 0])
# lucke: celice V2 pomanjsane na 0,86
f = .86
for x, ime, net, b in D["IKONE"]:
    xs = {"L1": 85.0, "L2": 101.0, "L3": 117.0, "L4": 133.0, "L5": 69.0}[net]; a = d2(xs, 16.0); c = (PX(x), PY(D["LY"]))
    k = kos(a[0] - 8, a[0] + 8, 15.4, 28.6).translate([-a[0], -a[1], 0]).scale([f, f, 1]).translate([c[0], c[1], 0])
    m = m - kv(c[0] - 8 * f, c[0] + 8 * f, c[1] - 6.6 * f, c[1] + 6.6 * f, -1, STENA + .01) + k
# napis: obris iz V2 pomanjsan, svoja komora
sl = v2.slice(.375).to_polygons(); cs = mf.CrossSection.square([188 - 1, 58 - 1]).translate([.5, .5]) - v2.slice(.375)
naz = [p for p in cs.decompose() if p.bounds()[1] > 39.5 and 35 < p.bounds()[0] < 150]
napis = naz[0]
for q in naz[1:]: napis += q
b = napis.bounds(); s = 66.0 / (b[2] - b[0]); LX0, LX1, LY0, LY1 = PX(76.8), PX(3.2), PY(45.0), PY(57.0)
napis = napis.translate([-(b[0] + b[2]) / 2, -(b[1] + b[3]) / 2]).scale([s, s]).translate([44.0, PY(51.6)])
# spredaj cele crke: ozke rezice se zaprejo, okenca (o, b ...) drzi 1,1 mm siv mosticek zadaj (z 0,8-1,5), kot pri napisu USB
for t in ([(61.30, 59.97), (63.56, 59.97), (63.70, 60.22), (63.74, 60.53), (61.45, 60.53), (61.42, 60.25)],            # o
          [(68.15, 59.97), (70.38, 59.97), (70.50, 60.22), (70.54, 60.53), (68.32, 60.53), (68.28, 60.25)]):          # b
    napis += mf.CrossSection([np.array([(88 - x, y) for x, y in t][::-1])])
nb = napis.bounds(); otoki = sorted((mf.CrossSection.square([80, 14]).translate([4, nb[1] - 3]) - napis).decompose(), key=lambda q: -q.area())[1:]
MOST = mf.Manifold()
for q in otoki:
    o = q.bounds(); c = (o[0] + o[2]) / 2; MOST += kv(c - .55, c + .55, nb[1] - 1, nb[3] + 1, .8, 1.5)
m = m - kv(LX0 - ZID, LX1 + ZID, LY0 - ZID, LY1 + ZID, 1.5, STENA + .01) + kv(LX0 - ZID, LX1 + ZID, LY0 - ZID, Y1 - 1, .5, STENA) - kv(LX0, LX1, LY0, LY1, 1.5, STENA + 1) - napis.extrude(3).translate([0, 0, -1]) + MOST
# stebricki za vijake M2,5
for x, y in D["holes25"]:
    m = m + valj(PX(x), PY(y), 3.0, PLO - .1, STENA)
for x, y in D["holes25"]: m = m - valj(PX(x), PY(y), 1.0, 2.0, STENA + 1)
def zobje(m):
    for x, z in MESTA: m = m - postavi(okence(), x, z) - postavi(zep(), x, z)
    for x, z in MESTA: m = m + postavi(jezik(), x, z) + postavi(opora(), x, z)
    return m
pokrov = zobje(m)
preizkus = zobje(lice - kv(9, 79, 13, 62, -1, 4) + telo)
if __name__ == "__main__":
    print("okenc v napisu", len(otoki), [round(q.area(), 2) for q in otoki]); print("napis: merilo", round(s, 3), "visina", round((b[3] - b[1]) * s, 1), "delov", len(naz))
    for ime, q in (("Hymer_HDIN_pokrov_V1", pokrov), ("Preizkus_HDIN_okvircka", preizkus)):
        t = tri(q); print(ime, "zaprt", t.is_watertight, "kosov", [round(p.volume(), 1) for p in q.decompose()], t.extents.round(2), "cm3", round(t.volume / 1000, 1)); t.export(os.path.join(IZ, ime + ".stl"))
