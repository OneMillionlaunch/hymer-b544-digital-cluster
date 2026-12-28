"""Okvirja vticev K2+K1 in K4+K3, sestavljena iz preverjenih okvirjev v12 (Hymer_okvir_K1..K4.stl, 9. 12.), brez sprememb prereza, brez zasuka in brez zrcaljenja (razpored kot vlozka A_K1K2 in B_K3K4 z 9. 12.).
Tiska se z ravno stranjo (osnovno steno) na mizi, kot v12. Par povezuje samo mostic v rezi med okvirjema."""
import trimesh,numpy as np,manifold3d as mf
from shapely.ops import unary_union, polygonize
from shapely.geometry import LineString, Polygon
from shapely import affinity
from shapely.geometry.polygon import orient
def poly(m,z):
    s=m.section(plane_origin=[0,0,z],plane_normal=[0,0,1])
    ls=[LineString(s.vertices[e.points][:,:2]) for e in s.entities]
    sol=[f for f in polygonize(unary_union(ls)) if m.contains([[f.representative_point().x,f.representative_point().y,z]])[0]]
    return unary_union(sol)
def ext(g,z0,z1):
    out=mf.Manifold()
    for p in (g.geoms if hasattr(g,'geoms') else [g]):
        if p.area<1e-6: continue
        p=orient(p,1.0)
        cs=mf.CrossSection([np.array(p.exterior.coords)[:-1]]+[np.array(r.coords)[:-1] for r in p.interiors])
        out=out+cs.extrude(z1-z0).translate([0,0,z0])
    return out
LEV=[(0.0,1.5),(1.5,12.5),(12.5,13.0)]+[(13.0+0.1*i,13.1+0.1*i) for i in range(10)]
X0={'K1':111.0,'K2':151.5,'K3':211.5,'K4':257.5}        # lega v ohisju (jezicki K1 115-140, K2 155-185, K3 215-245, K4 261-291)
def okvir(k):
    V=trimesh.load('Hymer_okvir_%s.stl'%k); lo,hi=V.bounds; M=mf.Manifold(); env=None
    for z0,z1 in LEV:
        g=poly(V,(z0+z1)/2)
        g=affinity.translate(g,X0[k],-lo[1])            # brez zasuka in brez zrcaljenja: natanko kot v12, reza za jezicek pri y 0-2,2
        M=M+ext(g,z0,z1)
    return M,(X0[k]+lo[0],X0[k]+hi[0],hi[1]-lo[1])
# krajni bloki: (x0, x1, y od, visina, zapolnitev ob nogi (x0,x1,y0,y1) ali None); utori: sredisca x
BLOKI={'Hymer_okvirja_vticev_K2_K1.stl':[(103.6,109.95,2.6,12.0,(109.9,111.05,4.6,8.3)),(188.2,194.5,0.0,14.0,None)],
       'Hymer_okvirja_vticev_K4_K3.stl':[(205.5,211.8,0.0,14.0,None),(294.2,300.5,0.0,14.0,None)]}
UTORI={'Hymer_okvirja_vticev_K2_K1.stl':[106.8,148.275,191.5],'Hymer_okvirja_vticev_K4_K3.stl':[208.5,253.0,297.5]}
def par(a,b,ime):
    A,(ax0,ax1,ay)=okvir(a); B,(bx0,bx1,by)=okvir(b)
    y1=min(ay,by)
    most=mf.Manifold.cube([bx0-ax1,y1,14.0]).translate([ax1,0,0])+mf.Manifold.cube([bx0-ax1+0.6,4.5,14.0]).translate([ax1-0.3,0,0])   # mostic v rezi med okvirjema; v okvirja sega le v polni nogi (y 0-4,5)
    M=A+B+most
    # --- pritrditev na ohisje (28. 12.): krajna bloka zunaj obrisov v12 in T-utori za vodila na pokrovu; zepi so nedotaknjeni ---
    kb=mf.Manifold.cube
    for (x0,x1,ya,zb,fx) in BLOKI[ime]:
        M=M+kb([x1-x0,13.35-ya,zb]).translate([x0,ya,0])
        if fx: M=M+kb([fx[1]-fx[0],fx[3]-fx[2],zb]).translate([fx[0],fx[2],0])
    for c in UTORI[ime]:          # T-utor vzdolz globine okvirja, odprt proti mizi: vrat 2,4 x 1,6, glava 4,4 x 2,1
        M=M-(kb([2.4,30,1.6]).translate([c-1.2,-5,-0.01])+kb([4.4,30,2.1]).translate([c-2.2,-5,1.5]))
    m=M.to_mesh(); t=trimesh.Trimesh(m.vert_properties[:,:3],m.tri_verts)
    print(ime,'meje',t.bounds.round(2).tolist(),'zaprt',t.is_watertight,'kosov',len(t.split()),'cm3',round(t.volume/1000,2))
    t.export(ime); return t
par('K1','K2','Hymer_okvirja_vticev_K2_K1.stl'); par('K3','K4','Hymer_okvirja_vticev_K4_K3.stl')
