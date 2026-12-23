# Gerber -> shapely geometrija + povezave (netlist) za preverjanje plosc
from shapely.ops import unary_union
import warnings; warnings.filterwarnings('ignore')
from gerbonara import GerberFile, ExcellonFile
from gerbonara.utils import MM
from gerbonara import graphic_primitives as gp
from shapely.geometry import Polygon, Point, LineString, box
from shapely import affinity
from shapely.strtree import STRtree
import math

def prim_geom(p):
    if isinstance(p, gp.Circle):
        return Point(p.x, p.y).buffer(p.r, 16)
    if isinstance(p, gp.Line):
        return LineString([(p.x1,p.y1),(p.x2,p.y2)]).buffer(p.width/2, 8) if (p.x1,p.y1)!=(p.x2,p.y2) else Point(p.x1,p.y1).buffer(p.width/2,8)
    if isinstance(p, gp.Rectangle):
        r=box(p.x-p.w/2,p.y-p.h/2,p.x+p.w/2,p.y+p.h/2)
        return affinity.rotate(r, -math.degrees(p.rotation), origin=(p.x,p.y)) if p.rotation else r
    if isinstance(p, gp.ArcPoly):
        pts=list(p.outline)
        if len(pts)<3: return None
        g=Polygon(pts)
        return g if g.is_valid else g.buffer(0)
    raise TypeError(type(p))

def layer_items(fn):
    g=GerberFile.open(fn); items=[]
    for o in g.objects:
        geoms=[]; dark=True
        for p in o.to_primitives(MM):
            gg=prim_geom(p)
            if gg is None or gg.is_empty: continue
            if not getattr(p,'polarity_dark',True): dark=False
            geoms.append(gg)
        if not geoms: continue
        from shapely.ops import unary_union
        items.append(dict(geom=unary_union(geoms), dark=dark, obj=o))
    return items

def drills(fn):
    d=ExcellonFile.open(fn); out=[]
    for o in d.objects:
        out.append((o.x,o.y,o.aperture.diameter))
    return out

class UF:
    def __init__(s,n): s.p=list(range(n))
    def f(s,a):
        while s.p[a]!=a: s.p[a]=s.p[s.p[a]]; a=s.p[a]
        return a
    def u(s,a,b): s.p[s.f(a)]=s.f(b)

def layer_copper(fn, extra=(), remove=None):
    from shapely.ops import unary_union
    items=layer_items(fn)
    if remove: items=[i for i in items if not remove(i)]
    acc=None; block=[]; cur=True
    def flush(acc,block,dark):
        if not block: return acc
        u=unary_union(block)
        if acc is None: return u if dark else acc
        return acc.union(u) if dark else acc.difference(u)
    for i in items:
        if i['dark']!=cur: acc=flush(acc,block,cur); block=[]; cur=i['dark']
        block.append(i['geom'])
    acc=flush(acc,block,cur)
    if extra: acc=acc.union(unary_union(list(extra)))
    return list(getattr(acc,'geoms',[acc]))

def netlist(gtl, gbl, drl, extra_top=(), extra_bot=(), remove=None, drl_extra=(), drl_remove=None):
    T=layer_copper(gtl, extra_top, remove and (lambda i: remove('T',i)))
    B=layer_copper(gbl, extra_bot, remove and (lambda i: remove('B',i)))
    allg=T+B; n=len(allg); uf=UF(n)
    for lay,off in ((T,0),(B,len(T))):
        tr=STRtree(lay)
        for i,g in enumerate(lay):
            for j in tr.query(g):
                if j>i and g.intersects(lay[j]): uf.u(off+i,off+j)
    trT=STRtree(T); trB=STRtree(B)
    D=[d for d in drills(drl) if not (drl_remove and drl_remove(d))]+list(drl_extra)
    for x,y,dia in D:
        pt=Point(x,y)
        a=[i for i in trT.query(pt) if T[i].contains(pt) or T[i].distance(pt)<1e-6]
        b=[len(T)+i for i in trB.query(pt) if B[i].contains(pt) or B[i].distance(pt)<1e-6]
        ids=a+b
        for k in ids[1:]: uf.u(ids[0],k)
    return T,B,uf,D
