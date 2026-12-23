# V6 = V5.6g + Grove (HY2.0-4P) namesto JS3 (SENZOR 3). Pini: 1 GND, 2 VCC, 3 SDA, 4 SCL.
import sys, math, shutil, os
sys.path.insert(0,'/home/claude/pcbtool')
from geom import *
from gerbonara import GerberFile
from gerbonara.graphic_objects import Line, Flash, Region
from gerbonara.apertures import CircleAperture, ObroundAperture, RectangleAperture
from shapely.geometry import Polygon, MultiPolygon
SRC='/home/claude/v56g'; DST='/home/claude/v6'
Y=42.545
PADS=[('GND',52.88),('VCC',54.88),('SDA',56.88),('SCL',58.88)]
def near(a,b,t=0.005): return abs(a-b)<t
def is_flash_at(o,x,y): return isinstance(o,Flash) and near(o.x,x) and near(o.y,y)
def is_line(o,x1,y1,x2,y2): return isinstance(o,Line) and near(o.x1,x1) and near(o.y1,y1) and near(o.x2,x2) and near(o.y2,y2)
OLD=[52.13,54.63,57.13,59.63]
DEL_COMMON=lambda o: any(is_flash_at(o,x,Y) for x in OLD) or is_flash_at(o,54.61,42.67)
DEL_T=lambda o: DEL_COMMON(o) or is_line(o,52.705,41.91,53.34,41.91) or is_line(o,53.34,41.91,53.34,41.275)
DEL_B=lambda o: DEL_COMMON(o) or is_line(o,57.785,42.545,57.785,52.07)
W=0.35
NEW_T=[  # (net, x1,y1,x2,y2)
 ('VCC',51.435,42.545,51.435,41.275),('VCC',51.435,41.275,53.34,41.275),('VCC',54.88,41.275,54.88,42.2),
 ('SDA',56.88,42.545,56.88,43.85),('SDA',56.88,43.85,60.6,43.85),('SDA',60.6,43.85,60.6,42.545),('SDA',60.6,42.545,60.325,42.545)]
NEW_B=[('VCC',51.435,42.545,51.435,43.18),('GND',52.88,42.545,52.07,40.13),
 ('SCL',57.785,52.07,57.785,45.2),('SCL',57.785,45.2,58.88,45.2),('SCL',58.88,45.2,58.88,42.545)]
VIAS=[('VCC',51.435,42.545)]
PW,PH=1.2,1.75
def pad_geom(x,first): 
    if first: return box(x-PW/2,Y-PH/2,x+PW/2,Y+PH/2)
    return LineString([(x,Y-(PH-PW)/2),(x,Y+(PH-PW)/2)]).buffer(PW/2,16)
def line_geom(x1,y1,x2,y2,w=W): return LineString([(x1,y1),(x2,y2)]).buffer(w/2,16) if (x1,y1)!=(x2,y2) else Point(x1,y1).buffer(w/2,16)

def build_copper(fn, delete, newlines):
    g=GerberFile.open(os.path.join(SRC,fn))
    keep=[o for o in g.objects if not delete(o)]
    removed=len(g.objects)-len(keep)
    # existing non-region copper (traces, pads) after deletion -> knockouts must not cut it
    nonreg=unary_union([prim_geom(p) for o in keep if not isinstance(o,Region) for p in o.to_primitives(MM) if prim_geom(p) is not None])
    newgeo=[]; newobjs=[]
    ca=CircleAperture(W,unit=MM); va=CircleAperture(0.6,unit=MM)
    oa=ObroundAperture(PW,PH,unit=MM); ra=RectangleAperture(PW,PH,unit=MM)
    for net,x1,y1,x2,y2 in newlines:
        newobjs.append(Line(x1,y1,x2,y2,ca,unit=MM)); newgeo.append((net,line_geom(x1,y1,x2,y2)))
    for net,x,y in VIAS:
        newobjs.append(Flash(x,y,va,unit=MM)); newgeo.append((net,Point(x,y).buffer(0.3,16)))
    for i,(net,x) in enumerate(PADS):
        newobjs.append(Flash(x,Y,ra if i==0 else oa,unit=MM)); newgeo.append((net,pad_geom(x,i==0)))
    ko=unary_union([gg.buffer(0.3,16) for net,gg in newgeo if net!='GND']).difference(nonreg)
    koobjs=[]
    for p in getattr(ko,'geoms',[ko]):
        if p.is_empty or p.area<1e-4: continue
        p=p.simplify(0.005)
        rings=[p.exterior]+list(p.interiors)
        # holes: write exterior as clear, interiors back as dark (rare) -> assert none
        koobjs.append(Region(list(p.exterior.coords),unit=MM,polarity_dark=False))
        for h in p.interiors: koobjs.append(Region(list(h.coords),unit=MM,polarity_dark=True))
    g.objects=keep+koobjs+newobjs
    g.save(os.path.join(DST,fn))
    # odstrani drobne otocke izlivov (slivers) v obmocju spremembe
    from geom import layer_copper
    pieces=layer_copper(os.path.join(DST,fn))
    win=box(48,38,64,47); sl=[]
    for p in pieces:
        if p.intersects(win) and p.area<0.6 and not p.intersects(nonreg) and not any(p.intersects(gg) for _,gg in newgeo):
            sl.append(p)
    if sl:
        for p in sl:
            q=p.buffer(0.05)
            g.objects.append(Region(list(q.exterior.coords),unit=MM,polarity_dark=False))
        g.objects=[o for o in g.objects if o not in newobjs]+newobjs
        g.save(os.path.join(DST,fn))
    print(fn,'odstranjene otocke',[(round(p.area,3),[round(v,2) for v in p.bounds]) for p in sl])
    return removed,len(koobjs),newgeo

