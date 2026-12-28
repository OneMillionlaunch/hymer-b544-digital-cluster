"""Lasten mrežni usmerjevalnik (A*, 2 sloja F/B, mreža 0.1 mm) za povezave, ki jih Freerouting ni dokončal.
Bere seznam nepovezanih parov iz DRC poročila KiCad. Uporaba: dousmeri.py vhod.kicad_pcb izhod.kicad_pcb"""
import pcbnew, sys, re, heapq, math
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Point, LineString, box, Polygon, MultiPolygon
from shapely.ops import unary_union

T, F = pcbnew.ToMM, pcbnew.FromMM
src, out = sys.argv[1:3]
b = pcbnew.LoadBoard(src)
G = 0.1                      # korak mreže
W = 0.12                     # širina voda
CL = 0.11                    # razmik do tujih bakrov
VD, VDR = 0.52, 0.3          # via
RM = 0.07
LAY = [pcbnew.F_Cu, pcbnew.B_Cu]

# rob
seg = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
from shapely.ops import polygonize
plosca = list(polygonize([LineString([(T(d.GetStart().x), T(d.GetStart().y)), (T(d.GetEnd().x), T(d.GetEnd().y))]) for d in seg]))[0]
x0, y0, x1, y1 = plosca.bounds
NX, NY = int((x1 - x0) / G) + 2, int((y1 - y0) / G) + 2
def ij(x, y): return int(round((x - x0) / G)), int(round((y - y0) / G))
def xy(i, j): return x0 + i * G, y0 + j * G

def oblike(net_izkljuci=None):
    """seznam (sloj_idx ali 'oba', geom, net) vseh bakrenih objektov"""
    r = []
    for p in b.GetPads():
        bb = p.GetBoundingBox()
        g = box(T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))
        if p.GetDrillSize().x > 0:
            r.append(('oba', g, p.GetNetname(), 'npth' if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else 'pth'))
        else:
            for k, L in enumerate(LAY):
                if p.IsOnLayer(L): r.append((k, g, p.GetNetname(), False))
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            r.append(('oba', Point(T(t.GetPosition().x), T(t.GetPosition().y)).buffer(T(t.GetWidth()) / 2), t.GetNetname(), True))
        elif t.GetLayer() in LAY:
            g = LineString([(T(t.GetStart().x), T(t.GetStart().y)), (T(t.GetEnd().x), T(t.GetEnd().y))]).buffer(T(t.GetWidth()) / 2)
            r.append((LAY.index(t.GetLayer()), g, t.GetNetname(), False))
    for z in b.Zones():
        if z.GetIsRuleArea():
            o = z.Outline().Outline(0)
            g = Polygon([(T(o.CPoint(i).x), T(o.CPoint(i).y)) for i in range(o.PointCount())])
            r.append(('oba', g, '__keepout__', False))
            continue
        for k, L in enumerate(LAY):
            if z.IsOnLayer(L):
                fp = z.GetFilledPolysList(L)
                for pi in range(fp.OutlineCount()):
                    o = fp.Outline(pi)
                    g = Polygon([(T(o.CPoint(i).x), T(o.CPoint(i).y)) for i in range(o.PointCount())])
                    if g.is_valid and g.area > 0: r.append((k, g, z.GetNetname(), False))
    return r

def risi(maska, g):
    gs = g.geoms if isinstance(g, MultiPolygon) else [g]
    for q in gs:
        if q.is_empty: continue
        pts = [((x - x0) / G, (y - y0) / G) for x, y in q.exterior.coords]
        maska.polygon(pts, fill=1)

def risi_v(maska, g, val):
    gs = g.geoms if isinstance(g, MultiPolygon) else [g]
    for q in gs:
        maska.polygon([((x - x0) / G, (y - y0) / G) for x, y in q.exterior.coords], fill=val)

