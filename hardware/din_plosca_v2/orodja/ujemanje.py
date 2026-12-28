"""Ujemanje plošče s pokrovom: stene komor proti delom in lega LED v komorah. x_pokrov = 181 - x_plošče, y = y + 6"""
import trimesh,runpy,sys
from shapely.affinity import affine_transform as A
from shapely.ops import unary_union
from shapely.geometry import box,Point,Polygon
m=trimesh.load('/home/claude/din_clean.stl');m.merge_vertices();print('zaprt kos',m.is_watertight,len(m.split(only_watertight=False)))
def sec(z):
    q,T=m.section([0,0,1],[0,0,z]).to_2D()
    return [A(g,[T[0,0],T[0,1],T[1,0],T[1,1],T[0,3],T[1,3]]) for g in q.polygons_full]
D=runpy.run_path('/home/claude/din2/design_din_v2.py')
W=unary_union(sec(9.3)); W7=unary_union(sec(6.8))
bad=0
for q in D['parts']:
    ps=[p for p in D['pads'] if p['ref']==q['ref']]
    x0=min(p['x']-p['w']/2 for p in ps);x1=max(p['x']+p['w']/2 for p in ps);y0=min(p['y']-p['h']/2 for p in ps);y1=max(p['y']+p['h']/2 for p in ps)
    g=box(181-x1,y0+6,181-x0,y1+6)
    if q['ref']=='J1' or q['ref']=='J2': g=g.buffer(.3)
    d=g.distance(W)
    if d<.2: bad+=1;print('PREBLIZU',q['ref'],q['val'],round(d,2))
print('delov pod stenami:',bad)
holes=[Polygon(i) for g in sec(9.3) for i in g.interiors]
sym=box(0,0,188,58).buffer(-3).difference(unary_union(sec(.375)))
for h in holes:
    if h.area<20 or h.area>5000: continue
    L=[q['ref'] for q in D['parts'] if q['ref'][0]=='D' and h.contains(Point(181-q['x'],q['y']+6))]
    s=sym.intersection(h)
    c=[round(v,1) for v in h.bounds]
    vals={q['val'] for q in D['parts'] if q['ref'] in L}
    print(c,'svetla ploscina',round(s.area,1),'LED',len(L),vals)
