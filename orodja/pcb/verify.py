import sys,collections; sys.path.insert(0,'/home/claude/pcbtool')
from geom import *
from gerbonara import GerberFile
from gerbonara.graphic_objects import Flash
def padsets(d):
    T,B,uf,D=netlist(d+'/Hymer_V5.GTL',d+'/Hymer_V5.GBL',d+'/Hymer_V5.DRL')
    nets=collections.defaultdict(set)
    for lay,L,off,fn in (('T',T,0,'GTL'),('B',B,len(T),'GBL')):
        tr=STRtree(L)
        for o in GerberFile.open(d+'/Hymer_V5.'+fn).objects:
            if isinstance(o,Flash) and not (type(o.aperture).__name__=='CircleAperture' and abs(o.aperture.diameter-0.6)<1e-6):
                p=Point(o.x,o.y)
                for i in tr.query(p):
                    if L[i].contains(p): nets[uf.f(off+i)].add((round(o.x,2),round(o.y,2),lay)); break
    return T,B,uf,D,nets
def key(s,excl): return frozenset((x,y) for x,y,l in s if not excl(x,y))
if __name__=='__main__':
    A=padsets('/home/claude/v56g'); Bv=padsets('/home/claude/v6')
    excl=lambda x,y: 50<x<62 and 41<y<44.2
    ka={key(s,excl) for s in A[4].values()}-{frozenset()}
    kb={key(s,excl) for s in Bv[4].values()}-{frozenset()}
    print('nets V5.6g',len(A[4]),'V6',len(Bv[4]))
    print('only in V5.6g:',[sorted(k)[:3] for k in ka-kb]); print('only in V6:',[sorted(k)[:3] for k in kb-ka])
    # grove pad nets vs JS1 pads
    T,B,uf,D,nets=Bv
    def netof(x,y):
        for n,s in nets.items():
            if any(abs(px-x)<0.01 and abs(py-y)<0.01 for px,py,l in s): return n
    for name,(gx,jx) in {'GND':(52.88,147.95),'VCC':(54.88,145.45),'SDA':(56.88,152.95),'SCL':(58.88,150.45)}.items():
        print(name,'Grove pad net',netof(gx,42.545),'JS1 net',netof(jx,55.88),'JS2',netof(jx+13.4,55.88), 'OK' if netof(gx,42.545)==netof(jx,55.88)==netof(jx+13.4,55.88) else 'NAPAKA')
    # clearance in window
    win=box(47,36,66,50)
    worst=[]
    for lay,L,off in (('T',T,0),('B',B,len(T))):
        P=[(uf.f(off+i),g.intersection(win.buffer(1))) for i,g in enumerate(L) if g.intersects(win)]
        for i in range(len(P)):
            for j in range(i+1,len(P)):
                if P[i][0]!=P[j][0]:
                    d=P[i][1].distance(P[j][1])
                    if d<0.25: worst.append((round(d,3),lay,P[i][0],P[j][0],[round(v,2) for v in P[i][1].bounds],[round(v,2) for v in P[j][1].bounds]))
    print('copper clearances <0.25 mm:',sorted(worst)[:10])
    # drills vs other-net copper
    bad=[]
    for x,y,d in D:
        if not win.contains(Point(x,y)): continue
        h=Point(x,y).buffer(d/2)
        for lay,L,off in (('T',T,0),('B',B,len(T))):
            mine=None
            for i,g in enumerate(L):
                if g.contains(Point(x,y)): mine=uf.f(off+i)
            for i,g in enumerate(L):
                if uf.f(off+i)!=mine and g.distance(h)<0.25: bad.append((x,y,d,lay,round(g.distance(h),3)))
    print('drill-copper <0.25:',bad)
    import itertools
    dd=[(round(math.dist((a[0],a[1]),(b[0],b[1]))-a[2]/2-b[2]/2,3),a,b) for a,b in itertools.combinations([q for q in D if win.contains(Point(q[0],q[1]))],2)]
    print('min hole-hole edge gap:',min(dd)[:1], min(dd))