def rastri(net):
    vse = oblike()
    ovir = [Image.new('1', (NX, NY), 0) for _ in LAY]
    via_ovira = Image.new('1', (NX, NY), 0)
    dv = [ImageDraw.Draw(o) for o in ovir]; dvia = ImageDraw.Draw(via_ovira)
    notri = plosca.buffer(-(0.3 + W / 2 + 0.08))
    for d in dv:
        d.rectangle([0, 0, NX, NY], fill=1); risi_v(d, notri, 0)
    dvia.rectangle([0, 0, NX, NY], fill=1); risi_v(dvia, plosca.buffer(-(0.4 + VD / 2)), 0)
    for k, g, n, luk in vse:
        if n == net:
            if luk: risi(dvia, g.buffer(0.25 + VDR / 2 + 0.07, 4))      # luknja do luknje
            continue
        dil = CL + W / 2 + RM + (0.12 if luk == 'npth' else 0)          # + napaka rastra
        for kk in ([0, 1] if k == 'oba' else [k]):
            risi(dv[kk], g.buffer(dil, 4))
        risi(dvia, g.buffer(CL + VD / 2 + RM + (0.12 if luk == 'npth' else 0), 4))
    O = np.stack([np.array(o, dtype=bool).T for o in ovir])     # [sloj, i, j]
    V = np.array(via_ovira, dtype=bool).T
    return O, V, vse

def celice(g, k):
    """celice znotraj geometrije g (za cilje/izvore)"""
    a, bq, c, d = g.bounds
    r = []
    for i in range(int((a - x0) / G), int((c - x0) / G) + 2):
        for j in range(int((bq - y0) / G), int((d - y0) / G) + 2):
            if g.buffer(-0.05).contains(Point(*xy(i, j))): r.append((k, i, j))
    if not r:
        for i in range(int((a - x0) / G), int((c - x0) / G) + 2):
            for j in range(int((bq - y0) / G), int((d - y0) / G) + 2):
                if g.buffer(0.03).contains(Point(*xy(i, j))): r.append((k, i, j))
    return r

def astar(O, V, start, cilj, okno):
    ci0, cj0, ci1, cj1 = okno
    ciljset = set(cilj)
    tx = sum(c[1] for c in cilj) / len(cilj); ty = sum(c[2] for c in cilj) / len(cilj)
    h = lambda i, j: math.hypot(i - tx, j - ty) * 0.98
    odp = []; g = {}; par = {}
    for s in start:
        g[s] = 0; heapq.heappush(odp, (h(s[1], s[2]), 0, s)); par[s] = None
    D = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
    n = 0
    while odp:
        f, gc, s = heapq.heappop(odp)
        if gc > g.get(s, 1e18): continue
        if s in ciljset:
            pot = []
            while s: pot.append(s); s = par[s]
            return pot[::-1], n
        n += 1
        if n > 4_000_000: return None, n
        k, i, j = s
        nb = []
        for di, dj, c in D:
            ii, jj = i + di, j + dj
            if ci0 <= ii < ci1 and cj0 <= jj < cj1 and (not O[k, ii, jj] or (k, ii, jj) in ciljset):
                nb.append(((k, ii, jj), c))
        if not V[i, j] and not O[1 - k, i, j]:
            nb.append(((1 - k, i, j), 25))
        for t, c in nb:
            ng = gc + c + (0.3 if k == 1 else 0)          # rahla prednost F.Cu
            if ng < g.get(t, 1e18):
                g[t] = ng; par[t] = s; heapq.heappush(odp, (ng + h(t[1], t[2]), ng, t))
    return None, n

def oblika_pad(p):
    ps = p.GetEffectivePolygon()
    o = ps.Outline(0)
    return Polygon([(T(o.CPoint(i).x), T(o.CPoint(i).y)) for i in range(o.PointCount())])

def najdi_objekt(opis, xy_):
    """iz vrstice DRC poišči pad ali vod -> (geom, sloji)"""
    x, y = xy_
    m = re.search(r'Pad (\S+) \[(.*?)\] of (\S+)', opis)
    if m:
        fp = b.FindFootprintByReference(m.group(3))
        for p in fp.Pads():
            if p.GetNumber() == m.group(1):
                g = oblika_pad(p)
                sl = [k for k, L in enumerate(LAY) if p.IsOnLayer(L)]
                return g, sl, m.group(2)
    m = re.search(r'PTH pad (\S+) \[(.*?)\] of (\S+)', opis)
    if m:
        fp = b.FindFootprintByReference(m.group(3))
        for p in fp.Pads():
            if p.GetNumber() == m.group(1):
                return oblika_pad(p), [0, 1], m.group(2)
    m = re.search(r'Track \[(.*?)\] on ([FB]\.Cu)', opis)
    if m:
        k = 0 if m.group(2) == 'F.Cu' else 1
        best = None
        for t in b.GetTracks():
            if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() == m.group(1) and t.GetLayer() == LAY[k]:
                gl = LineString([(T(t.GetStart().x), T(t.GetStart().y)), (T(t.GetEnd().x), T(t.GetEnd().y))])
                d = gl.distance(Point(x, y))
                if best is None or d < best[0]: best = (d, gl.buffer(T(t.GetWidth()) / 2))
        return best[1], [k], m.group(1)
    m = re.search(r'Via \[(.*?)\]', opis)
    if m: return Point(x, y).buffer(0.2), [0, 1], m.group(1)
    raise ValueError(opis)

