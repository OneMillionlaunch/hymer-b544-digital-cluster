# V6.1 = V6 + rezerva goriva (K2/6 -> D17 SS14 -> JDIN 14) + LIS2DH12TR (LGA-12 2x2) namesto LIS3DHTR (LGA-16).
import sys, os, math, heapq, shutil
sys.path.insert(0,'/home/claude/pcbtool')
from geom import *
from gerbonara import GerberFile
from gerbonara.graphic_objects import Line, Flash, Region
from gerbonara.apertures import CircleAperture, RectangleAperture
from shapely.ops import unary_union
from shapely.prepared import prep
import numpy as np, shapely
from v6 import text_regions
SRC='/home/claude/v6x'; DST='/home/claude/v61'; N='Hymer_V5.'
CX,CY=88.9,56.515; DX,DY=87.0,34.5
J14=(81.28,46.355)
near=lambda a,b,t=0.02: abs(a-b)<t
def G(o):
    q=[prim_geom(p) for p in o.to_primitives(MM)]; return unary_union([x for x in q if x is not None])
# --- LGA-12: pogled od zgoraj, nozica 1 levo zgoraj, stetje v nasprotni smeri urinega kazalca
P=[]; a,b=.7625,.75
for i in range(4): P.append((1+i,-a,b-.5*i,.375,.30))
P+=[(5,-.25,-a,.30,.375),(6,.25,-a,.30,.375)]
for i in range(4): P.append((7+i,a,-b+.5*i,.375,.30))
P+=[(11,.25,a,.30,.375),(12,-.25,a,.30,.375)]
PN={1:'SCL',2:'V33',3:'V33',4:'SDA',5:'GND',6:'GND',7:'GND',8:'GND',9:'V33',10:'V33',11:'NC11',12:'NC12'}
W=.22; VR=.25
NT=[('SCL',88.1375,57.265,84.6,57.265),('SCL',84.6,57.265,84.455,57.15),
 ('SDA',88.1375,55.765,87.2,55.765),('SDA',87.2,55.765,87.2,53.34),
 ('V33',89.6625,56.765,90.35,56.765),('V33',89.6625,57.265,90.35,57.265),('V33',90.35,56.765,90.35,59.055),
 ('V33',88.1375,56.765,87.55,56.765),('V33',88.1375,56.265,87.55,56.265),('V33',87.55,56.765,87.55,56.265),
 ('V33',87.55,56.515,86.3,56.515),('V33',86.3,58.15,86.3,57.785),
 ('GND',89.6625,55.765,90.3,55.765),('GND',89.6625,56.265,90.3,56.265),('GND',90.3,56.265,90.3,55.1),
 ('GND',88.65,55.7525,88.65,55.1),('GND',89.15,55.7525,89.15,55.1),('GND',88.65,55.1,90.3,55.1),
 ('GND',90.3,55.88,92.075,55.88)]
NB=[('V33',86.3,58.15,86.3,56.515)]
VIA=[('V33',86.3,58.15),('V33',86.3,56.515)]
WR=.25; CL=.2; VR=.25

T,B,uf,D=netlist(f'{SRC}/{N}GTL',f'{SRC}/{N}GBL',f'{SRC}/{N}DRL')
def net(x,y,L,off):
    for i,g in enumerate(L):
        if g.contains(Point(x,y)): return uf.f(off+i)
gnd=net(68.58,46.355,T,0); k26=net(170.815,14.605,T,0)
assert net(*J14,T,0)==gnd and k26!=gnd
gt=GerberFile.open(f'{SRC}/{N}GTL'); gb=GerberFile.open(f'{SRC}/{N}GBL')
def isold(o):
    if isinstance(o,Flash) and type(o.aperture).__name__=='RectangleAperture' and 83.9<o.x<92.6 and 51.6<o.y<61.5: return True
    if isinstance(o,Line) and near(o.x1,88.9) and near(o.y1,54.61): return True
    if isinstance(o,Line) and near(o.x1,89.535) and near(o.y1,54.61) and near(o.y2,53.975): return True
    # vodniki mase do nozice JDIN 14
    if isinstance(o,Line) and any(math.dist(p,J14)<.05 for p in((o.x1,o.y1),(o.x2,o.y2))): print('JDIN14 vodnik',o.x1,o.y1,o.x2,o.y2); return True
    return False
