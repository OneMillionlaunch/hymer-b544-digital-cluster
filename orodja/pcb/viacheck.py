import sys,math; sys.path.insert(0,'/home/claude/pcbtool')
from geom import *
from gerbonara import GerberFile
from gerbonara.graphic_objects import Flash
def check(d,base='Hymer_V5'):
    def fl(fn): return {(round(o.x,3),round(o.y,3)) for o in GerberFile.open(f'{d}/{base}.{fn}').objects if isinstance(o,Flash) and type(o.aperture).__name__=='CircleAperture' and abs(o.aperture.diameter-0.6)<1e-6}
    t=fl('GTL'); b=fl('GBL'); D=drills(f'{d}/{base}.DRL')
    T,B,uf,_=netlist(f'{d}/{base}.GTL',f'{d}/{base}.GBL',f'{d}/{base}.DRL')
    def net(L,off,x,y):
        p=Point(x,y)
        for i,g in enumerate(L):
            if g.contains(p): return uf.f(off+i)
    bad=[]
    for p in sorted(t&b):
        if any(math.hypot(p[0]-x,p[1]-y)<d_/2 for x,y,d_ in D): continue
        if net(T,0,*p)!=net(B,len(T),*p): bad.append(p)
    return bad
if __name__=='__main__': print(check(sys.argv[1]))
