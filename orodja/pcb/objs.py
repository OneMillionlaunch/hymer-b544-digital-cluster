import sys; sys.path.insert(0,'/home/claude/pcbtool')
from geom import *
from gerbonara import GerberFile
from gerbonara.graphic_objects import Line as GLine, Flash, Region
def busnets(T,B,uf,cx=149.2,cy=55.88):
    def netat(x,y):
        p=Point(x,y)
        for i,g in enumerate(T):
            if g.contains(p): return uf.f(i)
    return {'VCC':netat(cx-3.75,cy),'GND':netat(cx-1.25,cy),'SCL':netat(cx+1.25,cy),'SDA':netat(cx+3.75,cy)}
def listobjs(T,B,uf,win,names):
    inv={v:k for k,v in names.items()}
    for lay,fn,L,off in (('T','Hymer_V5.GTL',T,0),('B','Hymer_V5.GBL',B,len(T))):
        g=GerberFile.open(fn); tr=STRtree(L)
        for k,o in enumerate(g.objects):
            prims=[prim_geom(p) for p in o.to_primitives(MM)]
            geo=unary_union([p for p in prims if p is not None])
            if not geo.intersects(win): continue
            c=geo.representative_point(); net='?'
            for i in tr.query(c):
                if L[i].contains(c): net=inv.get(uf.f(off+i),uf.f(off+i)); break
            pol='' if o.polarity_dark else ' CLEAR'
            if isinstance(o,GLine): print(lay,k,'LINE',round(o.x1,3),round(o.y1,3),'->',round(o.x2,3),round(o.y2,3),'w',o.aperture.diameter,net,pol)
            elif isinstance(o,Flash): print(lay,k,'FLASH',round(o.x,3),round(o.y,3),type(o.aperture).__name__[:4],getattr(o.aperture,'diameter',(getattr(o.aperture,'w',0),getattr(o.aperture,'h',0))),net,pol)
            else: print(lay,k,'REGION',[round(v,2) for v in geo.bounds],net,pol)
