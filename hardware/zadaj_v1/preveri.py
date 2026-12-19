# Neodvisna preverba: (1) vse blazinice vsakega omrežja so med seboj povezane (sledi, cone, vie), (2) nobena tuja sled ne gre bliže kot 0,15 mm blazinici.
import pickle, math, collections, design as D
g=pickle.load(open('geom.pkl','rb')); segs=g['segs']; vias=g['vias']
def rect(p,m=0): return (p['x']-p['w']/2-m,p['y']-p['h']/2-m,p['x']+p['w']/2+m,p['y']+p['h']/2+m)
def inpad(p,x,y,m=0.13):
    if p['shape']=='C': return math.hypot(x-p['x'],y-p['y'])<=p['w']/2+m
    r=rect(p,m); return r[0]<=x<=r[2] and r[1]<=y<=r[3]
def lay(p): return (0,1) if p['layers']=='TB' else (0,)
def pts(s):
    n=max(1,int(math.hypot(s[2]-s[0],s[3]-s[1])/0.2)); return [(s[0]+(s[2]-s[0])*i/n,s[1]+(s[3]-s[1])*i/n) for i in range(n+1)]
nets=sorted(set(p['net'] for p in D.pads if not p['net'].startswith('NC') and p['net']!='GND'))
slabo=[]
for n in nets:
    ps=[p for p in D.pads if p['net']==n]
    items=[('p',i) for i in range(len(ps))]; ss=[(L,s) for L in (0,1) for s in segs[L] if s[4]==n]; items+=[('s',i) for i in range(len(ss))]
    vs=[v for v in vias if (v[2] if len(v)>2 else None)==n] if vias and len(vias[0])>2 else []
    par=list(range(len(items)))
    def f(a):
        while par[a]!=a: par[a]=par[par[a]]; a=par[a]
        return a
    def u(a,b): par[f(a)]=f(b)
    for i,a in enumerate(ps):
        for j in range(i+1,len(ps)):
            b=ps[j]
            if set(lay(a))&set(lay(b)):
                A,B=rect(a),rect(b)
                if min(A[2],B[2])-max(A[0],B[0])>=-0.01 and min(A[3],B[3])-max(A[1],B[1])>=-0.01: u(i,j)
    P=[pts(s) for L,s in ss]
    for k,(L,s) in enumerate(ss):
        for i,p in enumerate(ps):
            if L in lay(p) and any(inpad(p,x,y) for x,y in P[k]): u(len(ps)+k,i)
        for k2 in range(k+1,len(ss)):
            L2,s2=ss[k2]
            close=any(abs(x-x2)<0.18 and abs(y-y2)<0.18 for x,y in P[k] for x2,y2 in P[k2])
            if close and (L==L2 or any(math.hypot(v[0]-x,v[1]-y)<0.35 for v in vias for x,y in P[k] if any(abs(x-x2)<0.18 and abs(y-y2)<0.18 for x2,y2 in P[k2]))): u(len(ps)+k,len(ps)+k2)
    roots={f(i) for i in range(len(ps))}
    if len(roots)>1: slabo.append((n,len(roots),[(p['ref'],p['pin']) for p in ps if f(ps.index(p))!=f(0)][:6]))
print('omrežij',len(nets),'nepovezanih',len(slabo)); [print('  ',s) for s in slabo]
kr=[]
for p in D.pads:
    r=rect(p)
    for L in lay(p):
        for s in segs[L]:
            if s[4]!=p['net'] and min(s[0],s[2])-2<p['x']<max(s[0],s[2])+2 and min(s[1],s[3])-2<p['y']<max(s[1],s[3])+2:
                d=min(math.hypot(max(r[0]-x,0,x-r[2]),max(r[1]-y,0,y-r[3])) for x,y in pts(s))-0.175
                if d<0.12: kr.append((p['ref'],p['pin'],p['net'],s[4],round(d,3)))
print('tuje sledi preblizu blazinic:',len(kr),kr[:8])