kt=[o for o in gt.objects if not isold(o)]; kb=[o for o in gb.objects if not isold(o)]
print('odstranjeno',len(gt.objects)-len(kt),len(gb.objects)-len(kb))
# --- nova polja
new={'T':[],'B':[]}   # (net, obj, geom)
def seg(l,n,x1,y1,x2,y2,w):
    new[l].append((n,Line(x1,y1,x2,y2,CircleAperture(w,unit=MM),unit=MM),LineString([(x1,y1),(x2,y2)]).buffer(w/2,16)))
def rect(l,n,x,y,w,h): new[l].append((n,Flash(x,y,RectangleAperture(w,h,unit=MM),unit=MM),box(x-w/2,y-h/2,x+w/2,y+h/2)))
drl=[]
def via(n,x,y):
    for l in 'TB': new[l].append((n,Flash(x,y,CircleAperture(2*VR,unit=MM),unit=MM),Point(x,y).buffer(VR,16)))
    drl.append((x,y))
for s in NT: seg('T',*s,W)
for s in NB: seg('B',*s,W)
for v in VIA: via(*v)
for p,x,y,w,h in P: rect('T',PN[p],CX+x,CY+y,w,h)
rect('T','K26',DX,DY-2,1.8,2.21); rect('T','L5',DX,DY+2,1.8,2.21)
# --- usmerjevalnik (A*) po mrezi 0,1 mm, dve plasti; maso (izliv) sme prerezati, njenih blazinic, vodnikov in vij ne
def obst(keep,L,off,l,own):
    g=[x for i,x in enumerate(L) if uf.f(off+i) not in(gnd,own)]
    g=[x for x in g if not(x.within(box(83.9,51.6,92.6,61.5)))]
    g+=[G(o) for o in keep if isinstance(o,(Flash,Line)) and o.polarity_dark]
    return g
S_=.1; X0,Y0,X1,Y1=60,16.2,200,70; nx=int((X1-X0)/S_)+1; ny=int((Y1-Y0)/S_)+1
gx,gy=np.meshgrid(X0+np.arange(nx)*S_,Y0+np.arange(ny)*S_)
holes=[Point(x,y).buffer(d/2+(1.0 if d>2.5 else .0)) for x,y,d in D]
edge0=GerberFile.open(f'{SRC}/{N}GKO')
robg=[]
for o in edge0.objects:
    a_=[(o.x1,o.y1),(o.x2,o.y2)] if isinstance(o,Line) else None
    robg.append(LineString(a_).buffer(.3) if a_ else G(o).buffer(.3))      # se 0,2+w/2 -> baker >= 0,5 mm od roba
from shapely.ops import polygonize
def grid(own,ownname):
    out=[]
    for l,keep,L,off in(('T',kt,T,0),('B',kb,B,len(T))):
        g=obst(keep,L,off,l,own)
        ownp=[x for i,x in enumerate(L) if uf.f(off+i)==own] if own is not None else []
        if ownname=='L5': ownp.append(Point(J14).buffer(.8))
        ownu=unary_union(ownp) if ownp else None
        if ownu is not None: g=[x for x in g if not x.within(ownu.buffer(.01))]
        g+=[x for n,o,x in new[l] if n!=ownname]+[h for h in holes if ownu is None or not ownu.contains(h.centroid)]
        if ownname=='L5': g=[x for x in g if x.distance(Point(J14))>.3]
        u=unary_union(g+robg)
        out.append([shapely.contains_xy(u.buffer(CL+WR/2),gx,gy),shapely.contains_xy(u.buffer(CL+VR),gx,gy)])
    return out