def build_mask(fn):
    g=GerberFile.open(os.path.join(SRC,fn))
    keep=[o for o in g.objects if not any(is_flash_at(o,x,Y) for x in OLD)]
    rem=len(g.objects)-len(keep)
    oa=ObroundAperture(PW+0.1,PH+0.1,unit=MM); ra=RectangleAperture(PW+0.1,PH+0.1,unit=MM)
    for i,(net,x) in enumerate(PADS): keep.append(Flash(x,Y,ra if i==0 else oa,unit=MM))
    g.objects=keep; g.save(os.path.join(DST,fn)); return rem

def text_regions(s,x,y,h,ha='center'):
    from matplotlib.textpath import TextPath
    from matplotlib.font_manager import FontProperties
    tp=TextPath((0,0),s,size=h,prop=FontProperties(family='DejaVu Sans',weight='bold'))
    polys=[Polygon(p) for p in tp.to_polygons() if len(p)>2]
    # even-odd composition
    geo=None
    for p in sorted(polys,key=lambda p:-p.area):
        p=p.buffer(0)
        geo=p if geo is None else (geo.difference(p) if geo.contains(p) else geo.union(p))
    minx,miny,maxx,maxy=geo.bounds
    dx=x-(minx+maxx)/2 if ha=='center' else x-minx
    from shapely import affinity
    return affinity.translate(geo,dx,y-miny)

def build_silk(fn):
    g=GerberFile.open(os.path.join(SRC,fn))
    def inbox(o):
        if isinstance(o,Line): pts=[(o.x1,o.y1),(o.x2,o.y2)]
        elif isinstance(o,Flash): pts=[(o.x,o.y)]
        else:
            (a,b),(c,d)=o.bounding_box(MM); pts=[(a,b),(c,d)]
        return all(49.5<=px<=62.3 and 39.0<=py<=50.3 for px,py in pts)
    keep=[o for o in g.objects if not inbox(o)]; rem=len(g.objects)-len(keep)
    la=CircleAperture(0.15,unit=MM)
    x0,x1,y0,y1=50.9,60.86,40.75,45.35
    for a,b in [((x0,y0),(x1,y0)),((x1,y0),(x1,y1)),((x1,y1),(x0,y1)),((x0,y1),(x0,y0))]:
        keep.append(Line(a[0],a[1],b[0],b[1],la,unit=MM))
    geos=[text_regions(n,x,46.1,0.75) for n,x in PADS]+[text_regions('GROVE AS5600',55.88,47.6,1.1)]+[text_regions('1',50.2,41.0,0.9)]
    for gg in geos:
        for p in getattr(gg,'geoms',[gg]):
            keep.append(Region(list(p.exterior.coords),unit=MM,polarity_dark=True))
            for h in p.interiors: keep.append(Region(list(h.coords),unit=MM,polarity_dark=False))
    g.objects=keep; g.save(os.path.join(DST,fn)); return rem

def build_drill():
    lines=open(os.path.join(SRC,'Hymer_V5.DRL')).read().split('\n')
    out=[]; tool=None; rem=0
    for l in lines:
        if l in ('T1','T2','T3','T4','T5','T6','T7'): tool=l
        if l.startswith('X') and tool:
            x,y=map(float,l[1:].split('Y'))
            if tool=='T3' and near(y,Y) and any(near(x,o) for o in OLD): rem+=1; continue
            if tool=='T1' and near(x,54.61) and near(y,42.67): rem+=1; continue
        out.append(l)
        if l=='T1': out.append('X51.435Y42.545')
        if l=='T2': out+=['X%.3fY%.3f'%(x,Y) for _,x in PADS]
    open(os.path.join(DST,'Hymer_V5.DRL'),'w').write('\n'.join(out)); return rem

if __name__=='__main__':
    for f in os.listdir(SRC):
        if f.startswith('Hymer_V5.'): shutil.copy(os.path.join(SRC,f),DST)
    print('top',build_copper('Hymer_V5.GTL',DEL_T,NEW_T)[:2])
    print('bot',build_copper('Hymer_V5.GBL',DEL_B,NEW_B)[:2])
    print('mask',build_mask('Hymer_V5.GTS'),build_mask('Hymer_V5.GBS'))
    print('silk removed',build_silk('Hymer_V5.GTO'))
    print('drill removed',build_drill())
