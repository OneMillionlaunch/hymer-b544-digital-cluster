"""Razvod GND in V5: ob vsaki SMD blazinici teh dveh povezav kratek vod in via do notranje ploskve (In1 GND, In2 V5).
Preveri razmik do blazinic drugih povezav, do že postavljenih vij in do roba plošče. Vodi in vije so zaklenjeni."""
import pcbnew, math, sys
from shapely.geometry import Point, LineString, box, Polygon
from shapely.strtree import STRtree

src, out = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(src)
T, F = pcbnew.ToMM, pcbnew.FromMM
PLANE = ('GND', 'V5')
CLR = 0.15

# rob plošče in zapore
edge_pts = []
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts:
        edge_pts.append(((T(d.GetStart().x), T(d.GetStart().y)), (T(d.GetEnd().x), T(d.GetEnd().y))))
from shapely.ops import polygonize
plosca = list(polygonize([LineString(s) for s in edge_pts]))[0]
zapore = []
for z in b.Zones():
    if z.GetIsRuleArea():
        o = z.Outline().Outline(0)
        zapore.append(Polygon([(T(o.CPoint(i).x), T(o.CPoint(i).y)) for i in range(o.PointCount())]))

pads = []
for p in b.GetPads():
    bb = p.GetBoundingBox()
    g = box(T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))
    pads.append((p, g, p.GetNetname()))
tree = STRtree([g for _, g, _ in pads])
vias = []    # (Point, r, net)

def prosto(geom, net, clr=CLR):
    for i in tree.query(geom.buffer(clr)):
        p, g, n = pads[i]
        if n == net and n: continue
        if g.distance(geom) < clr: return False
    for pt, r, n in vias:
        if pt.distance(geom) - r < clr: return False
    if not plosca.buffer(-0.4).contains(geom): return False
    if any(z.intersects(geom) for z in zapore): return False
    return True

dodanih = 0; neuspelih = []
for p, g, net in pads:
    if net not in PLANE or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD: continue
    fp = p.GetParent(); ref = fp.GetReference()
    pc = p.GetPosition(); px, py = T(pc.x), T(pc.y)
    fine = ref in ('J20', 'J21')
    vr, vd, tw = (0.225, 0.2, 0.15) if fine else (0.3, 0.3, 0.3)
    if ref.startswith('Z') or ref == 'GV':          # bakreno polje: via kar v polje
        cand = [(px, py)]
    else:
        fc = fp.GetPosition(); dx, dy = px - T(fc.x), py - T(fc.y)
        if fine:                                       # konektor CM5: naravnost iz vrste (liha +y, soda -y v smeri konektorja)
            ang = math.radians(fp.GetOrientationDegrees())
            ly = -math.sin(ang) * dx + math.cos(ang) * dy   # lokalni y
            s = 1 if ly > 0 else -1
            ux, uy = -math.sin(ang) * s * -1, math.cos(ang) * s
            ux, uy = math.sin(ang) * s, math.cos(ang) * s
            dirs = [(ux, uy)]
        else:
            L = math.hypot(dx, dy)
            base = (dx / L, dy / L) if L > 0.05 else (0.0, -1.0)
            dirs = [base, (-base[1], base[0]), (base[1], -base[0]), (-base[0], -base[1])]
        hl = max(T(g.bounds[2] - g.bounds[0]) if False else (g.bounds[2] - g.bounds[0]), (g.bounds[3] - g.bounds[1])) / 2
        cand = []
        for ux, uy in dirs:
            for k in range(8):
                dist = hl + vr + 0.15 + 0.25 * k
                cand.append((px + ux * dist, py + uy * dist))
    ok = False
    poskusi = [(vr, vd, tw, 0.1 if fine else CLR)]
    if not fine: poskusi.append((0.225, 0.2, 0.15, 0.1))           # drugi poskus: manjša via, tanjši vod
    for vr, vd, tw, clr in poskusi:
      if ok: break
      cand2 = cand if vr == poskusi[0][0] else [(px + (x - px) * 0.8, py + (y - py) * 0.8) for x, y in cand] + cand
      for vx, vy in cand2:
          vp = Point(vx, vy)
          seg = LineString([(px, py), (vx, vy)]).buffer(tw / 2) if (vx, vy) != (px, py) else None
          if not prosto(vp.buffer(vr), net, clr): continue
          if seg is not None and not prosto(seg.difference(g), net, clr): continue
          v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(F(vx), F(vy))); v.SetWidth(F(2 * vr)); v.SetDrill(F(vd))
          v.SetNet(b.FindNet(net)); v.SetLocked(True); b.Add(v)
          if seg is not None:
              t = pcbnew.PCB_TRACK(b); t.SetStart(pc); t.SetEnd(pcbnew.VECTOR2I(F(vx), F(vy))); t.SetWidth(F(tw))
              t.SetLayer(pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu); t.SetNet(b.FindNet(net)); t.SetLocked(True); b.Add(t)
          vias.append((vp, vr, net)); dodanih += 1; ok = True
          break
    if not ok: neuspelih.append(f'{ref}.{p.GetNumber()}')
pcbnew.SaveBoard(out, b)
print('vij', dodanih, 'neuspelih', len(neuspelih), neuspelih[:40])
