import sys; sys.path.insert(0,'/tmp/bv'); sys.path.insert(0,'/tmp')
from g import *
L21=((107.0,112.8),)+L21[1:]
c=0.2; W=1.6; ZT=9.0; YB,YT=14.0,27.47
# --- okvirja: preverjen v12, zapolnjeni T-utori, nogice do nosilne plosce
def okvir(k,L,utori):
    for x in utori: k=k+box_(x-2.6,x+2.6,23.8,27.47,14.1,27.47)
    for a,b in L:
        leg=box_(a,b,YB,YT,2.6,16.0)
        k=k+mf.Manifold.batch_hull([box_(a,b,YB,YT,3.6,16.0),box_(a+.8,b-.8,YB+.8,YT-.0,2.5,3.6)])
    return k
O21=okvir(k1,L21,(148.275,191.5)); O43=okvir(k2,L43,(208.5,253.0))
O21=O21+box_(107.0,111.5,YB,YT,14.0,20.0)
O43=O43-box_(239.2,296.9,24.3,28,23.3,29)
# --- nosilna plosca
P=pl.trim_by_plane([0,0,-1],-47.7)
bos=lambda x,y: box_(x-6,x+6,y-6,y+6,2.4,12)
for x,y in((92.9,110.0),(133.9,110.0)): P=P-bos(x,y)+cyl(8,2.4,x,y,0)                 # stara luknji za tipalo hitrosti
keep_=cyl(11,30,199.9,20,2.4)
P=P-(box_(189.6,210.2,11.8,28.9,2.4,12)-keep_)-box_(104.0,110.2,13.7,28.9,2.4,12)-box_(295.4,300.9,12.05,28.7,2.4,12)
for L in(L21,L43):
    for a,b in L: P=P+box_(a-c-W,min(b+c+W,301.2),YB-c-W,YT+c+W,2.3,ZT)
for L in(L21,L43):
    for a,b in L:
        P=P-box_(a-c,b+c,YB-c,YT+c,2.4,ZT+1)
        P=P-mf.Manifold.batch_hull([box_(a-c,b+c,YB-c,YT+c,ZT-1.2,ZT-1.1),box_(a-c-.8,b+c+.8,YB-c-.8,YT+c+.8,ZT,ZT+.1)])
P=max(P.decompose(),key=lambda q:q.volume())
# --- pokrov brez drsnih vodil
s=open('/home/claude/hymer-b544-digital-cluster/hardware/ohisje_v7/pokrov_v7.py').read()
s=s.replace("M=M-reza\n","").replace("VODILA=(106.8,148.275,191.5,208.5,253.0,297.5)","VODILA=()").split("m=M.to_mesh(); t=trimesh")
s=s[0]+"\n"+"\n".join(x.split("\n",1)[1] for x in s[1:]); s="\n".join(l for l in s.split("\n") if not l.startswith("t.export"))
g_={}; exec(s,g_); C=g_['M'].mirror([0,0,1]).translate([0,0,49.9])
C=C-box_(239.2,296.9,21.0,31.0,23.3,31.5)-box_(239.2,296.9,21.0,27.55,31.0,34.6)-box_(102.0,103.55,12.0,27.55,16.0,27.3)-dom.u
C=C.trim_by_plane([0,0,1],2.42)-pl.translate([0,0,.02])
C=max(C.decompose(),key=lambda q:q.volume())
hd=box_(9.9,63.9,7.5,92.5,30,31.6)+box_(13.9,55.9,15,85,31.6,43.6); fan=box_(253.9,283.9,84,114,38,47.8)
vt=box_(248.4,289.4,16,42,49.9,51.5)
A=dict(plosca=P,pokrov=C,okv21=O21,okv43=O43,tiskanina=board,deli=keep+hdr,Pi=PI,sprednji=front,hdmi=hd,ventilator=fan)
if __name__=='__main__':
    n=list(A)
    for i in range(len(n)):
        for j in range(i+1,len(n)):
            x=A[n[i]]^A[n[j]]
            if x.volume()>.1: print('TRK',n[i],n[j],round(x.volume(),1),[[round(v,1) for v in q.bounding_box()] for q in sorted(x.decompose(),key=lambda q:-q.volume())[:4]])
    for q,w in(('okv21','plosca'),('okv43','plosca'),('okv21','tiskanina'),('okv43','tiskanina'),('okv43','Pi'),('okv43','pokrov'),('okv21','pokrov'),('Pi','pokrov'),('okv43','sprednji'),('okv21','sprednji'),('pokrov','tiskanina'),('pokrov','deli')): print('razmik',q,w,round(A[q].min_gap(A[w],10),2))
    # vstavljanje okvirjev od zadaj, po montazi tiskanine (brez Pi)
    for nm in('okv21','okv43'):
        bad=[d for d in np.arange(0,30,1.0) if (A[nm].translate([0,0,float(d)])^(P+board+keep+hdr)).volume()>.1]; print('vstavljanje',nm,'ovire pri',bad)
        bad=[d for d in np.arange(0,30,1.0) if (A[nm].translate([0,0,float(d)])^PI).volume()>.1]; print('   s Pi-jem',bad)
    # zepi nespremenjeni?
    for a0,a1 in((O21,k1),(O43,k2)):
        for x0,x1 in((114.5,140.5),(154.5,185.5),(214.5,245.5),(260.5,291.5)):
            r=box_(x0,x1,13.4,26,14,28); print('dodano v zep',(x0,x1),round(((a0-a1)^r).volume(),3))
    inv=np.array([[1,0,0,0],[0,0,1,-2.5],[0,-1,0,27.47]],float)
    T={'1_Hymer_B_V6.1_sprednji_del':front.translate([0,0,3.4]),'2_Hymer_B_V6.1_nosilna_plosca':P,'3_Hymer_B_V6.1_zadnji_pokrov':C.translate([0,0,-49.9]).rotate([0,180,0]).translate([308.9,0,0]),'4_Hymer_B_V6.1_okvir_vticev_K2_K1':O21.transform(inv),'5_Hymer_B_V6.1_okvir_vticev_K4_K3':O43.transform(inv),'6_Hymer_B_V6.1_vratca_SD':vt and M(trimesh.load('/home/claude/paket/6_Hymer_V7_vratca_SD_neobvezno.stl'))}
    for nm,m in T.items():
        m=m.simplify(.001); t=tm(m); t.export(f'/tmp/bv/{nm}.stl'); r=trimesh.load(f'/tmp/bv/{nm}.stl'); print(nm,r.extents.round(1),'z0',round(r.bounds[0][2],2),'zaprta',r.is_watertight,'teles',len(r.split()),round(r.volume/1000,1))
