import pcbnew, sys
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
b = pcbnew.LoadBoard(sys.argv[1]); out = sys.argv[2]
win = [float(v) for v in sys.argv[3].split(',')] if len(sys.argv) > 3 else None   # x0,x1,y0,y1 (design, y gor)
T = lambda v: pcbnew.ToMM(v)
fig, ax = plt.subplots(figsize=(30, 9) if not win else (16, 16 * (win[3]-win[2]) / (win[1]-win[0])))
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts:
        s, e = d.GetStart(), d.GetEnd(); ax.plot([T(s.x), T(e.x)], [100 - T(s.y), 100 - T(e.y)], 'k-', lw=1.2)
for fp in b.GetFootprints():
    bb = fp.GetBoundingBox(False, False)
    x0, x1 = T(bb.GetX()), T(bb.GetX() + bb.GetWidth()); y0, y1 = 100 - T(bb.GetY() + bb.GetHeight()), 100 - T(bb.GetY())
    ref = fp.GetReference()
    col = 'tab:purple' if ref.startswith(('J2', 'U27')) else 'tab:blue'
    if ref.startswith('Z') or ref in ('GV', 'GNDF'): col = 'tab:orange'
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec=col, lw=.6))
    for pd in fp.Pads():
        p = pd.GetPosition(); sz = pd.GetBoundingBox()
        px0, py1 = T(sz.GetX()), 100 - T(sz.GetY()); w, h = T(sz.GetWidth()), T(sz.GetHeight())
        ax.add_patch(Rectangle((px0, py1 - h), w, h, color='tab:red' if pd.GetAttribute() == pcbnew.PAD_ATTRIB_SMD else 'goldenrod', alpha=.8, lw=0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if win and not (win[0] <= cx <= win[1] and win[2] <= cy <= win[3]): continue
    if not ref.startswith('Z') and ref not in ('GV', 'GNDF', 'K1', 'K2', 'K3', 'K4'):
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, ref, fontsize=4 if not win else 7, ha='center', va='center')
for t in b.GetTracks():
    if t.Type()==pcbnew.PCB_VIA_T:
        p=t.GetPosition(); ax.plot(T(p.x),100-T(p.y),'o',color='k',ms=1.2)
    else:
        s_,e_=t.GetStart(),t.GetEnd(); c='tab:red' if t.GetLayer()==pcbnew.F_Cu else 'tab:blue'
        ax.plot([T(s_.x),T(e_.x)],[100-T(s_.y),100-T(e_.y)],'-',color=c,lw=max(.4,T(t.GetWidth())*3),alpha=.55)
ax.set_aspect('equal')
if win: ax.set_xlim(win[0], win[1]); ax.set_ylim(win[2], win[3])
else: ax.set_xlim(-2, 287); ax.set_ylim(0, 84)
ax.grid(alpha=.25); ax.set_xticks(range(0, 290, 10) if not win else range(int(win[0]), int(win[1]) + 1, 5))
plt.savefig(out, dpi=80 if not win else 90, bbox_inches='tight')