def route(own,ownname,starts,goal):
    o=grid(own,ownname); bl=[o[0][0],o[1][0]]; vb=o[0][1]|o[1][1]
    # GND vije niso ovira za vijo? so (v obst)
    idx=lambda x,y:(int(round((x-X0)/S_)),int(round((y-Y0)/S_)))
    g=idx(*goal); best={}; pq=[]
    for l,x,y in starts:
        i,j=idx(x,y); best[(l,i,j)]=(0,None); heapq.heappush(pq,(0,0,(l,i,j,-1)))
    seen={}; par={}
    h=lambda i,j: max(abs(i-g[0]),abs(j-g[1]))+.414*min(abs(i-g[0]),abs(j-g[1]))
    pq=[]; cost={}
    for l,x,y in starts:
        i,j=idx(x,y); s=(l,i,j,-1); cost[s]=0; par[s]=None; heapq.heappush(pq,(h(i,j),s))
    dirs=[(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1)]
    done=set()
    while pq:
        f,s=heapq.heappop(pq)
        if s in done: continue
        done.add(s); l,i,j,d=s; c=cost[s]
        if (i,j)==g and l==0:
            path=[]
            while s: path.append(s); s=par[s]
            return path[::-1],c
        nxt=[]
        for k,(dx,dy) in enumerate(dirs):
            if d>=0 and min((k-d)%8,(d-k)%8)>2: continue
            a,bb=i+dx,j+dy
            if not(0<=a<nx and 0<=bb<ny) or bl[l][bb,a]: continue
            nxt.append(((l,a,bb,k),c+(1.414 if dx and dy else 1)+(0 if d in(-1,k) else 2)))
        if not vb[j,i]: nxt.append(((1-l,i,j,-1),c+40))
        for t,cc in nxt:
            if t not in done and cc<cost.get(t,1e18): cost[t]=cc; par[t]=s; heapq.heappush(pq,(cc+h(t[1],t[2]),t))
    import pickle; pickle.dump((bl,vb,done,g,ownname),open('/tmp/dbg.pkl','wb'))
    raise SystemExit('ni poti '+ownname)
def lay(own,name,starts,goal):
    p,c=route(own,name,starts,goal); XY=lambda s:(round(X0+s[1]*S_,3),round(Y0+s[2]*S_,3))
    # zdruzi v ravne odseke
    seq=[p[0]]; nv=0; L=0
    for a,b in zip(p,p[1:]):
        if a[0]!=b[0]:
            if seq[-1]!=a: seg('TB'[a[0]],name,*XY(seq[-1]),*XY(a),WR)
            via(name,*XY(a)); nv+=1; seq=[b]; continue
        L+=math.dist(XY(a),XY(b))
        if seq[-1]!=a and a[3]!=b[3] and a[3]!=-1:
            seg('TB'[a[0]],name,*XY(seq[-1]),*XY(a),WR); seq=[a]
    if seq[-1]!=p[-1]: seg('TB'[p[-1][0]],name,*XY(seq[-1]),*XY(p[-1]),WR)
    # tocen prikljucek na zacetek
    print(name,'dolzina',round(L,1),'mm, vij',nv,'od',XY(p[0]),'plast',p[0][0]); return p
p1=lay(None,'L5',[(0,*J14),(1,*J14)],(DX,DY+2))
st=[]
for l,L,off in((0,T,0),(1,B,len(T))):
    u=unary_union([x for i,x in enumerate(L) if uf.f(off+i)==k26]).buffer(-.12)
    m=shapely.contains_xy(u,gx,gy)&(gy>16.5); st+=[(l,X0+i*S_,Y0+j*S_) for j,i in np.argwhere(m)]
WR=.2; CL=.15
p2=lay(k26,'K26',st,(DX,DY-2))
def write(g,keep,l,fn):
    nonreg=unary_union([G(o) for o in keep if not isinstance(o,Region)])
    J=Point(J14)
    jp=J.buffer(.86,32)
    ko=unary_union([x.buffer(.25,16) for n,o,x in new[l] if n!='GND']+[jp.buffer(.25,32)])
    # ohrani tuj baker; blazinica J14 ostane
    ko=ko.difference(nonreg)
    r=[]
    for p in getattr(ko,'geoms',[ko]):
        if p.area<1e-4: continue
        p=p.simplify(.004); r.append(Region(list(p.exterior.coords),unit=MM,polarity_dark=False))
        for h in p.interiors: r.append(Region(list(h.coords),unit=MM,polarity_dark=True))
    # luknje v izrezu (npr. okoli blazinic) bi prekrile izliv -> izris nereg bakra se enkrat ni potreben, ker ga izrez ne seka
    no=[o for n,o,x in new[l]]
    g.objects=keep+r+no; g.save(f'{DST}/{N}{fn}')
    pcs=layer_copper(f'{DST}/{N}{fn}'); ng=unary_union([x for n,o,x in new[l]]); cl=[]
    for p in pcs:
        if p.area<1.0 and p.distance(ko)<.05 and not p.intersects(nonreg) and not p.intersects(ng): cl.append(p)
    if cl:
        g.objects=keep+r+[Region(list(p.buffer(.05).exterior.coords),unit=MM,polarity_dark=False) for p in cl]+no
        g.save(f'{DST}/{N}{fn}')
    print(fn,'izrezi',len(r),'odstranjeni otocki',[round(p.area,2) for p in cl])
