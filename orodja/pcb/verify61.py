import sys,collections,math,pickle; sys.path.insert(0,'/home/claude/pcbtool')
from geom import *
from gerbonara import GerberFile
from gerbonara.graphic_objects import *
def load(d):
    T,B,uf,D=netlist(d+'/Hymer_V5.GTL',d+'/Hymer_V5.GBL',d+'/Hymer_V5.DRL'); tr={'T':(STRtree(T),T,0),'B':(STRtree(B),B,len(T))}
    def at(x,y,l):
        t,L,o=tr[l]; p=Point(x,y)
        for i in t.query(p):
            if L[i].covers(p): return uf.f(o+i)
    return T,B,uf,D,at
A=load('/home/claude/v6x'); V=load('/home/claude/v61')
# vse blazinice iz maske (zgoraj in spodaj) + luknje
def pads(d):
    s=set()
    for l,f in(('T','GTS'),('B','GBS')):
        for o in GerberFile.open(d+'/Hymer_V5.'+f).objects:
            if isinstance(o,Flash): s.add((round(o.x,3),round(o.y,3),l))
    return s
pa,pv=pads('/home/claude/v6x'),pads('/home/claude/v61')
skip=lambda p:87.3<p[0]<90.5 and 54.9<p[1]<58.1
common=[p for p in pa&pv if not skip(p)]; print('blazinic skupnih',len(common),'manjka',[p for p in pa-pv if not skip(p)],'novih',len(pv-pa))
f=collections.defaultdict(set); r=collections.defaultdict(set)
for p in common:
    a,v=A[4](*p),V[4](*p); f[a].add((v)); r[v].add(a)
    if a is None or v is None: print('brez bakra',p,a,v)
ref={}
for p in common: ref.setdefault((A[4](*p),V[4](*p)),p)
print('RAZCEPLJENE:',[[ref[(a,v)] for v in vs] for a,vs in f.items() if len(vs)>1])
print('ZDRUZENE:',[[ref[(a,v)] for a in s] for v,s in r.items() if len(s)>1])
at=V[4]
N={'GND':at(68.58,46.355,'T'),'V33':at(96.52,52.07,'T'),'SDA':at(88.9,53.34,'T'),'SCL':at(84.455,57.15,'T'),'K26':at(170.815,14.605,'T'),'L5':at(81.28,46.355,'T')}
print(N, 'razlicnih',len(set(N.values())))
import re
ex={}; exec(re.search(r"^P=\[\].*?NC12'\}",open('/home/claude/pcbtool/v61.py').read(),re.S|re.M).group(0),ex)
for p,x,y,w,h in ex['P']:
    n=ex['PN'][p]; g=at(88.9+x,56.515+y,'T'); ok= (g==N[n]) if n in N else (g not in N.values()); print(p,n,'OK' if ok else 'NAPAKA',end='; ')
print('\nD17 katoda',at(87,32.5,'T')==N['K26'],'anoda',at(87,36.5,'T')==N['L5'], 'J14 spodaj',at(81.28,46.355,'B')==N['L5'])
T,B,uf,D=V[:4]; bad=[]
for l,L,o in(('T',T,0),('B',B,len(T))):
    t=STRtree(L)
    for i,g in enumerate(L):
        for j in t.query(g.buffer(.2)):
            if j>i and uf.f(o+i)!=uf.f(o+j):
                d=g.distance(L[j])
                if d<.199: q=g.buffer(.2).intersection(L[j]).centroid; bad.append((round(d,3),l,round(q.x,1),round(q.y,1)))
bad.sort(); print('razmiki <0,2:',len(bad),bad[:14])
def small(X):
    T,B,uf,D=X[:4]; m=9
    for L,o in((T,0),(B,len(T))):
        t=STRtree(L)
        for i,g in enumerate(L):
            for j in t.query(g.buffer(.2)):
                if j>i and uf.f(o+i)!=uf.f(o+j): m=min(m,g.distance(L[j]))
    return m
print('najmanjsi razmik V6',round(small(A),3))
k=[Line for Line in[LineString([(o.x1,o.y1),(o.x2,o.y2)]) for o in GerberFile.open('/home/claude/v61/Hymer_V5.GKO').objects]]; e=unary_union(k)
oldD={(round(x,3),round(y,3)) for x,y,d in A[3]}; new=[(x,y,d) for x,y,d in D if (round(x,3),round(y,3)) not in oldD]
print('nove luknje',new); 
hb=[]
for x,y,d in new:
    h=Point(x,y).buffer(d/2)
    for l,L,o in(('T',T,0),('B',B,len(T))):
        me=at(x,y,l)
        for i,g in enumerate(L):
            if uf.f(o+i)!=me and g.distance(h)<.25: hb.append((x,y,l,round(g.distance(h),3)))
    m=min((math.dist((x,y),(a,b))-d/2-c/2) for a,b,c in D if (a,b)!=(x,y)); hb.append(('luknja-luknja',round(m,2)))
print(hb)
for n in('K26','L5'):
    for l,L,o in(('T',T,0),('B',B,len(T))):
        for i,g in enumerate(L):
            if uf.f(o+i)==N[n]: 
                gg=g.intersection(box(0,16.5,300,80)); print(n,l,'rob',round(gg.distance(e),2) if not gg.is_empty else '-', [round(q,1) for q in g.bounds])
isl=[(l,round(g.area,2),[round(q,1) for q in g.bounds]) for l,L in(('T',T),('B',B)) for g in L if g.area<.05]
print('drobci',isl)