def dodaj_pot(pot, net):
    ni = b.FindNet(net)
    # stisni v odseke
    tocke = []
    for s in pot:
        if tocke and tocke[-1][0] != s[0]:
            x, y = xy(s[1], s[2])
            v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(F(x), F(y))); v.SetWidth(F(VD)); v.SetDrill(F(VDR)); v.SetNet(ni); v.SetLocked(zakleni); b.Add(v)
        tocke.append(s)
    run = [tocke[0]]
    def zapri(run):
        if len(run) < 2: return
        a, c = run[0], run[-1]
        t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(F(xy(a[1], a[2])[0]), F(xy(a[1], a[2])[1])))
        t.SetEnd(pcbnew.VECTOR2I(F(xy(c[1], c[2])[0]), F(xy(c[1], c[2])[1]))); t.SetWidth(F(W)); t.SetLayer(LAY[a[0]]); t.SetNet(ni); t.SetLocked(zakleni); b.Add(t)
    for s in tocke[1:]:
        p = run[-1]
        if s[0] != p[0]:
            zapri(run); run = [s]; continue
        if len(run) >= 2:
            d1 = (p[1] - run[-2][1], p[2] - run[-2][2]); d2 = (s[1] - p[1], s[2] - p[2])
            if d1 != d2: zapri(run); run = [p]
        run.append(s)
    zapri(run)

drc = open(sys.argv[3]).read()
i = drc.index('unconnected pads')
pari = []
for blk in re.split(r'\n(?=\[)', drc[i:])[1:]:
    r = re.findall(r'@\(([\d.]+) mm, ([\d.]+) mm\): (.*)', blk)
    pari.append([((float(a), float(c)), o) for a, c, o in r[:2]])
import os
prvi = os.environ.get('PRVI', '')
pari.sort(key=lambda p: 0 if any(('[' + x + ']') in p[0][1] for x in prvi.split(',') if x) else 1)
samo = [x for x in os.environ.get('SAMO', '').split(',') if x]
if samo: pari = [p for p in pari if any(('[' + x + ']') in p[0][1] for x in samo)]
zakleni = os.environ.get('ZAKLENI') == '1'
for (pa, oa), (pb, ob) in pari:
    ga, sa, net = najdi_objekt(oa, pa); gb, sb, _ = najdi_objekt(ob, pb)
    fino = os.environ.get('FINO') == '1' or net.startswith(('PI_', 'HDMI_', 'USB', 'CM_', 'O_PI'))
    W, CL, RM = (0.1, 0.1, float(os.environ.get("RMF", "0.04"))) if fino else (0.12, 0.105, float(os.environ.get("RM", "0.07")))
    if net=='P15': W, CL, RM = 0.4, 0.15, 0.07
    O, V, _ = rastri(net)
    start = [c for k in sa for c in celice(ga, k)]
    cilj = [c for k in sb for c in celice(gb, k)]
    # izvor/cilj sta lahko zasedena z dilatacijo sosednjih blazinic: sprosti njihove celice
    for k, ii, jj in start + cilj: O[k, ii, jj] = False
    m = 120 if len(sys.argv) < 5 else int(sys.argv[4])
    okno = (max(0, min(c[1] for c in start + cilj) - m), max(0, min(c[2] for c in start + cilj) - m),
            min(NX, max(c[1] for c in start + cilj) + m), min(NY, max(c[2] for c in start + cilj) + m))
    pot, n = astar(O, V, start, cilj, okno)
    print(net, 'OK' if pot else 'NI POTI', n, len(pot) if pot else 0, flush=True)
    if pot: dodaj_pot(pot, net)
pcbnew.SaveBoard(out, b)