for f in os.listdir(SRC): shutil.copy(f'{SRC}/{f}',DST)
write(gt,kt,'T','GTL'); write(gb,kb,'B','GBL')
for f,dl in(('GTS',.06),('GTP',-.03)):
    g=GerberFile.open(f'{SRC}/{N}{f}'); n0=len(g.objects)
    g.objects=[o for o in g.objects if not(87.3<o.x<90.5 and 54.9<o.y<58.1)]; print(f,'odstranjenih',n0-len(g.objects))
    for p,x,y,w,h in P: g.objects.append(Flash(CX+x,CY+y,RectangleAperture(w+dl,h+dl,unit=MM),unit=MM))
    w,h=(1.9,2.29) if f=='GTS' else (1.62,1.97)
    for s in(-2,2): g.objects.append(Flash(DX,DY+s,RectangleAperture(w,h,unit=MM),unit=MM))
    g.save(f'{DST}/{N}{f}')
g=GerberFile.open(f'{SRC}/{N}GTO'); la=CircleAperture(.15,unit=MM)
old=[o for o in g.objects if isinstance(o,Line) and all(87.3<x<90.5 and 54.9<y<58.1 for x,y in((o.x1,o.y1),(o.x2,o.y2)))]
old+=[o for o in g.objects if isinstance(o,Region) and 86.5<G(o).bounds[0]<86.6 and 58.3<G(o).bounds[1]<58.45]
g.objects=[o for o in g.objects if not any(o is q for q in old)]; print('GTO odstranjenih',len(old))
def ln(x1,y1,x2,y2): g.objects.append(Line(x1,y1,x2,y2,la,unit=MM))
x0,x1,y0,y1=DX-1.475,DX+1.475,DY-3.3,DY+3.3
ln(x0,y0,x1,y0);ln(x1,y0,x1,y1);ln(x1,y1,x0,y1);ln(x0,y1,x0,y0)
for q in(0,.18): ln(x0,y0-.18-q,x1,y0-.18-q)              # crta = katoda
g.objects.append(Flash(87.45,57.95,CircleAperture(.35,unit=MM),unit=MM))   # pika ob nozici 1
for t,x,y,h in(('D17',DX+2.6,DY-.4,.8),('REZERVA',DX+3.8,DY-1.7,.8)):
    gg=text_regions(t,x,y,h)
    for p in getattr(gg,'geoms',[gg]):
        g.objects.append(Region(list(p.exterior.coords),unit=MM,polarity_dark=True))
        for q in p.interiors: g.objects.append(Region(list(q.coords),unit=MM,polarity_dark=False))
for bx,(by0,by1) in(((184.4,187.8),(44.4,46.2)),((54.95,57.8),(30.2,32.1))):    # napis razlicice 5.6f -> 6.1
    v=[o for o in g.objects if isinstance(o,Region) and bx[0]<G(o).bounds[0] and G(o).bounds[2]<bx[1] and by0<G(o).bounds[1] and G(o).bounds[3]<by1]
    bb=unary_union([G(o) for o in v]).bounds; print('napis',len(v),[round(q,2) for q in bb])
    g.objects=[o for o in g.objects if not any(o is q for q in v)]
    u=text_regions('6.1',bb[0],bb[1],1.0,'left'); f_=(bb[3]-bb[1])/(u.bounds[3]-u.bounds[1]); u=text_regions('6.1',bb[0],bb[1],f_*.95,'left')
    for p in getattr(u,'geoms',[u]):
        g.objects.append(Region(list(p.exterior.coords),unit=MM,polarity_dark=True))
        for q in p.interiors: g.objects.append(Region(list(q.coords),unit=MM,polarity_dark=False))
g.save(f'{DST}/{N}GTO')
o=[]
for l in open(f'{SRC}/{N}DRL').read().split('\n'):
    o.append(l)
    if l=='T1' : o+=['X%.3fY%.3f'%v for v in drl]
open(f'{DST}/{N}DRL','w').write('\n'.join(o)); print('nove vije',drl)
