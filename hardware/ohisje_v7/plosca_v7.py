"""Plošča (kos 2) za ploščo V7: odstrani zgornja stebra pri (14,4/59,4; 88,4), ki bi zadela višjo ploščo V7,
in doda nosilni steber za novo luknjo V7 (3,2; 77,0) -> ohišje (15,12; 89,97)."""
import numpy as np, trimesh, greedy as G
m=trimesh.load('/home/claude/cad-0a64/src/plosca.stl')
V=m.vertices; F=m.faces; N=m.face_normals
r=lambda a: np.round(a,4)
xe=set(r(np.unique(V[:,0]))); ye=set(r(np.unique(V[:,1]))); ze=set(r(np.unique(V[:,2])))
# fina mreža v področju urejanja
for cx,cy in ((14.4,88.4),(59.4,88.4)):
    xe|=set(r(np.arange(cx-7,cx+7.01,0.2))); ye|=set(r(np.arange(cy-7,cy+9.01,0.2)))
ze|={6.4,14.4}
xe=np.array(sorted(xe)); ye=np.array(sorted(ye)); ze=np.array(sorted(ze))
xc=(xe[:-1]+xe[1:])/2; yc=(ye[:-1]+ye[1:])/2; zc=(ze[:-1]+ze[1:])/2
print('mreza', len(xc), len(yc), len(zc))
# vodoravni pravokotniki -> stevec po z
hz=np.abs(N[:,2])>0.999
rects={}
for f in np.flatnonzero(hz):
    p=V[F[f]]; key=(round(p[0,2],4), 1 if N[f,2]>0 else -1, round(p[:,0].min(),4), round(p[:,0].max(),4), round(p[:,1].min(),4), round(p[:,1].max(),4))
    rects[key]=1
D=np.zeros((len(xc),len(yc),len(ze)),np.int16)
zi={v:i for i,v in enumerate(ze)}
for (z,s,x0,x1,y0,y1) in rects:
    i0,i1=np.searchsorted(xc,x0),np.searchsorted(xc,x1); j0,j1=np.searchsorted(yc,y0),np.searchsorted(yc,y1)
    D[i0:i1,j0:j1,zi[z]]+= (1 if s<0 else -1)
S=np.cumsum(D,axis=2)[:,:,:-1]>0          # celica k med ze[k] in ze[k+1]
print('volumen pred', round(float((S*np.multiply.outer(np.multiply.outer(np.diff(xe),np.diff(ye)),np.diff(ze))).sum()/1000),2),'cm3')
X,Y,Z=np.meshgrid(xc,yc,zc,indexing='ij')
for cx,cy in ((14.4,88.4),(59.4,88.4)):
    S&=~(((X-cx)**2+(Y-cy)**2<6.6**2)&(Z>2.4))
cx,cy=11.92+3.2,12.97+77.0
rr=np.sqrt((X-cx)**2+(Y-cy)**2)
post=(Z>2.4)&(Z<14.4)&(rr<np.maximum(3.6,5.6-(Z-2.4)*0.7))
post&=~((rr<1.2)&(Z>6.4))
S|=post
print('volumen po', round(float((S*np.multiply.outer(np.multiply.outer(np.diff(xe),np.diff(ye)),np.diff(ze))).sum()/1000),2),'cm3')
T=G.mesh_rect(S,xe,ye,ze)
G.write('Hymer_ohisje_V7_plosca.stl',T)
